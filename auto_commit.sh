#!/bin/bash

# Auto-commit script for AI/ML project
# This script automatically commits changes every specified interval

INTERVAL=${1:-3600}  # Default 1 hour (3600 seconds)
LOG_FILE="auto_commit.log"

echo "Starting auto-commit service with interval: $INTERVAL seconds"
echo "Log file: $LOG_FILE"
echo "Press Ctrl+C to stop"

# Function to log messages
log_message() {
    echo "$(date '+%Y-%m-%d %H:%M:%S') - $1" >> "$LOG_FILE"
    echo "$1"
}

# Function to check for changes and commit
auto_commit() {
    cd "/home/workerai-ii/Pulpit/docker ai/docker_ai"

    # Check if there are any changes
    if git status --porcelain | grep -q .; then
        log_message "Changes detected, committing..."

        # Add all changes
        git add .

        # Create commit message with timestamp
        COMMIT_MSG="Auto-commit: $(date '+%Y-%m-%d %H:%M:%S') - AI/ML project updates"

        # Commit changes
        if git commit -m "$COMMIT_MSG"; then
            log_message "Successfully committed changes"

            # Push to remote if configured
            if git remote get-url origin >/dev/null 2>&1; then
                if git push origin feature/linux-setup; then
                    log_message "Successfully pushed to remote repository"
                else
                    log_message "Failed to push to remote repository"
                fi
            fi
        else
            log_message "Failed to commit changes"
        fi
    else
        log_message "No changes detected"
    fi
}

# Main loop
while true; do
    auto_commit
    log_message "Waiting $INTERVAL seconds until next check..."
    sleep "$INTERVAL"
done
