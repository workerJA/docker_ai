#!/bin/bash

# Auto-commit service manager
SERVICE_NAME="auto_commit"
SERVICE_FILE="/home/workerai-ii/Pulpit/docker ai/docker_ai/auto_commit.service"
SCRIPT_DIR="/home/workerai-ii/Pulpit/docker ai/docker_ai"

show_help() {
    echo "Auto-commit service manager"
    echo "Usage: $0 [start|stop|status|restart|enable|disable|logs]"
    echo ""
    echo "Commands:"
    echo "  start   - Start auto-commit service"
    echo "  stop    - Stop auto-commit service"
    echo "  status  - Show service status"
    echo "  restart - Restart auto-commit service"
    echo "  enable  - Enable auto-commit service to start on boot"
    echo "  disable - Disable auto-commit service from starting on boot"
    echo "  logs    - Show service logs"
    echo ""
    echo "Current settings:"
    echo "  Interval: 1800 seconds (30 minutes)"
    echo "  Working directory: $SCRIPT_DIR"
}

case "$1" in
    start)
        echo "Starting auto-commit service..."
        sudo cp "$SERVICE_FILE" /etc/systemd/system/
        sudo systemctl daemon-reload
        sudo systemctl start "$SERVICE_NAME"
        sudo systemctl enable "$SERVICE_NAME"
        echo "Auto-commit service started and enabled"
        ;;
    stop)
        echo "Stopping auto-commit service..."
        sudo systemctl stop "$SERVICE_NAME"
        sudo systemctl disable "$SERVICE_NAME"
        echo "Auto-commit service stopped and disabled"
        ;;
    status)
        echo "Auto-commit service status:"
        sudo systemctl status "$SERVICE_NAME" --no-pager -l
        ;;
    restart)
        echo "Restarting auto-commit service..."
        sudo systemctl restart "$SERVICE_NAME"
        echo "Auto-commit service restarted"
        ;;
    enable)
        echo "Enabling auto-commit service..."
        sudo cp "$SERVICE_FILE" /etc/systemd/system/
        sudo systemctl daemon-reload
        sudo systemctl enable "$SERVICE_NAME"
        echo "Auto-commit service enabled"
        ;;
    disable)
        echo "Disabling auto-commit service..."
        sudo systemctl disable "$SERVICE_NAME"
        echo "Auto-commit service disabled"
        ;;
    logs)
        echo "Auto-commit service logs:"
        sudo journalctl -u "$SERVICE_NAME" -f --no-pager -n 50
        ;;
    *)
        show_help
        ;;
esac
