# Azure VM Deployment Guide - Daily Birthday Celebration

## Overview
This guide walks you through deploying the NCS Daily Birthday Celebration project to an Azure Linux VM with automated daily execution and email notifications via Azure Logic Apps.

---

## Prerequisites
- Azure VM running Ubuntu/Debian (Linux)
- SSH access to the VM
- Azure subscription with ability to create Logic Apps
- Email credentials for sending birthday wishes

---

## Part 1: Deploy the Project to Azure VM

### 1.1 Transfer Project Files to VM

```bash
# From your local machine, transfer the project
# Replace 'your-vm-ip' with your actual VM IP and 'azureuser' with your username
scp -r . azureuser@your-vm-ip:/opt/ncs-daily-celeb/

# Or if you prefer using git (recommended for future updates):
# First, push your project to a GitHub/GitLab repo, then:
ssh azureuser@your-vm-ip
mkdir -p /opt/ncs-daily-celeb
cd /opt/ncs-daily-celeb
git clone <your-repo-url> .
```

### 1.2 Install Dependencies on VM

```bash
# SSH into your VM
ssh azureuser@your-vm-ip

# Update system packages
sudo apt update && sudo apt upgrade -y

# Install Python and pip
sudo apt install -y python3 python3-pip python3-venv curl wget

# Navigate to project directory
cd /opt/ncs-daily-celeb

# Create and activate virtual environment
python3 -m venv venv
source venv/bin/activate

# Install Python dependencies
pip install -r requirements.txt
```

### 1.3 Configure Environment Variables

```bash
# SSH into VM (if not already connected)
ssh azureuser@your-vm-ip

# Create .env file with proper permissions
sudo nano /opt/ncs-daily-celeb/.env
```

Add your configuration (replace placeholders):
```
# Email Sender Credentials
EMAIL_SENDER=your_email@ncs.org.ng
EMAIL_PASSWORD=your_app_password
SMTP_SERVER=mail.ncs.org.ng
SMTP_PORT=587

# Admin notification emails (comma-separated)
ADMIN_EMAILS=admin@example.com,manager@example.com

# Enable email sending (set to true for production)
SEND_EMAIL_ENABLED=true

# Azure Logic Apps webhook (will be set up in Part 2)
AZURE_LOGIC_APPS_WEBHOOK=https://prod-xxx.eastus.logic.azure.com:443/workflows/xxxxx/triggers/manual/paths/invoke?api-version=2016-06-01&sp=%2Ftriggers%2Fmanual%2Frun&sv=1.0&sig=xxxxx
```

### 1.4 Prepare Monthly Data Files

```bash
# On your VM, ensure the data directory exists with current month's file
cd /opt/ncs-daily-celeb/data

# Example: If deploying in April 2026, you need:
# 04.April.xlsx (or the current month file)

# You can transfer this via SCP:
# scp 04.April.xlsx azureuser@your-vm-ip:/opt/ncs-daily-celeb/data/
```

### 1.5 Test the Project Manually

```bash
# SSH into VM if not already connected
ssh azureuser@your-vm-ip

# Navigate to project
cd /opt/ncs-daily-celeb
source venv/bin/activate

# Run the birthday mailer in dry-run mode first
export SEND_EMAIL_ENABLED=false
python birthday_mailer.py

# Check output
cat /var/log/ncs-birthday.log  # (if cron already running)
```

---

## Part 2: Set Up Azure Logic Apps for Notifications

### 2.1 Deploy Logic App via Azure CLI

```bash
# From your local machine, deploy the Logic App template
# First, get your subscription ID
az account show --query id

# Set variables
SUBSCRIPTION_ID="your-subscription-id"
RESOURCE_GROUP="your-resource-group"
ADMIN_EMAIL="your-admin-email@example.com"
LOCATION="eastus"  # Change to your preferred region

# Deploy the template
az deployment group create \
  --name ncs-birthday-logic-app \
  --resource-group $RESOURCE_GROUP \
  --template-file logic-app-template.json \
  --parameters \
    logicAppName="ncs-birthday-notifications" \
    adminEmailAddress=$ADMIN_EMAIL \
    location=$LOCATION
```

### 2.2 Get the Webhook URL

```bash
# After deployment completes, get the Logic App's HTTP endpoint
az logic workflow show \
  --resource-group $RESOURCE_GROUP \
  --name ncs-birthday-notifications \
  --query "definition.triggers.manual.inputs.path" -o tsv

# Or view in Azure Portal:
# 1. Go to your Resource Group
# 2. Click on "ncs-birthday-notifications" Logic App
# 3. Click "Edit" 
# 4. Find the first trigger (HTTP request)
# 5. Copy the entire webhook URL from "HTTP POST URL" field
```

### 2.3 Update VM Environment

```bash
# SSH into your VM
ssh azureuser@your-vm-ip

# Update .env with the webhook URL
sudo nano /opt/ncs-daily-celeb/.env

# Add/update this line with the URL from step 2.2:
AZURE_LOGIC_APPS_WEBHOOK=https://prod-xxx.logic.azure.com/workflows/...
```

---

## Part 3: Set Up Automated Daily Execution

### 3.1 Copy the Wrapper Script

```bash
# The script should already be in your project
# Make it executable on the VM
ssh azureuser@your-vm-ip

sudo chmod +x /opt/ncs-daily-celeb/run_daily_celebration.sh
```

### 3.2 Create Cron Job

