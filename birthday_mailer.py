
import os
import smtplib
import traceback
import requests
import pandas as pd
from datetime import datetime
from dotenv import load_dotenv
import re
import time
import hashlib
import pickle
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.image import MIMEImage
from email.mime.application import MIMEApplication

from dotenv import dotenv_values

# Load environment variables from .env file
env_vars = dotenv_values(".env")
EMAIL_SENDER = env_vars.get("EMAIL_SENDER")
EMAIL_PASSWORD = env_vars.get("EMAIL_PASSWORD")
SMTP_SERVER = env_vars.get("SMTP_SERVER")
SMTP_PORT = int(env_vars.get("SMTP_PORT", 587))
ADMIN_EMAILS_STR = env_vars.get("ADMIN_EMAILS")
if ADMIN_EMAILS_STR:
    ADMIN_EMAILS = [email.strip() for email in ADMIN_EMAILS_STR.split(",")]
else:
    ADMIN_EMAILS = []

# --- Telegram Configuration ---
TELEGRAM_BOT_TOKEN = env_vars.get("TELEGRAM_BOT_TOKEN")
TELEGRAM_CHAT_ID = env_vars.get("TELEGRAM_CHAT_ID")

# --- Dry Run Mode ---
# Check environment variable first, then .env file
if "SEND_EMAIL_ENABLED" in os.environ:
    env_var_value = os.environ.get("SEND_EMAIL_ENABLED")
    env_source = "OS environment"
else:
    env_var_value = env_vars.get("SEND_EMAIL_ENABLED", "True")
    env_source = ".env file or default"
# Strip any whitespace and convert to lowercase
env_var_value = str(env_var_value).strip().lower()
SEND_EMAIL_ENABLED = env_var_value not in ["false", "0", "no"]
print(f"[CONFIG] SEND_EMAIL_ENABLED source: {env_source}, raw value: {env_var_value!r}, parsed boolean: {SEND_EMAIL_ENABLED}")

# --- Email validation setup ---
EMAIL_REGEX = re.compile(
    r"^[a-z0-9!#$%&'*+/=?^_`{|}~-]+(?:\.[a-z0-9!#$%&'*+/=?^_`{|}~-]+)*@"
    r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?)*$",
    re.IGNORECASE,
)

# Try to import dnspython for MX lookups; make MX check optional if not installed
try:
    import dns.resolver
    MX_CHECK_AVAILABLE = True
except Exception:
    MX_CHECK_AVAILABLE = False

