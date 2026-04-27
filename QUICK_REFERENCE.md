# Quick Reference - Azure VM Deployment

## 🚀 Quick Start (Copy & Paste)

### Step 1: Transfer Project to VM
```bash
# From your local machine
scp -r . azureuser@YOUR_VM_IP:/opt/ncs-daily-celeb/
```

### Step 2: Run Setup Script
```bash
# SSH into VM
ssh azureuser@YOUR_VM_IP

# Copy the setup script (if not already there)
# Then run it:
sudo bash /opt/ncs-daily-celeb/setup-azure-vm.sh
```

### Step 3: Configure Environment
```bash
sudo nano /opt/ncs-daily-celeb/.env

# Add these lines (replace with your values):
EMAIL_SENDER=your_email@ncs.org.ng
EMAIL_PASSWORD=your_app_password
SMTP_SERVER=mail.ncs.org.ng
SMTP_PORT=587
ADMIN_EMAILS=admin@example.com
SEND_EMAIL_ENABLED=true
```

### Step 4: Deploy Logic App
```bash
# From your local machine
az deployment group create \
  --name ncs-birthday-logic-app \
  --resource-group YOUR_RESOURCE_GROUP \
  --template-file logic-app-template.json \
  --parameters \
    logicAppName="ncs-birthday-notifications" \
    adminEmailAddress=YOUR_EMAIL@example.com
```

### Step 5: Get Webhook & Update .env
```bash
# Get webhook URL
az logic workflow show \
  --resource-group YOUR_RESOURCE_GROUP \
  --name ncs-birthday-notifications \
  --query "definition.triggers.manual" -o json

# Add to .env
AZURE_LOGIC_APPS_WEBHOOK=<paste-url-here>
```

### Step 6: Set Up Cron Job
```bash
# SSH into VM
ssh azureuser@YOUR_VM_IP

# Edit crontab
sudo crontab -e

# Add line (runs 8 AM daily):
0 8 * * * /opt/ncs-daily-celeb/run_daily_celebration.sh

# Save: Ctrl+X → Y → Enter
```

### Step 7: Verify
```bash
# Check cron was added
sudo crontab -l

# Check logs
sudo tail -f /var/log/ncs-birthday.log
```

---

## 🔧 Common Commands Cheat Sheet

### SSH Connection
```bash
ssh azureuser@YOUR_VM_IP
```

### File Transfer
```bash
# Copy file to VM
scp file.txt azureuser@YOUR_VM_IP:/opt/ncs-daily-celeb/

# Copy directory from VM
scp -r azureuser@YOUR_VM_IP:/opt/ncs-daily-celeb/data/ ./local-backup/
```

### Cron Management
```bash
# View cron jobs
sudo crontab -l

# Edit cron jobs
sudo crontab -e

# View cron logs
sudo tail /var/log/syslog | grep CRON

# Remove all cron jobs
sudo crontab -r
```

### Logs
```bash
# View last 50 lines
sudo tail -50 /var/log/ncs-birthday.log

# Follow logs in real-time
sudo tail -f /var/log/ncs-birthday.log

# Search logs
sudo grep "Success\|Error" /var/log/ncs-birthday.log
```

### Test Manually
```bash
# SSH into VM
ssh azureuser@YOUR_VM_IP

cd /opt/ncs-daily-celeb
source venv/bin/activate
python birthday_mailer.py
```

### View/Edit .env
```bash
# View
sudo cat /opt/ncs-daily-celeb/.env

# Edit
sudo nano /opt/ncs-daily-celeb/.env
```

### Python Virtual Environment
```bash
# Activate
source /opt/ncs-daily-celeb/venv/bin/activate

# Install packages
pip install package_name

# List installed packages
pip list
```

### System Commands
```bash
# Check disk space
df -h

# Check memory
free -h

# Check VM uptime
uptime

# Restart VM
sudo reboot

# Check running processes
ps aux | grep python
```

---

## 📋 Troubleshooting Checklist

**Script doesn't run?**
- [ ] Check cron is working: `sudo tail /var/log/syslog | grep CRON`
- [ ] Check script permissions: `ls -la /opt/ncs-daily-celeb/run_daily_celebration.sh`
- [ ] Test manually: `sudo /opt/ncs-daily-celeb/run_daily_celebration.sh`

**No emails sent?**
- [ ] Check .env has correct email credentials
- [ ] Check SEND_EMAIL_ENABLED=true
- [ ] Verify SMTP settings are correct
- [ ] Check logs: `sudo tail /var/log/ncs-birthday.log`

**No notifications?**
- [ ] Check AZURE_LOGIC_APPS_WEBHOOK is set in .env
- [ ] Test webhook URL manually: `curl -X POST <webhook_url> -d '{"status":"Test"}'`
- [ ] Check Logic App is enabled in Azure Portal

**File not found errors?**
- [ ] Check Excel file exists: `ls /opt/ncs-daily-celeb/data/`
- [ ] Verify file naming: `MM.Month.xlsx` (e.g., 04.April.xlsx)
- [ ] Match current month with system date: `date`

**Permission denied?**
- [ ] Add execute permission: `sudo chmod +x /opt/ncs-daily-celeb/run_daily_celebration.sh`
- [ ] Check ownership: `ls -la /opt/ncs-daily-celeb/`

**Python packages missing?**
- [ ] Reinstall: `cd /opt/ncs-daily-celeb && source venv/bin/activate && pip install -r requirements.txt`
- [ ] Check virtual env is activated: `which python` (should show venv path)

---

## 📊 Cron Timing Reference

| Time Pattern | When It Runs |
|---|---|
| `0 8 * * *` | 8:00 AM every day |
| `30 9 * * *` | 9:30 AM every day |
| `0 0 * * *` | Midnight every day |
| `0 8 * * 1-5` | 8:00 AM Mon-Fri only |
| `0 0 1 * *` | Midnight on 1st of each month |
| `*/15 * * * *` | Every 15 minutes |
| `0 8 1-7 * 1` | 8:00 AM on first Monday of month |

---

## 🔗 Useful Links
- [Azure VM Documentation](https://learn.microsoft.com/en-us/azure/virtual-machines/)
- [Linux Cron Tutorial](https://man7.org/linux/man-pages/man5/crontab.5.html)
- [Azure CLI Reference](https://learn.microsoft.com/en-us/cli/azure/)
- [Logic Apps Documentation](https://learn.microsoft.com/en-us/azure/logic-apps/)

---

## 🆘 Support

If you encounter issues:
1. Check logs: `sudo tail -50 /var/log/ncs-birthday.log`
2. Test manually: `cd /opt/ncs-daily-celeb && source venv/bin/activate && python birthday_mailer.py`
3. Review this guide for common issues
4. Check Azure Portal for Logic App status

---

**Last Updated:** April 2026
**Project:** NCS Daily Birthday Celebration
**VM OS:** Ubuntu/Debian Linux
