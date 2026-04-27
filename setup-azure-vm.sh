#!/bin/bash
# Quick Setup Script for Azure VM - NCS Daily Birthday Celebration
# Run this on your Azure VM to automate initial setup

set -e  # Exit on any error

echo "========================================"
echo "NCS Daily Birthday Celebration - VM Setup"
echo "========================================"

# Check if running as root/sudo
if [[ $EUID -ne 0 ]]; then
   echo "This script should be run with sudo"
   exit 1
fi

# Step 1: Update System
echo -e "\n[1/5] Updating system packages..."
apt update && apt upgrade -y

# Step 2: Install Python and Dependencies
echo -e "\n[2/5] Installing Python and dependencies..."
apt install -y python3 python3-pip python3-venv curl wget nano vim

# Step 3: Set up Project Directory
echo -e "\n[3/5] Setting up project directory..."
mkdir -p /opt/ncs-daily-celeb
cd /opt/ncs-daily-celeb

# If this script was transferred with the project, copy files if needed
if [ -f "./birthday_mailer.py" ]; then
    echo "Project files already present in current directory"
else
    echo "ERROR: Project files not found. Please transfer project files first."
    echo "Run: scp -r /local/path/to/project/* azureuser@VM_IP:/opt/ncs-daily-celeb/"
    exit 1
fi

# Step 4: Create Python Virtual Environment
echo -e "\n[4/5] Creating Python virtual environment..."
python3 -m venv /opt/ncs-daily-celeb/venv
source /opt/ncs-daily-celeb/venv/bin/activate

# Install dependencies
echo "Installing Python packages..."
pip install --upgrade pip
pip install -r requirements.txt

# Step 5: Set Permissions and Create Directories
echo -e "\n[5/5] Setting up directories and permissions..."
chmod +x run_daily_celebration.sh
mkdir -p /var/log
touch /var/log/ncs-birthday.log
chmod 666 /var/log/ncs-birthday.log
chmod 755 /opt/ncs-daily-celeb
chown -R $SUDO_USER:$SUDO_USER /opt/ncs-daily-celeb

echo -e "\n========================================"
echo "✅ Setup Complete!"
echo "========================================"
echo ""
echo "Next Steps:"
echo ""
echo "1. Create/Update .env file with your credentials:"
echo "   sudo nano /opt/ncs-daily-celeb/.env"
echo ""
echo "   Required variables:"
echo "   - EMAIL_SENDER"
echo "   - EMAIL_PASSWORD"
echo "   - SMTP_SERVER"
echo "   - SMTP_PORT"
echo "   - ADMIN_EMAILS"
echo "   - SEND_EMAIL_ENABLED (true/false)"
echo ""
echo "2. Verify monthly Excel file exists in:"
echo "   /opt/ncs-daily-celeb/data/MM.Month.xlsx"
echo ""
echo "3. Test the script:"
echo "   cd /opt/ncs-daily-celeb"
echo "   source venv/bin/activate"
echo "   python birthday_mailer.py"
echo ""
echo "4. Set up cron job:"
echo "   sudo crontab -e"
echo "   Add: 0 8 * * * /opt/ncs-daily-celeb/run_daily_celebration.sh"
echo ""
echo "5. For Azure Logic Apps:"
echo "   - Deploy template from logic-app-template.json"
echo "   - Get webhook URL from deployed Logic App"
echo "   - Add AZURE_LOGIC_APPS_WEBHOOK to .env"
echo ""
