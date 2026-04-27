import pandas as pd
from datetime import datetime
from birthday_mailer import (
    attempt_email_correction,
    clean_email_raw,
    is_valid_email_format,
    get_monthly_excel_file_path,
    get_mrn_column_name,
    split_email_candidates,
)

def clean_text(text):
    if pd.isna(text):
        return None
    return str(text).strip()

def main():
    target_date = datetime.now()
    excel_file_path = get_monthly_excel_file_path(target_date)

    print(f"=== Analyzing Invalid Emails in {target_date.strftime('%B %Y')} Data ===")
    print()
    
    # Read Excel file
    try:
        df = pd.read_excel(excel_file_path)
        print(f"Successfully read {len(df)} records from {excel_file_path}")
        print()
    except Exception as e:
        print(f"Error reading Excel file: {e}")
        return
    
    # Process columns like birthday_mailer.py does
    df.columns = df.columns.str.strip().str.upper()
    mrn_col = get_mrn_column_name(df)
    
    # Display columns
    print("Columns available:", list(df.columns))
    print()
    
    # Process each record
    invalid_emails = []
    
    def validate_email_entry(row_val, mrn, name, invalid_emails):
        val = row_val
        if not val or str(val).lower() in ['nan', 'none', '']:
            invalid_emails.append({'mrn': str(mrn) if pd.notna(mrn) else 'N/A', 'name': str(name) if pd.notna(name) else 'N/A', 'email': str(val), 'corrected': None})
            return []
        
        emails = split_email_candidates(val)
        if not emails:
            invalid_emails.append({'mrn': str(mrn) if pd.notna(mrn) else 'N/A', 'name': str(name) if pd.notna(name) else 'N/A', 'email': str(val), 'corrected': None})
            return []
        
        valid_emails = []
        for email in emails:
            cleaned = clean_email_raw(email)
            if not cleaned:
                continue
                
            if not is_valid_email_format(cleaned):
                corrected = attempt_email_correction(cleaned)
                if corrected and is_valid_email_format(corrected):
                    valid_emails.append(corrected)
                else:
                    invalid_emails.append({'mrn': str(mrn) if pd.notna(mrn) else 'N/A', 'name': str(name) if pd.notna(name) else 'N/A', 'email': email, 'corrected': corrected})
                    continue
            else:
                valid_emails.append(cleaned)
        
        if not valid_emails:
            invalid_emails.append({'mrn': str(mrn) if pd.notna(mrn) else 'N/A', 'name': str(name) if pd.notna(name) else 'N/A', 'email': str(val), 'corrected': None})
        
        return valid_emails
    
    for index, row in df.iterrows():
        # Extract data using correct column names
        mrn = clean_text(row.get(mrn_col, 'N/A')) if mrn_col else 'N/A'
        name = clean_text(row.get('FULLNAME', 'N/A'))
        email = clean_text(row.get('EMAIL', None))
        
        validate_email_entry(email, mrn, name, invalid_emails)
    
    print(f"Found {len(invalid_emails)} invalid emails out of {len(df)} records")
    print()
    
    if invalid_emails:
        print("=== Invalid Email Details ===")
        print("MRN\t\tName\t\t\tOriginal Email\t\t\tCorrected Email")
        print("-" * 120)
        
        for record in invalid_emails:
            mrn = str(record['mrn']).ljust(10)
            name = str(record['name']).ljust(25)[:25]
            original = str(record['email']).ljust(30)[:30]
            corrected = str(record['corrected']).ljust(30)[:30]
            print(f"{mrn}\t{name}\t{original}\t{corrected}")
        
        print()
        print("=== Email Correction Analysis ===")
        fixed_count = sum(1 for record in invalid_emails if record['corrected'] and record['corrected'] != record['email'])
        print(f"Potentially salvageable emails: {fixed_count}")
        print(f"Emails requiring manual fix: {len(invalid_emails) - fixed_count}")
        
        # Save to CSV for further analysis
        df_invalid = pd.DataFrame(invalid_emails)
        output_file = "invalid_emails_analysis.csv"
        df_invalid.to_csv(output_file, index=False)
        print(f"\nDetailed analysis saved to: {output_file}")

if __name__ == "__main__":
    main()
