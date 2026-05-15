# NCS Birthday Celebration Automation — Operations Guide

## Purpose

This system automates daily birthday greetings for Nigeria Computer Society (NCS) members using approved monthly membership birthday datasets. It supports member engagement, reduces manual repetition, and provides a repeatable institutional automation pattern for future NCS workflows.

The system is designed to run quietly and reliably with controlled cloud cost, private access, local runtime secrets, and clear logs.

## Current Operating Model

```text
Azure Automation
  → starts vm-ollama-lab-01 at 8:30 AM WAT

Linux cron on vm-ollama-lab-01
  → runs birthdayCelebrations at 9:00 AM WAT

birthday_mailer.py
  → loads current monthly Excel dataset
  → validates/processes member records
  → sends or skips emails based on SEND_EMAIL
  → generates report output
  → writes logs and notifications

Azure auto-shutdown
  → deallocates vm-ollama-lab-01 at 6:00 PM WAT
```

## Infrastructure

| Component | Value |
|---|---|
| Azure VM | `vm-ollama-lab-01` |
| VM access | Tailscale + SSH key |
| Tailscale VM IP | `100.71.153.60` |
| Linux user | `azureuser` |
| Project path | `/PROJECT2026/cronjobs/ncsbirthday/birthdayCelebrations` |
| Automation Account | `aa-ncs-automation-01` |
| Automation Resource Group | `rg-ncs-automation` |
| VM Resource Group | `rg-ai-lab-ollama` |
| Runbook | `Start-vm-ollama-lab-01` |
| Daily VM start | `8:30 AM WAT` |
| Daily birthday cron | `9:00 AM WAT` |
| VM auto-shutdown | `6:00 PM WAT` |

## Access

Primary SSH access is through Tailscale:

```powershell
ssh -i $env:USERPROFILE\.ssh\vm-ollama-lab-01_key.pem azureuser@100.71.153.60
```

This avoids dependency on changing home/office public IP addresses.

Required conditions:

```text
1. VM must be running.
2. Tailscale must be active on the local PC.
3. Tailscale must be active on the VM.
4. The private SSH key must exist on the local PC.
```

## Repository

GitHub repository:

```text
https://github.com/eOluwumi/birthdayCelebrations.git
```

Production path on VM:

```bash
cd /PROJECT2026/cronjobs/ncsbirthday/birthdayCelebrations
```

Code is stored in GitHub. Runtime secrets and member datasets are not committed.

## Runtime Files and Folders

Expected structure:

```text
birthdayCelebrations/
  .env
  .venv/
  birthday_mailer.py
  run_daily_celebration.sh
  requirements.txt
  data/
  picture/
  01_january2026_reports/
  02_february2026_reports/
  03_march2026_reports/
  04_april2026_reports/
  05_may2026_reports/
  cron.log
```

The script expects monthly Excel files inside:

```text
data/
```

Examples:

```text
data/01.January2026.xlsx
data/02.February.xlsx
data/03.March.xlsx
data/04.April.xlsx
data/05.may.xlsx
```

The report folder is generated dynamically using this pattern:

```text
MM_monthYYYY_reports
```

Example:

```text
05_may2026_reports
06_june2026_reports
```

## Secrets and Data Protection

`.env` contains sensitive runtime values and must never be committed to GitHub.

Recommended permission:

```bash
chmod 600 .env
```

Member datasets contain personally identifiable information and should not be pasted into public tools or chat systems. For troubleshooting, use summaries, counts, redacted samples, or masked email addresses only.

Recommended data permissions:

```bash
chmod 700 data
chmod 600 data/*.xlsx
```

## Daily Cron

The main cron entry should be:

```cron
0 9 * * * /PROJECT2026/cronjobs/ncsbirthday/birthdayCelebrations/run_daily_celebration.sh >> /PROJECT2026/cronjobs/ncsbirthday/birthdayCelebrations/cron.log 2>&1
```

Confirm cron entries:

```bash
crontab -l
```

Confirm cron service:

```bash
systemctl status cron --no-pager
```

Confirm timezone:

```bash
timedatectl
date
```

Expected timezone:

```text
Africa/Lagos / WAT
```

Set timezone if needed:

```bash
sudo timedatectl set-timezone Africa/Lagos
```

## Daily Verification

