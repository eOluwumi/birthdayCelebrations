import pandas as pd
f='data/04.April.xlsx'
print('Reading',f)
df=pd.read_excel(f,dtype=str)
cols=df.columns.tolist()
print('Columns:',cols)
mrn_col=None
for cand in ['MRN','MEMBERSHIPNO','MEMBERSHIP_NO','MEMBERSHIP NO']:
    for c in cols:
        if c.upper()==cand:
            mrn_col=c
            break
    if mrn_col:
        break
print('MRN col:',mrn_col)
email_col=None
for c in cols:
    if c.upper()=='EMAIL':
        email_col=c
        break
print('Email col:',email_col)
if mrn_col is None or email_col is None:
    print('Required columns not found')
    raise SystemExit(1)
mask = df[mrn_col].astype(str).str.zfill(5).eq('06666') | df[mrn_col].astype(str).eq('06666')
rows = df[mask]
print('Found rows count:', len(rows))
if len(rows):
    for idx,row in rows.iterrows():
        print('Row',idx,'MRN=',row[mrn_col],'EMAIL=',row[email_col])
else:
    print('No MRN 06666 found')
