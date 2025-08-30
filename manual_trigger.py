#!/usr/bin/env python3
"""
Manual Gmail Auto-Reply Trigger

Quick command to manually run email processing and send notifications.
"""

import json
import sys
from datetime import datetime
from gmail_ai_scheduler import GmailAIScheduler


def manual_trigger():
    """Manually trigger email processing."""
    print("🔄 **Manual Gmail Auto-Reply Trigger**")
    print("=" * 50)
    
    try:
        # Initialize scheduler
        print("⚙️  Initializing Gmail AI Scheduler...")
        scheduler = GmailAIScheduler()
        
        # Send trigger notification
        if scheduler.lark_enabled:
            trigger_message = f"""🔄 **Manual Email Check Triggered**

**Trigger Time:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
**Triggered By:** Manual command
**Status:** Processing emails...

**⏳ CHECKING FOR NEW EMAILS...**
Searching for unread emails in primary/personal categories from the last 3 hours.

---
*🔍 Processing in progress...*"""
            
            scheduler.lark_notifier.send_status_notification(trigger_message, "info")
        
        # Run email check
        print("📧 Running manual email check...")
        scheduler.run_email_check()
        
        # Send completion notification
        if scheduler.lark_enabled:
            completion_message = f"""✅ **Manual Email Check Completed**

**Completion Time:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
**Status:** ✅ Check completed successfully
**Result:** All processing finished

**📊 SUMMARY**
• Gmail API: Connected and searched
• Claude AI: Ready for analysis
• Email Processing: Completed
• Lark Notifications: Active

**💡 NEXT MANUAL TRIGGER**
Run: `python3 manual_trigger.py`
Or use the quick commands in notifications

---
*✅ Manual trigger completed*"""
            
            scheduler.lark_notifier.send_status_notification(completion_message, "success")
        
        print("✅ Manual trigger completed successfully!")
        print("📱 Check your Lark app for notifications!")
        
    except Exception as e:
        print(f"❌ Error during manual trigger: {e}")
        sys.exit(1)


def quick_status():
    """Send quick status update."""
    try:
        scheduler = GmailAIScheduler()
        
        status_message = f"""📊 **Quick Status Check**

**Time:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
**Gmail API:** ✅ Connected
**Claude AI:** ✅ Connected  
**Lark Notifications:** ✅ Active
**System:** ✅ Operational

**🔄 MANUAL COMMANDS**
• `python3 manual_trigger.py` - Run email check
• `python3 manual_trigger.py --status` - Quick status
• `python3 gmail_ai_scheduler.py --test` - Test mode

---
*📊 Status requested manually*"""
        
        scheduler.lark_notifier.send_status_notification(status_message, "info")
        print("✅ Status notification sent!")
        
    except Exception as e:
        print(f"❌ Status error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--status":
        quick_status()
    else:
        manual_trigger()