After 9:00 AM WAT, verify execution:

```bash
cd /PROJECT2026/cronjobs/ncsbirthday/birthdayCelebrations
tail -100 cron.log
```

Expected indicators:

```text
Birthday celebration job completed successfully.
Emails Sent: X
Send Failures: 0
Skipped Sends: X when SEND_EMAIL=False
```

## SEND_EMAIL Control

The `.env` variable `SEND_EMAIL` controls whether member birthday emails are sent.

```env
SEND_EMAIL=False
```

Dry-run mode: member emails are skipped. Logs and analytics should still show detected birthdays and skipped sends.

```env
SEND_EMAIL=True
```

Live mode: member birthday emails are sent.

Before enabling live mode, confirm the dataset, date, report folder, and notification behavior.

## Monthly Dataset Update Process

On or before the first day of each month:

```text
1. Obtain the latest approved membership birthday dataset.
2. Place the monthly Excel file in data/.
3. Use the expected naming style, for example: data/06.June.xlsx.
4. Run a dry test with SEND_EMAIL=False.
5. Review total rows, valid emails, invalid emails, corrections, and birthdays found.
6. Confirm report folder creation for the new month.
7. Switch SEND_EMAIL=True only when ready for live sending.
```

Suggested monthly report folder for June 2026:

```text
06_june2026_reports
```

## Useful Commands

Enter VM:

```powershell
ssh -i $env:USERPROFILE\.ssh\vm-ollama-lab-01_key.pem azureuser@100.71.153.60
```

Go to project:

```bash
cd /PROJECT2026/cronjobs/ncsbirthday/birthdayCelebrations
```

Activate environment:

```bash
source .venv/bin/activate
```

Run manually:

```bash
python birthday_mailer.py
```

Run through wrapper:

```bash
./run_daily_celebration.sh
```

Check log:

```bash
tail -100 cron.log
```

Check Git state:

```bash
git status
git log --oneline -5
```

## En Passant Improvement Moves

These are quiet follow-up moves to strengthen the system without disrupting daily operations.

### 1. Commit the corrected runner script

The VM runner script was corrected for the Azure deployment path. If it contains no secrets, commit it:

```bash
grep -Ei "password|secret|token|key|smtp|webhook" run_daily_celebration.sh

git add run_daily_celebration.sh
git commit -m "Fix Azure VM runner path for scheduled birthday automation"
git push origin main
```

### 2. Admin-only report behavior

Improve the script so that:

```text
SEND_EMAIL=False → skip member emails but still send admin report
SEND_EMAIL=True  → send member emails and admin report
```

This allows safe dry-runs while keeping administrators informed.

### 3. Log rotation

Prevent `cron.log` from growing indefinitely.

Possible future logrotate file:

```text
/PROJECT2026/cronjobs/ncsbirthday/birthdayCelebrations/cron.log {
    weekly
    rotate 8
    compress
    missingok
    notifempty
    copytruncate
}
```

### 4. Monthly readiness report

Create a first-day-of-month check that verifies:

```text
- New dataset exists
- Expected month file is found
- Email/domain validation runs
- Invalid email list is summarized
- Admin receives readiness summary
```

### 5. Dedicated automation VM later

If the system becomes production-critical, move it from `vm-ollama-lab-01` to a smaller dedicated VM:

```text
vm-ncs-automation-01
```

This would separate AI/Ollama experiments from stable NCS automations.

### 6. Push reports to institutional storage

Future target:

```text
Daily/monthly reports → SharePoint / OneDrive / approved NCS storage
```

### 7. Generalize into NCS Automation Lab

Use this pattern for other approved NCS workflows:

```text
- Weekly report generation
- Membership data quality checks
- Conference reminder scheduling
- Invalid email/domain validation
- RISE 2026 outreach tracking
- NCS knowledge assistant updates
```

## Current Operational Rhythm

```text
8:30 AM WAT  → Azure Automation starts vm-ollama-lab-01
9:00 AM WAT  → cron runs birthdayCelebrations
After run     → logs/reports/notifications confirm execution
6:00 PM WAT  → Azure auto-shutdown deallocates VM
```

## Stewardship Note

This automation exists to serve NCS members and improve institutional efficiency. The goal is not merely to run a script, but to establish a reliable, governed, and repeatable automation standard for future NCS digital operations.
