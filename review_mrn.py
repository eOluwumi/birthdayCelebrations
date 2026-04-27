import pandas as pd
from pathlib import Path

path = Path('data/04.April.xlsx')
if not path.exists():
    raise FileNotFoundError(f"Missing file: {path}")

df = pd.read_excel(path)
df.columns = df.columns.str.strip().str.upper()

for mrn in ['06052', '06666']:
    row = df[df['MRN'].astype(str).str.zfill(5) == mrn]
    if row.empty:
        row = df[df['MRN'] == int(mrn)]
    print('---', mrn, 'results ---')
    if row.empty:
        print('not found')
    else:
        print(row[['MRN', 'FULLNAME', 'EMAIL', 'DOB']].to_string(index=False))

out = Path('data/06666_06052_review.csv')
filtered = df[df['MRN'].astype(str).str.zfill(5).isin(['06052', '06666'])]
filtered.to_csv(out, index=False)
print('\nSaved review CSV:', out.resolve())