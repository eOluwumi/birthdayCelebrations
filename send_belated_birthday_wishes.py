
#!/usr/bin/env python3
"""
Script to send belated birthday wishes for a target date.
By default, the target date is yesterday. You can override with TARGET_DATE=YYYY-MM-DD.
"""

import os
import pandas as pd
import datetime
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Import birthday mailer functions
from birthday_mailer import (
    clean_email_raw,
    is_valid_email_format,
    attempt_email_correction,
    send_birthday_email,
    load_sent_log,
    save_sent_log,
    BELATED_EMAIL_SUBJECT,
    BELATED_EMAIL_BODY,
    BIRTHDAY_IMAGE_PATH,
    SEND_EMAIL_ENABLED,
    get_monthly_excel_file_path,
)


def resolve_target_date():
    target_date_value = os.getenv("TARGET_DATE")
    if target_date_value:
        try:
            return datetime.datetime.strptime(target_date_value, "%Y-%m-%d").date()
        except ValueError:
            raise ValueError("TARGET_DATE must be in YYYY-MM-DD format")
    return datetime.date.today() - datetime.timedelta(days=1)


def main():
    print("🎂 Belated Birthday Wish Sender")
    print("==============================")
    
    # Configuration
    target_date = resolve_target_date()
    excel_file = get_monthly_excel_file_path(
        datetime.datetime.combine(target_date, datetime.time.min)
    )
    
    print(f"\nTarget Date: {target_date}")
    
    # Check if Excel file exists
    if not os.path.exists(excel_file):
        print(f"❌ Error: Excel file not found at {excel_file}")
        return
    
    # Read Excel file
    try:
        df = pd.read_excel(excel_file)
        df.columns = df.columns.str.strip().str.upper()
        
        if 'EMAIL' not in df.columns or 'DOB' not in df.columns:
            print("❌ Error: Excel file must contain 'EMAIL' and 'DOB' columns")
            print(f"Available columns: {list(df.columns)}")
            return
            
        print(f"✅ Loaded {len(df)} records from Excel")
        
    except Exception as e:
        print(f"❌ Error reading Excel file: {e}")
        import traceback
        print(traceback.format_exc())
        return
    
    # Convert DOB to datetime
    df['DOB'] = pd.to_datetime(df['DOB'], errors='coerce')
    
    # Filter for target-date birthdays
    target_birthdays = df[
        (df['DOB'].dt.month == target_date.month) & 
        (df['DOB'].dt.day == target_date.day)
    ].dropna(subset=['DOB'])
    
    print(f"🎉 Found {len(target_birthdays)} birthday celebrants for {target_date}")
    
    if target_birthdays.empty:
        print(f"✅ No birthdays found for {target_date}")
        return
    
    # Load sent log
    sent_log = load_sent_log()
    sent_on_actual_day = sent_log.get(target_date.strftime('%Y-%m-%d'), set())
    
    print(f"📧 Emails sent on actual birthday: {len(sent_on_actual_day)}")
    
    # Process each celebrant
    successful_sends = 0
    failed_sends = 0
    skipped_sends = 0
    
    for _, row in target_birthdays.iterrows():
        # Extract and validate emails
        email = row['EMAIL']
        if pd.isna(email):
            print(f"⏭️  Skipping - No email address")
            continue
            
        emails = str(email).replace(' ', '').split(',')
        
        for email_address in emails:
            if not email_address:
                continue
                
            # Clean email
            cleaned_email = clean_email_raw(email_address)
            
            if not cleaned_email:
                print(f"⏭️  Skipping invalid email: {email_address}")
                continue
                
            # Validate email
            if not is_valid_email_format(cleaned_email):
                corrected_email = attempt_email_correction(cleaned_email)
                if corrected_email and is_valid_email_format(corrected_email):
                    print(f"🔧 Corrected: {cleaned_email} -> {corrected_email}")
                    cleaned_email = corrected_email
                else:
                    print(f"⏭️  Skipping invalid email: {email_address}")
                    continue
            
            # Check if already sent
            if cleaned_email in sent_on_actual_day:
                print(f"⏭️  Skipping - Already sent on actual birthday: {cleaned_email}")
                skipped_sends += 1
                continue
                
            # Send belated birthday email
            try:
                name = row.get('FULLNAME', 'N/A')
                if pd.isna(name):
                    name = 'N/A'
                    
                print(f"📤 Sending belated birthday email to {name} ({cleaned_email})")
                
                if SEND_EMAIL_ENABLED:
                    send_birthday_email(
                        cleaned_email, 
                        [], 
                        BELATED_EMAIL_SUBJECT, 
                        BELATED_EMAIL_BODY, 
                        BIRTHDAY_IMAGE_PATH,
                        is_belated=True
                    )
                else:
                    print(f"[DRY RUN] Would send belated email to: {cleaned_email}")
                    
                successful_sends += 1
                
                # Update sent log for today (since we're sending belated wishes today)
                today_str = datetime.date.today().strftime('%Y-%m-%d')
                if today_str not in sent_log:
                    sent_log[today_str] = set()
                sent_log[today_str].add(cleaned_email)
                
            except Exception as e:
                print(f"❌ Failed to send to {cleaned_email}: {e}")
                failed_sends += 1
                continue
    
    # Save the updated sent log
    save_sent_log(sent_log)
    
    # Print summary
    print("\n📊 Summary")
    print("==========")
    print(f"✅ Successful sends: {successful_sends}")
    print(f"❌ Failed sends: {failed_sends}")
    print(f"⏭️  Skipped sends: {skipped_sends}")
    
    if SEND_EMAIL_ENABLED:
        print(f"\n💌 Belated birthday emails sent successfully!")
    else:
        print(f"\n📝 Dry run complete - No emails were actually sent")

if __name__ == "__main__":
    main()
