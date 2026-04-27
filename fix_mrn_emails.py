import pandas as pd
import os
import shutil
import re

DATA_FILE = os.path.join('data', '04.April.xlsx')
BACKUP = DATA_FILE + '.bak'

if not os.path.exists(DATA_FILE):
    print('Data file not found:', DATA_FILE)
    raise SystemExit(1)

# Backup
shutil.copy2(DATA_FILE, BACKUP)
print('Backup created:', BACKUP)

# Read
df = pd.read_excel(DATA_FILE)
orig_cols = df.columns.tolist()
cols_upper = {c.strip().upper(): c for c in orig_cols}

# Find MRN column
mrn_candidates = ['MRN', 'MEMBERSHIPNO', 'MEMBERSHIP_NO', 'MEMBERSHIP NO']
mrn_col = None
for cand in mrn_candidates:
    if cand in cols_upper:
        mrn_col = cols_upper[cand]
        break

if mrn_col is None:
    print('MRN column not found; aborting')
    raise SystemExit(1)

# Find EMAIL column
email_col = None
if 'EMAIL' in cols_upper:
    email_col = cols_upper['EMAIL']

if email_col is None:
    print('EMAIL column not found; aborting')
    raise SystemExit(1)


def norm_mrn(val):
    if pd.isna(val):
        return ''
    s = re.sub(r'[^0-9]', '', str(val))
    return s.zfill(5)


def split_emails(s):
    if pd.isna(s):
        return []
    t = str(s).strip()
    if not t:
        return []
    parts = [p.strip() for p in re.split(r'[;,]+', t) if p.strip()]
    return parts

changed = 0
for idx, row in df.iterrows():
    mrn = norm_mrn(row.get(mrn_col))
    email_val = row.get(email_col)
    if mrn == '06052':
        if pd.isna(email_val):
            continue
        s = str(email_val).strip()
        s = s.replace(' ', '')
        if s.count('@') >= 2:
            parts = s.split('@', 1)
            s = parts[0] + '.' + parts[1]
        s = s.lower()
        df.at[idx, email_col] = s
        changed += 1
        print('Fixed MRN 06052 at row {}: {}'.format(idx, s))

    if mrn == '06666':
        if pd.isna(email_val):
            continue
        parts = split_emails(email_val)
        if len(parts) < 2:
            parts = [p for p in re.split(r'\s+', str(email_val)) if p and '@' in p]
        parts = [p.strip().lower().replace(' ', '') for p in parts if p.strip()]
        if parts:
            df.at[idx, email_col] = ','.join(parts)
            changed += 1
            print('Split MRN 06666 at row {}: {}'.format(idx, parts))

print('Total rows changed: {}'.format(changed))

# Save back
df.to_excel(DATA_FILE, index=False)
print('Saved modified file:', DATA_FILE)

# Clear cache
cache = 'email_cache.pkl'
if os.path.exists(cache):
    os.remove(cache)
    print('Cleared cache:', cache)
else:
    print('No cache file to clear')
