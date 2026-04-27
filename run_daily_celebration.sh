#!/bin/bash
# Daily Birthday Celebration Wrapper Script
# This script runs the birthday mailer and sends notifications to Azure Logic Apps

SCRIPT_DIR="/opt/ncs-daily-celeb"
LOG_FILE="/var/log/ncs-birthday.log"
TIMESTAMP=$(date '+%Y-%m-%d %H:%M:%S')
WEBHOOK_URL="${AZURE_LOGIC_APPS_WEBHOOK}"

# Create log directory if it doesn't exist
mkdir -p "$(dirname "$LOG_FILE")"

# Function to send notification to Logic Apps
send_notification() {
    local status=$1
    local message=$2
    local details=$3
    
    if [ -z "$WEBHOOK_URL" ]; then
        echo "[$TIMESTAMP] Webhook URL not configured. Skipping notification." >> "$LOG_FILE"
        return
    fi
    
    curl -X POST "$WEBHOOK_URL" \
        -H "Content-Type: application/json" \
        -d "{
            \"status\": \"$status\",
            \"message\": \"$message\",
            \"timestamp\": \"$TIMESTAMP\",
            \"details\": \"$details\"
        }" >> "$LOG_FILE" 2>&1
}

# Run the birthday mailer
cd "$SCRIPT_DIR"
source venv/bin/activate

echo "[$TIMESTAMP] Starting birthday celebration job..." >> "$LOG_FILE"

python birthday_mailer.py >> "$LOG_FILE" 2>&1
EXIT_CODE=$?

if [ $EXIT_CODE -eq 0 ]; then
    echo "[$TIMESTAMP] Birthday celebration job completed successfully!" >> "$LOG_FILE"
    send_notification "Success" "Daily birthday celebrations completed" "No errors encountered"
else
    echo "[$TIMESTAMP] Birthday celebration job failed with exit code $EXIT_CODE" >> "$LOG_FILE"
    send_notification "Error" "Daily birthday celebrations failed" "Exit code: $EXIT_CODE. Check logs at $LOG_FILE"
fi

exit $EXIT_CODE
