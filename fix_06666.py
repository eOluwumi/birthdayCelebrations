import pandas as pd
import shutil

data_path = 'data/04.April.xlsx'
backup_path = data_path + '.fix06666.bak'
shutil.copy2(data_path, backup_path)

print('Backup created:', backup_path)

xl = pd.read_excel(data_path)

# Try MRN or MEMBERSHIPNO column name
mrn_col = None
for candidate in ['MRN', 'MEMBERSHIPNO', 'MEMBERSHIP_NO', 'MEMBERSHIPNO']:
    if candidate in xl.columns:
        mrn_col = candidate
        break

if mrn_col is None:
    raise ValueError('MRN column not found')

print('Using MRN column:', mrn_col)

updated = 0
for i, row in xl.iterrows():
    mrn = str(row.get(mrn_col, '')).strip()
    if mrn == '06052':
        raw_email = str(row.get('EMAIL', '')).strip().lower().replace(' ', '')
        if '@' in raw_email:
            parts = raw_email.split('@', 1)
            raw_email = parts[0] + '@' + parts[1]
        # If it has first @ as dot, replace first wrong char if this is broken form
        if '@' not in raw_email and '.@' in raw_email:
            raw_email = raw_email.replace('.@', '@', 1)
        xl.at[i, 'EMAIL'] = raw_email
        print('06052:', raw_email)
        updated += 1
    if mrn == '06666':
        raw_email = str(row.get('EMAIL', '')).strip().lower()
        # normalize separators
        raw_email = raw_email.replace(' ', '').replace(';', ',')
        if ',' in raw_email:
            emails = [e.strip() for e in raw_email.split(',') if e.strip()]
            xl.at[i, 'EMAIL'] = ','.join(emails)
            print('06666:', xl.at[i, 'EMAIL'])
            updated += 1

if updated == 0:
    print('No rows updated for MRN 06052 or 06666')
else:
    xl.to_excel(data_path, index=False)
    print('Updated rows:', updated)
