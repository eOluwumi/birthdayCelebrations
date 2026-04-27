
import pickle
import os

SENT_LOG_FILE_PATH = 'sent_log.pkl'

try:
    if os.path.exists(SENT_LOG_FILE_PATH):
        with open(SENT_LOG_FILE_PATH, 'rb') as f:
            sent_log = pickle.load(f)
        
        print("Sent Log Contents:")
        print("=" * 50)
        
        if isinstance(sent_log, dict):
            print(f"Total dates with sent emails: {len(sent_log)}")
            
            for date, emails in sent_log.items():
                print(f"\nDate: {date}")
                print(f"Emails sent: {len(emails)}")
                
                if len(emails) > 0:
                    for email in emails:
                        print(f"  - {email}")
        else:
            print("Error: Sent log is not in dictionary format")
    else:
        print("No sent log file found")
        
except Exception as e:
    print(f"Error reading sent log: {e}")
    import traceback
    print(traceback.format_exc())
