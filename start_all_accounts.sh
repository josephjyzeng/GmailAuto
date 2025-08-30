#!/bin/bash
# Start All Gmail AI Auto-Reply Accounts

# Get the directory where this script is located
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

# Load environment variables
export ANTHROPIC_API_KEY=$(grep ANTHROPIC_API_KEY .env | cut -d'=' -f2)

# Check if API key is loaded
if [ -z "$ANTHROPIC_API_KEY" ]; then
    echo "❌ Error: ANTHROPIC_API_KEY not found in .env file"
    exit 1
fi

echo "🚀 Starting Gmail AI Multi-Account Monitor..."
echo "🤖 AI Model: Claude Haiku"
echo "📁 Working Directory: $SCRIPT_DIR"
echo ""

# Array to store background process IDs
PIDS=()

# Start Main Account (j.zeng@housesigma.com)
echo "📧 Starting Main Account: j.zeng@housesigma.com"
if [ "$1" = "--background" ] || [ "$1" = "-bg" ]; then
    nohup .venv/bin/python gmail_ai_scheduler.py --status-interval 10 > gmail_ai_monitor_main.log 2>&1 &
    MAIN_PID=$!
    PIDS+=($MAIN_PID)
    echo "   ✅ Started in background (PID: $MAIN_PID)"
    echo "   📄 Log: gmail_ai_monitor_main.log"
else
    echo "   ⚠️  Use --background to run in background mode"
fi

# Start Personal Account (joey.arzi@gmail.com)
if [ -d "account_personal" ]; then
    echo "📧 Starting Personal Account: joey.arzi@gmail.com"
    cd account_personal
    if [ "$1" = "--background" ] || [ "$1" = "-bg" ]; then
        nohup ../.venv/bin/python ../gmail_ai_scheduler.py --config gmail_config.json --credentials credentials.json --token token.json --status-interval 10 > gmail_monitor.log 2>&1 &
        PERSONAL_PID=$!
        PIDS+=($PERSONAL_PID)
        echo "   ✅ Started in background (PID: $PERSONAL_PID)"
        echo "   📄 Log: account_personal/gmail_monitor.log"
        cd "$SCRIPT_DIR"
    else
        echo "   ⚠️  Use --background to run in background mode"
        cd "$SCRIPT_DIR"
    fi
else
    echo "❌ Personal account not found (account_personal directory missing)"
fi

# Add any other accounts found
for account_dir in account_*; do
    if [ -d "$account_dir" ] && [ "$account_dir" != "account_personal" ]; then
        account_name=$(echo $account_dir | sed 's/account_//')
        echo "📧 Starting Account: $account_name"
        cd "$account_dir"
        if [ "$1" = "--background" ] || [ "$1" = "-bg" ]; then
            nohup ../.venv/bin/python ../gmail_ai_scheduler.py --config gmail_config.json --credentials credentials.json --token token.json --status-interval 10 > gmail_monitor.log 2>&1 &
            ACCOUNT_PID=$!
            PIDS+=($ACCOUNT_PID)
            echo "   ✅ Started in background (PID: $ACCOUNT_PID)"
            echo "   📄 Log: $account_dir/gmail_monitor.log"
            cd "$SCRIPT_DIR"
        else
            echo "   ⚠️  Use --background to run in background mode"
            cd "$SCRIPT_DIR"
        fi
    fi
done

echo ""

if [ "$1" = "--background" ] || [ "$1" = "-bg" ]; then
    echo "✅ All accounts started in background mode"
    echo ""
    echo "📊 Monitoring:"
    echo "   Main Account: tail -f gmail_ai_monitor_main.log"
    echo "   Personal: tail -f account_personal/gmail_monitor.log"
    echo "   All logs: tail -f gmail_ai_monitor_main.log account_*/gmail_monitor.log"
    echo ""
    echo "🛑 To stop all accounts:"
    echo "   ./stop_all_accounts.sh"
    echo ""
    
    # Save PIDs for stopping later
    printf "%s\n" "${PIDS[@]}" > .gmail_monitor_pids
    echo "💾 Process IDs saved to .gmail_monitor_pids"
else
    echo "🚀 To run all accounts in background:"
    echo "   $0 --background"
    echo ""
    echo "📋 Manual start commands:"
    echo "   Main: python gmail_ai_scheduler.py"
    echo "   Personal: cd account_personal && python ../gmail_ai_scheduler.py --config gmail_config.json --credentials credentials.json --token token.json"
fi