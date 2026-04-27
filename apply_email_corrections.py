import pandas as pd
import os
import shutil

DATA_FILE = os.path.join('data', '04.April.xlsx')
BACKUP_FILE = DATA_FILE + '.bak'

MRN_COL_CANDIDATES = ['MRN', 'MEMBERSHIPNO', 'MEMBERSHIP_NO', 'MEMBERSHIP NO']

corrections = {
    '03932': lambda s: s.replace('@@', '@').replace('@@', '@').strip().lower(),
    '04535': lambda s: s.replace(' ', '').strip().lower(),
    '04636': lambda s: s.replace(' ', '').strip().lower(),
    '06052': lambda s: (s.replace('@', '.', 1)).strip().lower(),
    # For 06666: ensure multiple emails are comma-separated and lowercased
    '06666': lambda s: ','.join([p.strip().lower() for p in __import__('re').split(r'[;,\s]+', s) if p.strip()])
}

if not os.path.exists(DATA_FILE):
    print(f"Data file not found: {DATA_FILE}")
    raise SystemExit(1)

# Backup
shutil.copy2(DATA_FILE, BACKUP_FILE)
print(f"Backup created: {BACKUP_FILE}")

# Read excel
df = pd.read_excel(DATA_FILE, dtype=str)
original_cols = df.columns.tolist()
# Normalize column names to upper for access
cols_upper = {c.upper(): c for c in original_cols}

mrn_col = None
for cand in MRN_COL_CANDIDATES:
    if cand in cols_upper:
        mrn_col = cols_upper[cand]
        break

if mrn_col is None:
    print("MRN column not found. Columns:", original_cols)
    raise SystemExit(1)

if 'EMAIL' not in cols_upper:
    print('EMAIL column not found. Columns:', original_cols)
    raise SystemExit(1)
email_col = cols_upper['EMAIL']

changes = []

for mrn, fn in corrections.items():
    # MRN in sheet may be numeric or string; compare by zero-padded 5-digit string and plain
    mask = df[mrn_col].astype(str).str.zfill(5).eq(mrn) | df[mrn_col].astype(str).eq(mrn)
    rows = df[mask]
    if rows.empty:
        print(f"No rows found for MRN {mrn}")
        continue
    for idx in rows.index:
        old = str(df.at[idx, email_col]) if pd.notna(df.at[idx, email_col]) else ''
        new = fn(old) if old else old
        if new != old:
            df.at[idx, email_col] = new
            changes.append((mrn, idx, old, new))

# Save back
df.to_excel(DATA_FILE, index=False)
print(f"Applied {len(changes)} corrections and saved to {DATA_FILE}")
for c in changes:
    print(f"MRN {c[0]} (row {c[1]}): '{c[2]}' -> '{c[3]}'")

# Remove cache if present so mailer re-validates
cache_file = 'email_cache.pkl'
if os.path.exists(cache_file):
    os.remove(cache_file)
    print('Removed cache:', cache_file)
else:
    print('No cache file found.')
