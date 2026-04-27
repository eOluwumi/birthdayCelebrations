import os
import datetime
import pickle
import pandas as pd

from birthday_mailer import get_monthly_excel_file_path


def resolve_target_date():
    target_date_value = os.getenv("TARGET_DATE")
    if target_date_value:
        try:
            return datetime.datetime.strptime(target_date_value, "%Y-%m-%d").date()
        except ValueError:
            raise ValueError("TARGET_DATE must be in YYYY-MM-DD format")
    return datetime.date.today()


def main():
    target_date = resolve_target_date()
    excel_file = get_monthly_excel_file_path(
        datetime.datetime.combine(target_date, datetime.time.min)
    )

    try:
        print(f"📊 Reading Excel file: {excel_file}")
        print(f"📅 Target date: {target_date}")
        df = pd.read_excel(excel_file)
        df.columns = df.columns.str.strip().str.upper()

        if "EMAIL" not in df.columns or "DOB" not in df.columns:
            print("❌ Excel file missing EMAIL or DOB columns")
            print(f"Available columns: {list(df.columns)}")
            return

        df["DOB"] = pd.to_datetime(df["DOB"], errors="coerce")

        target_birthdays = df[
            (df["DOB"].dt.month == target_date.month)
            & (df["DOB"].dt.day == target_date.day)
        ]

        print(f"🎂 Number of birthdays on {target_date}: {len(target_birthdays)}")

        # Get unique emails
        all_emails = set()
        for _, row in target_birthdays.iterrows():
            email = row["EMAIL"]
            if pd.notna(email):
                emails = str(email).replace(" ", "").split(",")
                for email_value in emails:
                    if email_value:
                        all_emails.add(email_value.lower().strip())

        print(f"📧 Number of unique emails on {target_date}: {len(all_emails)}")

        # Load sent log
        sent_log = {}
        if os.path.exists("sent_log.pkl"):
            with open("sent_log.pkl", "rb") as f:
                sent_log = pickle.load(f)

        target_key = target_date.strftime("%Y-%m-%d")
        sent_for_target = {
            str(email).lower().strip() for email in sent_log.get(target_key, set())
        }

        print(f"✉️  Number of emails sent on {target_date}: {len(sent_for_target)}")

        # Find emails not sent
        not_sent = all_emails - sent_for_target
        print(f"🔍 Number of emails not sent on {target_date}: {len(not_sent)}")

        if not_sent:
            print(f"\n📋 Emails that were not sent on {target_date}:")
            for email in sorted(not_sent):
                print(f"  - {email}")

            print(f"\n👥 Recipients with emails not sent on {target_date}:")
            for email in sorted(not_sent):
                mask = target_birthdays["EMAIL"].str.contains(
                    email, case=False, na=False, regex=False
                )
                matching_rows = target_birthdays[mask]

                for _, row in matching_rows.iterrows():
                    name = row.get("FULLNAME", "N/A")
                    if pd.isna(name):
                        name = "N/A"
                    print(f"  - {name} ({email})")

        print("\n✅ Check completed successfully")

    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        print(traceback.format_exc())


if __name__ == "__main__":
    main()
