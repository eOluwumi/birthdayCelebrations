import pandas as pd
path = 'data/04.April.xlsx'
df = pd.read_excel(path)
df.columns = df.columns.str.strip().str.upper()
found = False
for key in ['MEMBERSHIPNO', 'MRN']:
    if key in df.columns:
        group = df[df[key].astype(str).str.contains('06666', na=False)]
        if not group.empty:
            found = True
            print('found in', key)
            print(group[[key, 'EMAIL']].to_string(index=False))
if not found:
    print('06666 not found')
