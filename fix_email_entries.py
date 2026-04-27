import pandas as pd
from pathlib import Path

path = Path('data/04.April.xlsx')
if not path.exists():
    raise FileNotFoundError(f"Missing file {path}")

print('Loading', path)
df = pd.read_excel(path)
df.columns = df.columns.str.strip().str.upper()

# Apply fixes exactly
mask_06052 = df['MEMBERSHIPNO'].astype(str).str.zfill(5) == '06052'
if mask_06052.any():
    old = df.loc[mask_06052, 'EMAIL'].iloc[0]
    df.loc[mask_06052, 'EMAIL'] = 'krystallaurel.ng@gmail.com'
    print('06052:', old, '->', df.loc[mask_06052, 'EMAIL'].iloc[0])
else:
    print('06052 not found')

mask_06666 = df['MEMBERSHIPNO'].astype(str).str.zfill(5) == '06666'
if mask_06666.any():
    old = df.loc[mask_06666, 'EMAIL'].iloc[0]
    corrected = 'harrisoft@yahoo.com,info@harrisoftltd.com'
    df.loc[mask_06666, 'EMAIL'] = corrected
    print('06666:', old, '->', corrected)
else:
    print('06666 not found')

# lower-case all emails for consistency
if 'EMAIL' in df.columns:
    df['EMAIL'] = df['EMAIL'].astype(str).str.lower().str.replace('\\s+', '', regex=True)

bkp = Path('data/04.April.xlsx.bak')
if bkp.exists():
    bkp = Path(f"data/04.April.xlsx.bak.{pd.Timestamp.now().strftime('%Y%m%d%H%M%S')}")
path.rename(bkp)
print('Backup created:', bkp)

path.parent.mkdir(parents=True, exist_ok=True)
df.to_excel(path, index=False)
print('Saved fixed file:', path)