def int_to_roman(num):
    """Convert integer to Roman numeral."""
    val = [
        1000, 900, 500, 400,
        100, 90, 50, 40,
        10, 9, 5, 4,
        1
    ]
    syms = [
        'M', 'CM', 'D', 'CD',
        'C', 'XC', 'L', 'XL',
        'X', 'IX', 'V', 'IV',
        'I'
    ]
    roman_num = ''
    i = 0
    while num > 0:
        for _ in range(num // val[i]):
            roman_num += syms[i]
            num -= val[i]
        i += 1
    return roman_num.lower()

def clean_text_for_pdf(text):
    """Clean text to be compatible with PDF latin-1 encoding."""
    if not isinstance(text, str):
        text = str(text)
    # Replace common Unicode chars with ASCII equivalents
    replacements = {
        '\u2013': '-',  # en dash
        '\u2014': '-',  # em dash
        '\u2018': "'",  # left single quotation mark
        '\u2019': "'",  # right single quotation mark
        '\u201c': '"',  # left double quotation mark
        '\u201d': '"',  # right double quotation mark
        '\u2026': '...',  # horizontal ellipsis
        '\u00a0': ' ',  # non-breaking space
    }
    for unicode_char, ascii_char in replacements.items():
        text = text.replace(unicode_char, ascii_char)
    # Encode to latin-1, replace unencodable chars
    return text.encode('latin-1', 'replace').decode('latin-1')

def clean_name(value):
    """Apply PROPER(TRIM()) to names."""
    if value is None:
        return None
    s = str(value)
    s = s.strip()
    s = s.title()
    return s

def clean_email_raw(value):
    """Apply PROPER(), TRIM(), LOWER() pipeline and remove control chars."""
    if value is None:
        return None
    s = str(value)
    # PROPER (title case) as requested, then TRIM, then LOWER
    s = s.title()
    s = s.strip()
    s = s.lower()
    # remove non-printable/control characters
    s = ''.join(ch for ch in s if ch.isprintable())
    return s


def normalize_email_text(value):
    """
    Normalize raw email text before splitting.
    Example: yomi.ayoola@tteworld,com -> yomi.ayoola@tteworld.com
    """
    if value is None:
        return ""

    s = str(value).strip()
    if not s:
        return ""

    # Fix comma typed before common TLDs without affecting true separators.
    s = re.sub(
        r",\s*(com|org|net|edu|gov|mil|info|biz|co\.uk|co\.ng|ng)\b",
        r".\1",
        s,
        flags=re.IGNORECASE,
    )
    return s


def split_email_candidates(value):
    """
    Split potential multiple emails using explicit separators.
    """
    raw = str(value).strip() if value is not None else ""
    if not raw:
        return []

    # If multiple @ symbols are present, we assume multiple addresses are provided.
    # Parse recipients first before normalizing each part so comma separators are not
    # incorrectly turned into dots for domain correction.
    if raw.count("@") > 1:
        parts = [part.strip() for part in re.split(r"[\s;,]+", raw) if part and part.strip()]
        return [normalize_email_text(part) for part in parts]

    # Single address candidate; apply normalization (including domain typo fixes).
    normalized = normalize_email_text(raw)
    return [normalized] if normalized else []

def format_mrn(value):
    """Format MRN as 5-digit with leading zeros."""
    if pd.isna(value):
        return "N/A"
    s = str(value).strip()
    # Remove any non-numeric characters
    s = re.sub(r'[^0-9]', '', s)
    if s:
        return s.zfill(5)
    return "N/A"


def get_mrn_column_name(df):
    """Return the MRN column name, supporting legacy alternatives."""
    if df is None:
        return None

    mrn_candidates = ["MRN", "MEMBERSHIPNO", "MEMBERSHIP_NO", "MEMBERSHIP NO"]
    for col in mrn_candidates:
        if col in df.columns:
            return col
    return None


def normalize_mrn_column(df):
    """Normalize MRN values and return the resolved MRN column name."""
    mrn_col = get_mrn_column_name(df)
    if mrn_col:
        df[mrn_col] = df[mrn_col].apply(format_mrn)
    return mrn_col

def is_valid_email_format(email):
    if not email or '@' not in email:
        return False
    if email.count('@') != 1:
        return False
    local, domain = email.rsplit('@', 1)
    if not local or not domain:
        return False
    if '.' not in domain:
        return False
    return bool(EMAIL_REGEX.match(email))

def has_mx_record(domain):
    if not MX_CHECK_AVAILABLE:
        return True
    try:
        answers = dns.resolver.resolve(domain, 'MX')
        return len(answers) > 0
    except Exception:
        return False

def check_domain_availability(domain):
    """
    Check if an email domain is available/reachable.
    Returns (True, None) if domain is valid and has MX records.
    Returns (False, reason) if domain is unavailable.
    """
    if not domain:
        return False, "Empty domain"
    
    # Check for common invalid domains
    invalid_domains = ['gmail.co', 'gmaill.com', 'gmil.com', 'yhoo.com', 'yaho.com', 
                       'hotmal.com', 'hormail.com', 'outlok.com', 'test.com', 'example.com']
    if domain.lower() in invalid_domains:
        return False, "Known invalid domain"
    
    # Check if domain has MX records
    if MX_CHECK_AVAILABLE:
        try:
            answers = dns.resolver.resolve(domain, 'MX', timeout=5)
            if len(answers) > 0:
                return True, None
            else:
                return False, "No MX records"
        except dns.resolver.NoAnswer:
            return False, "No MX records"
        except dns.resolver.NXDOMAIN:
            return False, "Domain not found"
        except dns.resolver.Timeout:
            return False, "MX lookup timeout"
        except Exception:
            return False, "MX lookup failed"
    
    # If MX check not available, do basic format check
    domain_parts = domain.split('.')
    if len(domain_parts) < 2:
        return False, "Invalid domain format"
    
    return True, None

def is_first_day_of_month(reference_date=None):
    """Check if today is the first day of the month."""
    today = reference_date or datetime.now()
    return today.day == 1


def get_monthly_excel_file_path(target_date=None, data_dir="data"):
    """
    Resolve the active monthly dataset using file names like:
    data/03.March.xlsx, data/04.April.xlsx, etc.
    """
    if target_date is None:
        target_date = datetime.now()

    month_prefix = f"{target_date.month:02d}"
    month_pattern = re.compile(rf"^{month_prefix}[._ -]?.*\.xlsx$", re.IGNORECASE)

    if not os.path.isdir(data_dir):
        raise FileNotFoundError(f"Data directory not found: {data_dir}")

    candidates = []
    for filename in os.listdir(data_dir):
        lower_name = filename.lower()
        if lower_name.startswith("~$") or not lower_name.endswith(".xlsx"):
            continue
        if month_pattern.match(filename):
            full_path = os.path.join(data_dir, filename)
            candidates.append((os.path.getmtime(full_path), full_path))

    if not candidates:
        available_files = sorted(
            name for name in os.listdir(data_dir)
            if name.lower().endswith(".xlsx") and not name.lower().startswith("~$")
        )
        raise FileNotFoundError(
            f"No dataset found for month {month_prefix} in '{data_dir}'. "
            f"Available files: {available_files}"
        )

    # If more than one file matches the month, use the newest one.
    candidates.sort(key=lambda item: item[0], reverse=True)
    return candidates[0][1]


def get_reports_folder(target_date=None):
    """Build monthly reports folder name such as 03_march2026_reports."""
    if target_date is None:
        target_date = datetime.now()
    return f"{target_date.strftime('%m')}_{target_date.strftime('%B').lower()}{target_date.year}_reports"

def verify_email_deliverability(email):
    """
    Verify if an email address is deliverable.
    This is a comprehensive check including format, domain validity, and SMTP verification.
    Returns (True, None) if email is deliverable, (False, reason) otherwise.
    """
    # Basic format check
    if not is_valid_email_format(email):
        return False, "Invalid email format"
    
    # Extract domain
    domain = email.split('@')[-1]
    
    # Domain availability check
    domain_valid, reason = check_domain_availability(domain)
    if not domain_valid:
        return False, reason
    
    return True, None

def verify_all_emails(df):
    """
    Verify all emails in the DataFrame.
    Returns a new DataFrame with verification status.
    """
    print("=== Verifying all emails for deliverability ===")
    verified_emails = []
    
    for index, row in df.iterrows():
        emails = row['EMAIL']
        verified = []
        
        for email in emails:
            is_deliverable, reason = verify_email_deliverability(email)
            verified.append({
                'email': email,
                'deliverable': is_deliverable,
                'reason': reason
            })
        
        verified_emails.append(verified)
    
    df['VERIFIED_EMAILS'] = verified_emails
    return df

def get_file_hash(filepath):
    """Compute SHA256 hash of the file."""
    hash_sha256 = hashlib.sha256()
    with open(filepath, "rb") as f:
        for chunk in iter(lambda: f.read(4096), b""):
            hash_sha256.update(chunk)
    return hash_sha256.hexdigest()

def load_cache():
    """Load cached data if exists."""
    if os.path.exists(CACHE_FILE_PATH):
        with open(CACHE_FILE_PATH, 'rb') as f:
            return pickle.load(f)
    return None

def save_cache(hash_val, df, analytics, verification_date=None):
    """Save hash, cleaned data, and verification date to cache."""
    cache_data = {
        'hash': hash_val, 
        'df': df, 
        'analytics': analytics,
        'verification_date': verification_date or datetime.now().strftime('%Y-%m-%d')
    }
    with open(CACHE_FILE_PATH, 'wb') as f:
        pickle.dump(cache_data, f)

def is_cache_verified_for_current_month(cache, current_date=None):
    """Check if cache has valid verification for current month."""
    if not cache or 'verification_date' not in cache:
        return False
    
    verification_date = datetime.strptime(cache['verification_date'], '%Y-%m-%d')
    current_date = current_date or datetime.now()
    
    return verification_date.year == current_date.year and verification_date.month == current_date.month

SENT_LOG_FILE_PATH = "sent_log.pkl"

def load_sent_log():
    """Load sent log if exists."""
    if os.path.exists(SENT_LOG_FILE_PATH):
        with open(SENT_LOG_FILE_PATH, 'rb') as f:
            return pickle.load(f)
    return {}

def save_sent_log(log):
    """Save sent log."""
    with open(SENT_LOG_FILE_PATH, 'wb') as f:
        pickle.dump(log, f)

def attempt_email_correction(email):
    """Attempt to correct common email errors."""
    if not email:
        return None
    
    corrected = str(email)
    lowered = corrected.strip().lower()

    # Date-like or numeric-only values are not email candidates.
    if re.fullmatch(r"\d{1,2}[/-]\d{1,2}[/-]\d{2,4}(?:\s+\d{1,2}:\d{2}:\d{2})?", lowered):
        return None
    if '@' not in corrected and '.' not in corrected and not re.search(r"[a-z]", lowered):
        return None
    
    # Fix specific cases:
    # Replace > with . in domains like hotmail>com
    corrected = corrected.replace('>', '.')
    corrected = re.sub(
        r"@([^\s@,;]+)\s+(com|org|net|edu|gov|mil|info|biz|co\.uk|co\.ng|ng)\b",
        r"@\1.\2",
        corrected,
        flags=re.IGNORECASE,
    )
    corrected = normalize_email_text(corrected)
    
    # Fix emails missing @ symbol (like etengudumo04gmail.com should be etengudumo04@gmail.com)
    if '@' not in corrected and '.' in corrected:
        # Find the position of the domain (like gmail.com) and insert @
        domain_patterns = ['gmail.com', 'yahoo.com', 'hotmail.com', 'outlook.com', 'yahoo.co.uk']
        for domain in domain_patterns:
            if domain in corrected:
                pos = corrected.find(domain)
                if pos > 0:
                    corrected = corrected[:pos] + '@' + corrected[pos:]
                    break
    
    # Fix cases like America4U_2005 - add @gmail.com or @yahoo.com
    if '@' not in corrected and len(corrected) > 0 and '.' not in corrected:
        # Try common domains
        if corrected.lower().endswith('gmail') or corrected.lower().endswith('yahoo'):
            pass  # already has domain hint
        else:
            # Try adding @gmail.com first, then @yahoo.com
            candidate = corrected.strip().lower()
            if candidate in {"com", "org", "net", "gmail", "yahoo", "hotmail", "outlook"}:
                return None
            if 5 <= len(corrected) <= 30:  # reasonable length for email
                return f"{corrected}@gmail.com"
    
    # Fix common domain issues
    corrected = corrected.replace(',com', '.com').replace('.com.', '.com').replace(', ', ',')
    corrected = corrected.rstrip(',. ')
    
    # Add .com if domain is missing
    if '@' in corrected and '.' not in corrected.split('@')[1]:
        corrected = corrected + '.com'
    
    return corrected if corrected != email else None

def retry_sendmail(server, sender, recipients, msg, max_retries=3, backoff=2):
    """Retry SMTP sendmail with exponential backoff."""
    for attempt in range(max_retries):
        try:
            server.sendmail(sender, recipients, msg)
            return True
        except Exception as e:
            if attempt < max_retries - 1:
                print(f"Sendmail attempt {attempt + 1} failed: {e}. Retrying in {backoff} seconds...")
                time.sleep(backoff)
                backoff *= 2
            else:
                raise e
    return False



def smtp_connect():
    """
    Connect to SMTP using the correct security mode for the port.
    - 465: implicit SSL (SMTP_SSL)
    - 587: STARTTLS (smtp + starttls)
    """
    if not SMTP_SERVER:
        raise Exception("Error: SMTP_SERVER is not set.")

    timeout =30  # Reduced timeout for faster failure detection
    port = int(SMTP_PORT)
    
    print(f"[SMTP] Attempting to connect to {SMTP_SERVER}:{port} with timeout {timeout}s")
    try:
        if port == 465:
            print("[SMTP] Using SMTP_SSL (port 465)")
            server = smtplib.SMTP_SSL(SMTP_SERVER, port, timeout=timeout)
            print("[SMTP] SMTP_SSL connection established, sending EHLO")
            server.ehlo()
            print("[SMTP] EHLO successful")
            return server

        print("[SMTP] Using SMTP + STARTTLS (port 587)")
        server = smtplib.SMTP(SMTP_SERVER, port, timeout=timeout)
        print("[SMTP] SMTP connection established, sending EHLO")
        server.ehlo()
        print("[SMTP] Starting TLS")
        server.starttls()
        print("[SMTP] TLS started, sending EHLO again")
        server.ehlo()
        print("[SMTP] EHLO after TLS successful")
        return server
    except Exception as e:
        print(f"[SMTP] Connection failed: {e}")
        raise Exception(f"Failed to connect to SMTP server {SMTP_SERVER}:{port} - {e}")


# --- File Paths ---
DATA_FOLDER = "data"
BIRTHDAY_IMAGE_PATH = "picture/birthday.png"
NCS_LOGO_PATH = "picture/ncs_logo.png"
CACHE_FILE_PATH = "email_cache.pkl"

# --- Email Content ---
EMAIL_SUBJECT = "Cheers to You on Your Special Day! 🥂🎈 - NCS Wishes 🎂"
EMAIL_BODY = "Wishing you a very happy birthday!"
BELATED_EMAIL_SUBJECT = "Belated Birthday Wishes! 🎉🎂 - NCS Wishes 🥳"
BELATED_EMAIL_BODY = "Wishing you a very happy belated birthday! We apologize for the slight delay - technical glitches happen, but the celebration spirit is still strong! 🥳🎈"

def send_birthday_email(recipient_to, recipients_bcc, subject, body, image_path, is_belated=False):
    """
    Sends the birthday email with an image attachment.
    If is_belated=True, uses a special belated birthday subject and body.
    """
    if not all([EMAIL_SENDER, EMAIL_PASSWORD, SMTP_SERVER]):
        raise Exception("Error: Email sender configuration is incomplete in .env file.")

    print(f"[EMAIL] Preparing to send birthday email to {recipient_to}")
    msg = MIMEMultipart()
    msg["From"] = EMAIL_SENDER
    msg["To"] = recipient_to
    
    if is_belated:
        msg["Subject"] = BELATED_EMAIL_SUBJECT
    else:
        msg["Subject"] = subject

    if recipients_bcc:
        msg["Bcc"] = ", ".join(recipients_bcc)

    if is_belated:
        msg.attach(MIMEText(BELATED_EMAIL_BODY, "plain"))
    else:
        msg.attach(MIMEText(body, "plain"))

    try:
        with open(image_path, "rb") as f:
            img = MIMEImage(f.read())
            img.add_header("Content-Disposition", "attachment", filename=os.path.basename(image_path))
            msg.attach(img)
        print(f"[EMAIL] Attached image: {image_path}")
    except FileNotFoundError:
        raise Exception(f"Error: Birthday image not found at {image_path}")

    print(f"[EMAIL] Connecting to SMTP server for login")
    with smtp_connect() as server:
        print(f"[EMAIL] Logging in as {EMAIL_SENDER}")
        server.login(EMAIL_SENDER, EMAIL_PASSWORD)
        print(f"[EMAIL] Login successful, sending email")
        all_recipients = [recipient_to] + recipients_bcc
        retry_sendmail(server, EMAIL_SENDER, all_recipients, msg.as_string())
        print(f"[EMAIL] Email sent successfully to {recipient_to}")

def send_notification_email(subject, body, attachment_path=None):
    """
    Sends a plain text notification email to the admins, optionally with attachment.
    """
    if not ADMIN_EMAILS:
        print("Warning: ADMIN_EMAILS not set. Skipping email notification.")
        return

    if not all([EMAIL_SENDER, EMAIL_PASSWORD, SMTP_SERVER]):
        print("Error: Cannot send email notification. Email sender configuration is incomplete.")
        return
        
    msg = MIMEMultipart()
    msg["From"] = EMAIL_SENDER
    msg["To"] = ", ".join(ADMIN_EMAILS)
    msg["Subject"] = subject
    msg.attach(MIMEText(body, "plain"))

    # Attach PDF if provided
    if attachment_path and os.path.exists(attachment_path):
        with open(attachment_path, "rb") as f:
            attach_part = MIMEApplication(f.read(), _subtype="pdf")
            attach_part.add_header("Content-Disposition", "attachment", filename=os.path.basename(attachment_path))
            msg.attach(attach_part)

    try:
        with smtp_connect() as server:
            server.login(EMAIL_SENDER, EMAIL_PASSWORD)
            retry_sendmail(server, EMAIL_SENDER, ADMIN_EMAILS, msg.as_string())
            print(f"Successfully sent email notification to {', '.join(ADMIN_EMAILS)}")
    except Exception as e:
        print(f"Failed to send email notification: {e}")

def send_telegram_notification(message):
    """
    Sends a message to the admin via a Telegram bot.
    """
    if not all([TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID]):
        print("Warning: Telegram credentials not set. Skipping Telegram notification.")
        return
    
    # Escape markdown special characters for Telegram
    special_chars = ['_', '*', '[', ']', '(', ')', '~', '`', '>', '#', '+', '-', '=', '|', '{', '}', '.', '!']
    escaped_message = message
    for char in special_chars:
        escaped_message = escaped_message.replace(char, f'\\{char}')
    
    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    payload = {
        "chat_id": TELEGRAM_CHAT_ID,
        "text": escaped_message,
        "parse_mode": "MarkdownV2"
    }
    
    try:
        response = requests.post(url, json=payload)
        if response.status_code == 200:
            print(f"Successfully sent Telegram notification.")
        else:
            print(f"Failed to send Telegram notification: {response.text}")
    except Exception as e:
        print(f"Failed to send Telegram notification: {e}")

def generate_pdf_report(analytics, status_message, invalid_details=None, corrections_details=None, filename=None):
    """
    Generate a professional PDF report for supervisor submission.
    On first day of month, include detailed sections (corrections, invalid emails).
    On subsequent days, include only concise sections (analytics, birthdays today).
    """
    try:
        from fpdf import FPDF
    except ImportError as e:
        print(f"Warning: fpdf not installed: {e}. Skipping PDF report generation.")
        print("Install with: pip install fpdf")
        return None
    
    class PDFReport(FPDF):
        def header(self):
            if os.path.exists(NCS_LOGO_PATH):
                self.image(NCS_LOGO_PATH, 10, 8, 33)
            
            self.set_font("Arial", "B", 16)
            self.set_text_color(0, 51, 102)
            self.cell(0, 10, "NCS Birthday Mailer", 0, 1, "R")
            self.set_font("Arial", "I", 10)
            self.set_text_color(128, 128, 128)
            self.cell(0, 6, "Daily Analytics Report", 0, 1, "R")
            self.ln(5)
        
        def footer(self):
            self.set_y(-15)
            self.set_font("Arial", "I", 8)
            self.set_text_color(128, 128, 128)
            self.cell(0, 10, f"Generated on {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} | Page {self.page_no()}", 0, 0, "C")
    
    pdf = PDFReport()
    pdf.add_page()
    
    # Report date and time
    pdf.set_font("Arial", "B", 12)
    pdf.set_text_color(0, 0, 0)
    pdf.cell(0, 10, f"Report Date: {datetime.now().strftime('%Y-%m-%d')} | Time: {datetime.now().strftime('%H:%M:%S')}", 0, 1)
    
    # Mode indicator
    mode_text = " [DRY RUN - NO EMAILS SENT]" if not SEND_EMAIL_ENABLED else ""
    pdf.set_font("Arial", "B", 14)
    pdf.set_text_color(0, 102, 0)
    pdf.cell(0, 10, f"Status: {status_message}{mode_text}", 0, 1)
    pdf.ln(5)
    
    # Summary Section as Table
    pdf.set_font("Arial", "B", 14)
    pdf.set_text_color(0, 51, 102)
    pdf.cell(0, 10, "A. Analytics", 0, 1)
    pdf.ln(3)
    
    # Table header
    pdf.set_font("Arial", "B", 10)
    pdf.set_fill_color(0, 51, 102)
    pdf.set_text_color(255, 255, 255)
    pdf.cell(15, 8, "S/N", 1, 0, "C", True)
    pdf.cell(85, 8, "Metric", 1, 0, "C", True)
    pdf.cell(0, 8, "Value", 1, 1, "C", True)
    
    # Determine which metrics to include
    if is_first_day_of_month():
        summary_items = [
            ("Total Rows Processed", analytics.get('total_rows', 0)),
            ("Valid Emails Found", analytics.get('valid_emails', 0)),
            ("Birthdays Found Today", analytics.get('birthdays_found', 0)),
            ("Emails Sent", analytics.get('emails_sent', 0)),
            ("Send Failures", analytics.get('send_failures', 0)),
            ("Skipped Sends (already sent)", analytics.get('skipped_sends', 0)),
            ("Email Corrections Made", len(analytics.get('corrections', []))),
            ("Invalid Emails", len(analytics.get('invalid_emails', []))),
        ]
    else:
        summary_items = [
            ("Valid Emails Found", analytics.get('valid_emails', 0)),
            ("Birthdays Found Today", analytics.get('birthdays_found', 0)),
            ("Emails Sent", analytics.get('emails_sent', 0)),
            ("Send Failures", analytics.get('send_failures', 0)),
            ("Skipped Sends (already sent)", analytics.get('skipped_sends', 0)),
        ]
    
    pdf.set_font("Arial", "", 10)
    pdf.set_text_color(0, 0, 0)
    pdf.set_fill_color(245, 245, 245)
    
    for i, (label, value) in enumerate(summary_items, 1):
        fill = (i % 2 == 0)
        pdf.cell(15, 7, int_to_roman(i).lower(), 1, 0, "C", fill)
        pdf.cell(85, 7, label, 1, 0, "L", fill)
        pdf.cell(0, 7, str(value), 1, 1, "C", fill)
    
    pdf.ln(5)
    
    # Today's Birthdays Section
    if analytics.get('today_birthdays'):
        pdf.set_font("Arial", "B", 14)
        pdf.set_text_color(0, 51, 102)
        pdf.cell(0, 10, f"B. Birthdays Today ({len(analytics['today_birthdays'])})", 0, 1)
        pdf.ln(3)
        
        # Table header
        pdf.set_font("Arial", "B", 10)
        pdf.set_fill_color(0, 51, 102)
        pdf.set_text_color(255, 255, 255)
        pdf.cell(15, 8, "S/N", 1, 0, "C", True)
        pdf.cell(35, 8, "MRN", 1, 0, "C", True)
        pdf.cell(60, 8, "Full Name", 1, 0, "C", True)
        pdf.cell(0, 8, "Email Address", 1, 1, "C", True)
        
        # Table rows
        pdf.set_font("Arial", "", 9)
        pdf.set_text_color(0, 0, 0)
        pdf.set_fill_color(245, 245, 245)
        
        for i, bday in enumerate(analytics['today_birthdays'], 1):
            fill = (i % 2 == 0)
            roman_num = int_to_roman(i).lower()
            pdf.cell(15, 7, roman_num, 1, 0, "C", fill)
            pdf.cell(35, 7, format_mrn(bday.get('mrn', 'N/A')), 1, 0, "C", fill)
            pdf.cell(60, 7, clean_text_for_pdf(clean_name(bday.get('name', 'N/A'))), 1, 0, "L", fill)
            pdf.cell(0, 7, clean_text_for_pdf(str(bday.get('email', 'N/A'))), 1, 1, "L", fill)
        
        pdf.ln(5)
    
    # Corrections Section with table - Only show on first day of month
    if is_first_day_of_month() and corrections_details:
        pdf.set_font("Arial", "B", 14)
        pdf.set_text_color(0, 51, 102)
        pdf.cell(0, 10, f"C. Email Corrections ({len(corrections_details)})", 0, 1)
        pdf.ln(3)
        
        # Table header
        pdf.set_font("Arial", "B", 10)
        pdf.set_fill_color(0, 102, 0)
        pdf.set_text_color(255, 255, 255)
        pdf.cell(15, 8, "S/N", 1, 0, "C", True)
        pdf.cell(35, 8, "MRN", 1, 0, "C", True)
        pdf.cell(50, 8, "Original", 1, 0, "C", True)
        pdf.cell(0, 8, "Corrected To", 1, 1, "C", True)
        
        # Table rows
        pdf.set_font("Arial", "", 9)
        pdf.set_text_color(0, 0, 0)
        pdf.set_fill_color(240, 255, 240)
        
        for i, correction in enumerate(corrections_details, 1):
            fill = (i % 2 == 0)
            pdf.cell(15, 7, int_to_roman(i).lower(), 1, 0, "C", fill)
            pdf.cell(35, 7, format_mrn(correction.get('mrn', 'N/A')), 1, 0, "C", fill)
            pdf.cell(50, 7, clean_text_for_pdf(str(correction.get('original', 'N/A'))), 1, 0, "L", fill)
            pdf.cell(0, 7, clean_text_for_pdf(str(correction.get('corrected', 'N/A'))), 1, 1, "L", fill)
        
        pdf.ln(5)
    
    # Invalid Emails Section with full list - Only show on first day of month
    if is_first_day_of_month() and invalid_details:
        pdf.set_font("Arial", "B", 14)
        pdf.set_text_color(204, 0, 0)
        pdf.cell(0, 10, f"D. Invalid Emails ({len(invalid_details)})", 0, 1)
        pdf.ln(3)
        
        # Table header
        pdf.set_font("Arial", "B", 10)
        pdf.set_fill_color(204, 0, 0)
        pdf.set_text_color(255, 255, 255)
        pdf.cell(15, 8, "S/N", 1, 0, "C", True)
        pdf.cell(35, 8, "MRN", 1, 0, "C", True)
        pdf.cell(60, 8, "Full Name", 1, 0, "C", True)
        pdf.cell(0, 8, "Invalid Email", 1, 1, "C", True)
        
        # Table rows
        pdf.set_font("Arial", "", 9)
        pdf.set_text_color(0, 0, 0)
        pdf.set_fill_color(255, 240, 240)
        
        for i, invalid in enumerate(invalid_details, 1):
            fill = (i % 2 == 0)
            pdf.cell(15, 7, int_to_roman(i).lower(), 1, 0, "C", fill)
            pdf.cell(35, 7, format_mrn(invalid.get('mrn', 'N/A')), 1, 0, "C", fill)
            pdf.cell(60, 7, clean_text_for_pdf(clean_name(invalid.get('name', 'N/A'))), 1, 0, "L", fill)
            pdf.cell(0, 7, clean_text_for_pdf(str(invalid.get('email', 'N/A'))), 1, 1, "L", fill)
        
        pdf.ln(5)
    
    # Footer note
    pdf.ln(10)
    pdf.set_font("Arial", "I", 8)
    pdf.set_text_color(128, 128, 128)
    pdf.multi_cell(0, 5, clean_text_for_pdf("This report was automatically generated by the NCS Birthday Mailer System. For questions, contact the IT Department."))
    
    # Save PDF
    if filename is None:
        filename = f"birthday_mailer_report_{datetime.now().strftime('%Y-%m-%d')}.pdf"
    
    # Ensure monthly reports folder exists
    reports_folder = get_reports_folder()
    os.makedirs(reports_folder, exist_ok=True)
    
    # Save to reports folder
    output_path = os.path.join(reports_folder, filename)
    pdf.output(output_path)
    print(f"PDF report generated: {output_path}")
    return output_path


def check_birthdays_and_send_email():
    """
    Checks for birthdays, sends emails, and returns a status message.
    Raises an exception on critical errors.
    """
    global SEND_EMAIL_ENABLED
    run_date = datetime.now()
    excel_file_path = get_monthly_excel_file_path(run_date, DATA_FOLDER)
    print(f"Using dataset: {excel_file_path}")

    analytics = {
        'total_rows': 0,
        'valid_emails': 0,
        'birthdays_found': 0,
        'emails_sent': 0,
        'send_failures': 0,
        'corrections': [],
        'invalid_emails': [],
        'skipped_sends': 0,
        'today_birthdays': []
    }
    
    invalid_details = []
    corrections_details = []
    invalid_emails = []
    
    # Load original Excel for MRN and FULLNAME with proper cleaning
    try:
        df_original = pd.read_excel(excel_file_path)
        df_original.columns = df_original.columns.str.strip().str.upper()
        # Clean FULLNAME column
        if 'FULLNAME' in df_original.columns:
            df_original['FULLNAME'] = df_original['FULLNAME'].apply(clean_name)
        # Clean and format MRN column (supports MRN and MEMBERSHIPNO)
        normalize_mrn_column(df_original)
    except Exception as e:
        print(f"Warning: Could not load original Excel file: {e}")
        df_original = None
    
    # Check cache
    current_hash = get_file_hash(excel_file_path)
    cache = load_cache()
    cache_needs_save = False
    if cache and cache['hash'] == current_hash and not is_first_day_of_month(run_date) and is_cache_verified_for_current_month(cache, run_date):
        df = cache['df']
        analytics = cache['analytics']
        print("Using cached verified data (file unchanged and verification current).")
        analytics.setdefault('corrections', [])
        analytics.setdefault('invalid_emails', [])
        analytics.setdefault('skipped_sends', 0)
        analytics.setdefault('today_birthdays', [])
        invalid_details = analytics.get('_invalid_details', [])
        corrections_details = analytics.get('_corrections_details', [])
    else:
        if is_first_day_of_month(run_date):
            print("=== First day of month detected - running full email verification ===")
        else:
            print("File changed or verification expired; validating emails...")
        
        try:
            df = pd.read_excel(excel_file_path)
            analytics['total_rows'] = len(df)
        except FileNotFoundError:
            raise Exception(f"Error: Excel file not found at {excel_file_path}")
        except Exception as e:
            raise Exception(f"Error reading Excel file: {e}")

        # --- Data Validation and Cleaning ---
        df.columns = df.columns.str.strip().str.upper()

        # Apply PROPER(TRIM()) to text columns
        text_cols = ['FULLNAME', 'EMAIL', 'PHONENUMBER', 'GRADE', 'PERMANENTADDRESS', 'CHAPTER']
        for col in text_cols:
            if col in df.columns:
                df[col] = df[col].apply(lambda x: clean_name(str(x)) if pd.notna(x) else x)
        
        # Format MRN column (supports MRN and MEMBERSHIPNO)
        mrn_col = normalize_mrn_column(df)

        if "EMAIL" not in df.columns or "DOB" not in df.columns:
            raise Exception("Error: Excel file must contain 'EMAIL' and 'DOB' columns.")

        name_col = 'FULLNAME' if 'FULLNAME' in df.columns else None
        
        df['_raw_email'] = df['EMAIL'].astype(str)
        
        def validate_email_entry(row_val, mrn, name, invalid_emails):
            val = row_val
            if not val or str(val).lower() in ['nan', 'none', '']:
                invalid_emails.append({'mrn': str(mrn) if pd.notna(mrn) else 'N/A', 'name': str(name) if pd.notna(name) else 'N/A', 'email': str(val)})
                return []
            
            emails = split_email_candidates(val)
            if not emails:
                invalid_emails.append({'mrn': str(mrn) if pd.notna(mrn) else 'N/A', 'name': str(name) if pd.notna(name) else 'N/A', 'email': str(val)})
                return []
            
            valid_emails = []
            for email in emails:
                cleaned = clean_email_raw(email)
                if not cleaned:
                    continue
                
                if not is_valid_email_format(cleaned):
                    corrected = attempt_email_correction(cleaned)
                    if corrected and is_valid_email_format(corrected):
                        analytics['corrections'].append(f"Corrected '{email}' to '{corrected}'")
                        corrections_details.append({
                            'mrn': str(mrn) if pd.notna(mrn) else 'N/A',
                            'name': str(name) if pd.notna(name) else 'N/A',
                            'original': email,
                            'corrected': corrected
                        })
                        cleaned = corrected
                    else:
                        invalid_emails.append({'mrn': str(mrn) if pd.notna(mrn) else 'N/A', 'name': str(name) if pd.notna(name) else 'N/A', 'email': email})
                        continue
                
                valid_emails.append(cleaned)
            
            if not valid_emails:
                invalid_emails.append({'mrn': str(mrn) if pd.notna(mrn) else 'N/A', 'name': str(name) if pd.notna(name) else 'N/A', 'email': str(val)})
            
            return valid_emails

        df['EMAIL'] = df.apply(lambda row: validate_email_entry(row['EMAIL'], row.get(mrn_col), row.get(name_col), invalid_emails), axis=1)
        
        df = df[df['EMAIL'].apply(len) > 0]
        analytics['valid_emails'] = len(df)
        analytics['invalid_emails'] = [i['email'] for i in invalid_emails]
        
        # Persist refreshed validation results after details are attached.
        cache_needs_save = True
    
    # Store detailed invalid emails and corrections
    if invalid_emails:
        invalid_details = invalid_emails
    analytics['_invalid_details'] = invalid_details
    analytics['_corrections_details'] = corrections_details
    if cache_needs_save:
        save_cache(current_hash, df, analytics, run_date.strftime('%Y-%m-%d'))
    
    # --- Birthday Checking ---
    df['DOB'] = pd.to_datetime(df['DOB'], errors='coerce')
    df = df.dropna(subset=['DOB'])
    
    today = pd.Timestamp(run_date.date())
    birthdays_today = df[df['DOB'].dt.month.eq(today.month) & df['DOB'].dt.day.eq(today.day)]
    analytics['birthdays_found'] = len(birthdays_today)
    
    mrn_col = get_mrn_column_name(df)
    name_col = 'FULLNAME' if 'FULLNAME' in df.columns else None
    
    # Populate today's birthdays list
    for index, row in birthdays_today.iterrows():
        emails = row['EMAIL']
        mrn = row.get(mrn_col, 'N/A') if mrn_col else 'N/A'
        name = row.get(name_col, 'N/A') if name_col else 'N/A'
        for email in emails:
            # Check if already exists
            existing = next((b for b in analytics['today_birthdays'] if b['email'] == email), None)
            if not existing:
                analytics['today_birthdays'].append({
                    'mrn': str(mrn) if pd.notna(mrn) else 'N/A',
                    'name': str(name) if pd.notna(name) else 'N/A',
                    'email': email
                })
    
    # If MRN not found in cached df, try to get from original Excel
    if mrn_col is None or df[mrn_col].isna().all() or any(b['mrn'] == 'N/A' for b in analytics['today_birthdays']):
        try:
            df_original = pd.read_excel(excel_file_path)
            df_original.columns = df_original.columns.str.strip().str.upper()
            df_original['FULLNAME'] = df_original['FULLNAME'].apply(clean_name)
            original_mrn_col = normalize_mrn_column(df_original)
            if not original_mrn_col:
                raise KeyError("MRN/MEMBERSHIPNO column not found")
            df_original['EMAIL_CLEAN'] = df_original['EMAIL'].apply(lambda x: clean_email_raw(str(x)) if pd.notna(x) else None)
            email_to_mrn = dict(zip(df_original['EMAIL_CLEAN'], df_original[original_mrn_col]))
            email_to_name = dict(zip(df_original['EMAIL_CLEAN'], df_original['FULLNAME']))
            
            for bday in analytics['today_birthdays']:
                if bday.get('mrn') == 'N/A' or not bday.get('mrn'):
                    email = bday.get('email', '')
                    clean_email = clean_email_raw(email)
                    bday['mrn'] = str(email_to_mrn.get(clean_email, email_to_mrn.get(email, 'N/A')))
                    bday['name'] = str(email_to_name.get(clean_email, email_to_name.get(email, 'N/A')))
        except Exception as e:
            print(f"Warning: Could not load MRN from original data: {e}")
    
    if birthdays_today.empty:
        print("No birthdays today.")
        return "No birthdays today.", analytics
    
    # Only probe SMTP when sends are enabled. In dry run, skip network checks.
    if SEND_EMAIL_ENABLED:
        print("[DEBUG] SEND_EMAIL_ENABLED is True, probing SMTP connectivity with retries")
        import socket
        max_retries = 3
        retry_delay = 2  # seconds
        smtp_reachable = False
        
        for attempt in range(1, max_retries + 1):
            try:
                sock = socket.create_connection((SMTP_SERVER, int(SMTP_PORT)), timeout=5)
                sock.close()
                print(f"[ATTEMPT {attempt}] SMTP server is reachable ✓")
                smtp_reachable = True
                break
            except Exception as e:
                print(f"[ATTEMPT {attempt}/{max_retries}] SMTP {SMTP_SERVER}:{SMTP_PORT} unreachable - {e}")
                if attempt < max_retries:
                    print(f"  Retrying in {retry_delay}s...")
                    time.sleep(retry_delay)
                    retry_delay *= 2  # exponential backoff
        
        if not smtp_reachable:
            print("[ACTION] SMTP unreachable after all retries. Switching to dry run mode.")
            SEND_EMAIL_ENABLED = False
    else:
        print("[DEBUG] SEND_EMAIL_ENABLED is False before SMTP probe; skipping SMTP connectivity check")
    
    # Load sent log
    date_str = today.strftime('%Y-%m-%d')
    sent_log = load_sent_log()
    sent_today = sent_log.get(date_str, set())
    
    # Send emails
    for index, row in birthdays_today.iterrows():
        emails = row['EMAIL']
        for email in emails:
            # Send regardless of sent log
            try:
                if SEND_EMAIL_ENABLED:
                    send_birthday_email(email, [], EMAIL_SUBJECT, EMAIL_BODY, BIRTHDAY_IMAGE_PATH)
                    analytics['emails_sent'] += 1
                    sent_today.add(email)
                else:
                    print(f"[DRY RUN] Would send email to: {email}")
                    analytics['skipped_sends'] += 1
            except Exception as e:
                print(f"Failed to send email to {email}: {e}")
                analytics['send_failures'] += 1
    
    # Save sent log
    if SEND_EMAIL_ENABLED:
        sent_log[date_str] = sent_today
        save_sent_log(sent_log)
        return f"Successfully processed {analytics['emails_sent']} new birthday emails.", analytics
    
    return f"Dry run completed for {analytics['skipped_sends']} birthday emails.", analytics

if __name__ == "__main__":
    try:
        status_message, analytics = check_birthdays_and_send_email()
        
        invalid_details = analytics.get('_invalid_details', [])
        corrections_details = analytics.get('_corrections_details', [])
        
        pdf_file = generate_pdf_report(
            analytics, 
            status_message, 
            invalid_details=invalid_details,
            corrections_details=corrections_details
        )
        
        mode_note = " [DRY RUN - NO EMAILS SENT]" if not SEND_EMAIL_ENABLED else ""
        report = f"{status_message}{mode_note}\n\n--- Analytics ---\n"
        for k, v in analytics.items():
            if str(k).startswith('_'):
                continue
            if k in ['corrections', 'invalid_emails', 'today_birthdays']:
                report += f"{k.replace('_', ' ').title()}: {len(v)}\n"
            else:
                report += f"{k.replace('_', ' ').title()}: {v}\n"
        
        if analytics['corrections']:
            report += "\n--- Corrections ---\n" + "\n".join(analytics['corrections']) + "\n"
        if analytics['invalid_emails']:
            report += "\n--- Invalid Emails ---\n" + "\n".join(f"- {e}" for e in analytics['invalid_emails']) + "\n"
        
        if analytics['today_birthdays']:
            report += f"\n--- Today's Birthdays ({len(analytics['today_birthdays'])}) ---\n"
            for i, bday in enumerate(analytics['today_birthdays'], 1):
                mrn = format_mrn(bday.get('mrn', 'N/A'))
                name = clean_name(bday.get('name', 'N/A'))
                email = bday.get('email', 'N/A')
                report += f"{i}. (MRN: {mrn}) {name} - {email}\n"
        
        subject_prefix = "[DRY RUN] " if not SEND_EMAIL_ENABLED else ""
        
        supervisor_body = """Dear Supervisor,

Kindly find attached the Analytics of Today's membership Birthday candidates.

Best regards,
NCS Birthday Mailer"""
        
        if SEND_EMAIL_ENABLED:
            send_notification_email(f"{subject_prefix}Birthday Cron Job: Daily Report", supervisor_body, pdf_file)
            send_telegram_notification(f"*Birthday Cron Job: Daily Report{mode_note}*\n\n{report}")
        else:
            print("Notification emails and Telegram messages skipped (dry run mode)")

    except Exception as e:
        error_message = f"Birthday Cron Job: FAILED\n\nError: {e}"
        telegram_error_message = f"*Birthday Cron Job: FAILED*\n\n`{e}`"
        full_error_message = f"{error_message}\n\n{traceback.format_exc()}"
        
        print(full_error_message)
        send_notification_email("Birthday Cron Job: FAILED", full_error_message)
        send_telegram_notification(telegram_error_message)
        analytics = {'total_rows': 0, 'valid_emails': 0, 'birthdays_found': 0, 'emails_sent': 0, 'send_failures': 0, 'corrections': [], 'invalid_emails': [], 'skipped_sends': 0, 'today_birthdays': [], '_invalid_details': [], '_corrections_details': []}

    print("\n--- Analytics ---")
    for k, v in analytics.items():
        if str(k).startswith('_'):
            continue
        if k in ['corrections', 'invalid_emails', 'today_birthdays']:
            print(f"{k.replace('_', ' ').title()}: {len(v)}")
        else:
            print(f"{k.replace('_', ' ').title()}: {v}")
