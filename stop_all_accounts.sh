#!/bin/bash
# Stop All Gmail AI Auto-Reply Accounts

echo "🛑 Stopping Gmail AI Multi-Account Monitor..."

# Check if PID file exists
if [ -f .gmail_monitor_pids ]; then
    echo "📄 Found process ID file, stopping tracked processes..."
    
    while IFS= read -r PID; do
        if [ -n "$PID" ] && kill -0 "$PID" 2>/dev/null; then
            kill "$PID"
            echo "   ✅ Stopped process $PID"
        else
            echo "   ⚠️  Process $PID not running"
        fi
    done < .gmail_monitor_pids
    
    rm .gmail_monitor_pids
    echo "🗑️  Removed PID file"
else
    echo "📄 No PID file found, stopping any gmail_ai_scheduler.py processes..."
    
    # Find and kill any gmail_ai_scheduler.py processes
    PIDS=$(pgrep -f "gmail_ai_scheduler.py")
    
    if [ -n "$PIDS" ]; then
        echo "$PIDS" | while read -r PID; do
            kill "$PID" 2>/dev/null
            echo "   ✅ Stopped process $PID"
        done
    else
        echo "   ℹ️  No gmail_ai_scheduler.py processes found"
    fi
fi

echo ""
echo "✅ All Gmail AI monitors stopped"
echo ""
echo "📊 To check if any processes are still running:"
echo "   ps aux | grep gmail_ai_scheduler"