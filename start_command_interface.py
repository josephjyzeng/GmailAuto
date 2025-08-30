#!/usr/bin/env python3
"""
Start Gmail Command Interface

Alternative to interactive buttons that avoids error 200340.
Uses simple text commands instead of interactive cards.
"""

import argparse
import json
import logging
import time
from datetime import datetime
from lark_command_processor import LarkCommandServer
from lark_command_client import LarkCommandClient


def load_config():
    """Load configuration file."""
    try:
        with open('/Users/josephz/Documents/GmailAuto/gmail_ai_config.json', 'r') as f:
            return json.load(f)
    except Exception as e:
        print(f"❌ Failed to load config: {e}")
        return None


def test_command_interface():
    """Test the command interface connection."""
    print("🧪 Testing command interface...")
    
    config = load_config()
    if not config:
        return False
    
    lark_config = config.get('lark', {})
    
    # Initialize command client
    client = LarkCommandClient(
        app_id=lark_config.get('app_id'),
        app_secret=lark_config.get('app_secret'),
        user_open_id=lark_config.get('user_open_id'),
        bot_name=lark_config.get('bot_name', 'Gmail Auto-Reply Bot')
    )
    
    # Test connection
    return client.test_connection()


def show_status():
    """Show current system status."""
    print(f"""📊 **Gmail Command Interface Status**

⏰ Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

🎮 **Command Interface Features:**
✅ Text commands (no buttons needed)
✅ Avoids interactive card errors
✅ Simple and reliable
✅ Works with existing Gmail automation

🎯 **Available Commands:**
• /check - Manual email processing
• /status - System status
• /test - Run diagnostics  
• /help - Command help

📝 **How to Use:**
1. Start: python3 start_command_interface.py
2. Type commands in your Lark chat
3. Bot responds to your commands

🔧 **Alternative to Interactive Buttons**
This command interface replaces the problematic interactive card buttons
with reliable text commands that work consistently.""")


def main():
    """Main function."""
    parser = argparse.ArgumentParser(description='Gmail Command Interface')
    parser.add_argument('--test', action='store_true', help='Test command interface')
    parser.add_argument('--status', action='store_true', help='Show status')
    parser.add_argument('--port', type=int, default=8081, help='Server port (default: 8081)')
    
    args = parser.parse_args()
    
    if args.status:
        show_status()
        return
    
    if args.test:
        if test_command_interface():
            print("✅ Command interface test successful!")
            return
        else:
            print("❌ Command interface test failed!")
            return
    
    # Start command server
    print("🚀 **Starting Gmail Command Interface**")
    print("=" * 50)
    print()
    print("📝 **Alternative to Interactive Buttons**")
    print("This uses simple text commands instead of buttons")
    print("to avoid the error 200340 issue with interactive cards.")
    print()
    print("🎮 **Commands you can use:**")
    print("• /check - Manual email processing")
    print("• /status - System status")
    print("• /test - Run diagnostics")
    print("• /help - Show help")
    print()
    print(f"🌐 Starting server on port {args.port}...")
    print("⏳ Setting up ngrok tunnel...")
    print()
    print("📱 **After startup, you can:**")
    print("1. Go to your Lark chat")
    print("2. Type commands like: /check")
    print("3. Get instant responses!")
    print()
    print("🛑 **To stop:** Press Ctrl+C")
    print()
    
    # Initialize and start server
    server = LarkCommandServer(port=args.port)
    server.run()


if __name__ == "__main__":
    main()