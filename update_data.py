import shutil
import os
import datetime
from dotenv import load_dotenv
import filecmp
import time

load_dotenv()
DATA_SOURCE = os.getenv("DATA_SOURCE")
DATA_DIR = os.getenv("DATA_DIR", "data")
OUTPUT_FILENAME = os.getenv("OUTPUT_FILENAME")
TARGET_DATE = os.getenv("TARGET_DATE")
CLEAR_SENT_LOG = os.getenv("CLEAR_SENT_LOG", "False").strip().lower() in ["true", "1", "yes"]


def resolve_target_date():
    if TARGET_DATE:
        try:
            return datetime.datetime.strptime(TARGET_DATE, "%Y-%m-%d").date()
        except ValueError:
            raise ValueError("TARGET_DATE must be in YYYY-MM-DD format")
    return datetime.date.today()


def get_default_output_filename(target_date):
    return f"{target_date.strftime('%m')}.{target_date.strftime('%B')}.xlsx"


def update_excel():
    if not DATA_SOURCE:
        print("DATA_SOURCE is not set. Example: set DATA_SOURCE=C:\\path\\to\\members.xlsx")
        return

    if not os.path.exists(DATA_SOURCE):
        print(f"New data file not found: {DATA_SOURCE}")
        return

    target_date = resolve_target_date()
        # Prefer explicit OUTPUT_FILENAME, then TARGET_DATE-based name, otherwise keep the
        # original source filename to avoid accidentally overwriting existing month files.
    if OUTPUT_FILENAME:
        output_filename = OUTPUT_FILENAME
    elif TARGET_DATE:
        output_filename = get_default_output_filename(target_date)
    else:
        output_filename = os.path.basename(DATA_SOURCE)

    os.makedirs(DATA_DIR, exist_ok=True)
    destination = os.path.join(DATA_DIR, output_filename)

    # Resolve absolute paths for comparison
    try:
        src_abs = os.path.abspath(DATA_SOURCE)
        dest_abs = os.path.abspath(destination)
    except Exception:
        src_abs = DATA_SOURCE
        dest_abs = destination

    # If source and destination are identical, nothing to do
    if os.path.exists(src_abs) and src_abs == dest_abs:
        print(f"Source and destination are the same ({dest_abs}); nothing to do.")
        return

    # If destination exists, compare files
    if os.path.exists(destination):
        try:
            same = filecmp.cmp(src_abs, dest_abs, shallow=False)
        except Exception:
            same = False

        if same:
            print(f"Destination already contains identical file: {destination}; nothing to do.")
            return

        # If files differ and user did not provide explicit OUTPUT_FILENAME, back up existing file
        if not OUTPUT_FILENAME:
            timestamp = time.strftime("%Y%m%d%H%M%S")
            backup_name = f"{destination}.backup_{timestamp}"
            shutil.move(destination, backup_name)
            print(f"Existing file moved to backup: {backup_name}")

    # Copy source to destination (overwrite if OUTPUT_FILENAME was explicitly provided)
    shutil.copy(DATA_SOURCE, destination)
    print(f"Excel file updated successfully: {destination}")

    # Clear cache so birthday_mailer re-validates the newly uploaded dataset
    if os.path.exists("email_cache.pkl"):
        os.remove("email_cache.pkl")
        print("Cleared email_cache.pkl")

    if CLEAR_SENT_LOG and os.path.exists("sent_log.pkl"):
        os.remove("sent_log.pkl")
        print("Cleared sent_log.pkl")

if __name__ == "__main__":
    update_excel()