```bash
# SSH into your VM
ssh azureuser@your-vm-ip

# Open crontab editor
sudo crontab -e

# Add this line (runs daily at 8:00 AM):
0 8 * * * /opt/ncs-daily-celeb/run_daily_celebration.sh

# To run at a different time, modify the first two numbers:
# Format: minute hour day month dayofweek
# Examples:
# 0 9 * * *    = 9:00 AM daily
# 30 8 * * 1-5 = 8:30 AM on weekdays only
# 0 0 1 * *    = Midnight on the 1st of each month

# Save and exit (Ctrl+X, then Y, then Enter for nano)
```

### 3.3 Verify Cron Job is Set

```bash
# Check that cron job was added
sudo crontab -l

# Check system logs
sudo tail -f /var/log/syslog | grep CRON

# Check birthday log
sudo tail -f /var/log/ncs-birthday.log
```

---

## Part 4: Optional - Set Up Systemd Service (Alternative to Cron)

If you prefer using systemd instead of cron:

### 4.1 Create Service File

```bash
# SSH into VM
ssh azureuser@your-vm-ip

# Create service file
sudo nano /etc/systemd/system/ncs-birthday.service
```

Add this content:
```ini
[Unit]
Description=NCS Daily Birthday Celebration
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=azureuser
WorkingDirectory=/opt/ncs-daily-celeb
ExecStart=/opt/ncs-daily-celeb/run_daily_celebration.sh
Restart=on-failure
RestartSec=60
StandardOutput=append:/var/log/ncs-birthday.log
StandardError=append:/var/log/ncs-birthday.log

[Install]
WantedBy=multi-user.target
```

### 4.2 Create Timer

```bash
# Create timer file
sudo nano /etc/systemd/system/ncs-birthday.timer
```

Add this content:
```ini
[Unit]
Description=NCS Daily Birthday Celebration Timer
Requires=ncs-birthday.service

[Timer]
OnCalendar=daily
OnCalendar=*-*-* 08:00:00
Persistent=true

[Install]
WantedBy=timers.target
```

### 4.3 Enable and Start

```bash
# Reload systemd daemon
sudo systemctl daemon-reload

# Enable the timer
sudo systemctl enable ncs-birthday.timer

# Start the timer
sudo systemctl start ncs-birthday.timer

# Check status
sudo systemctl status ncs-birthday.timer
sudo systemctl list-timers --all
```

---

## Monitoring & Troubleshooting

### Check Logs
```bash
# View recent logs
sudo tail -50 /var/log/ncs-birthday.log

# Follow logs in real-time
sudo tail -f /var/log/ncs-birthday.log

# Check cron logs
sudo grep CRON /var/log/syslog | tail -20
```

### Test the Full Workflow
```bash
# SSH into VM
ssh azureuser@your-vm-ip

# Run the script manually to test
sudo /opt/ncs-daily-celeb/run_daily_celebration.sh

# Check the log
sudo tail -20 /var/log/ncs-birthday.log

# You should receive an email notification from Logic Apps
```

### Common Issues

**Issue: Script doesn't run**
- Check cron job: `sudo crontab -l`
- Check permissions: `ls -la /opt/ncs-daily-celeb/run_daily_celebration.sh`
- View cron logs: `sudo tail /var/log/syslog | grep CRON`

**Issue: No notifications received**
- Check webhook URL in .env file
- Test Logic App manually from Azure Portal
- Check if Office 365 connection is authorized

**Issue: Excel file not found**
- Verify file exists: `ls -la /opt/ncs-daily-celeb/data/`
- Check file naming format: `MM.Month.xlsx` (e.g., `04.April.xlsx`)
- Current month should match server date

---

## Maintenance

### Update the Project
```bash
# SSH into VM
ssh azureuser@your-vm-ip
cd /opt/ncs-daily-celeb

# Pull latest changes (if using git)
git pull origin main

# Reinstall dependencies if changed
source venv/bin/activate
pip install -r requirements.txt
```

### Monthly Data File Updates
```bash
# Before the 1st of each month, upload the new month's Excel file
# From your local machine:
scp new_month_file.xlsx azureuser@your-vm-ip:/opt/ncs-daily-celeb/data/

# Example for May:
# scp 05.May.xlsx azureuser@your-vm-ip:/opt/ncs-daily-celeb/data/
```

### Rotate Logs
```bash
# SSH into VM and set up log rotation
sudo nano /etc/logrotate.d/ncs-birthday
```

Add:
```
/var/log/ncs-birthday.log {
    daily
    missingok
    rotate 30
    compress
    delaycompress
    notifempty
}
```

---

## Summary

✅ **You now have:**
- Project deployed to Azure VM
- Daily automated execution at 8:00 AM via cron
- Email notifications via Azure Logic Apps for success/failure
- Logs stored locally for monitoring
- Easy monthly data file updates

🚀 **Next Steps:**
1. Transfer your project to VM (Step 1.1)
2. Install dependencies (Step 1.2-1.3)
3. Deploy Logic App (Step 2.1)
4. Set up cron job (Step 3.2)
5. Test everything (Part 4)

---

## Additional Resources
- [Azure Logic Apps Documentation](https://learn.microsoft.com/en-us/azure/logic-apps/)
- [Linux Cron Job Tutorial](https://www.cyberciti.biz/faq/how-to-install-run-cron-jobs-in-linux/)
- [Python Virtual Environments](https://docs.python.org/3/tutorial/venv.html)
