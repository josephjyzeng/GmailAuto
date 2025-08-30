#!/usr/bin/env python3
"""
Lark Command Client - Alternative to Interactive Buttons

Simple text command system that avoids the error 200340 issue.
Users can send commands to trigger Gmail operations.
"""

import json
import logging
import requests
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional


class LarkCommandClient:
    """Simplified Lark client that handles text commands instead of interactive buttons."""
    
    def __init__(self, app_id: str, app_secret: str, user_open_id: str, bot_name: str = "Gmail Auto-Reply Bot"):
        """Initialize command-based Lark client."""
        self.app_id = app_id
        self.app_secret = app_secret
        self.user_open_id = user_open_id
        self.bot_name = bot_name
        self.logger = logging.getLogger(__name__)
        
        # API endpoints
        self.auth_url = "https://open.larksuite.com/open-apis/auth/v3/tenant_access_token/internal"
        self.message_url = "https://open.larksuite.com/open-apis/im/v1/messages"
        
        # Token management
        self.access_token = None
        self.token_expires = None
    
    def get_access_token(self) -> str:
        """Get tenant access token."""
        if self.access_token and self.token_expires and datetime.now() < self.token_expires:
            return self.access_token
        
        try:
            payload = {
                "app_id": self.app_id,
                "app_secret": self.app_secret
            }
            
            response = requests.post(
                self.auth_url,
                json=payload,
                headers={'Content-Type': 'application/json'},
                timeout=10
            )
            
            if response.status_code == 200:
                data = response.json()
                if data.get('code') == 0:
                    self.access_token = data['tenant_access_token']
                    self.token_expires = datetime.now() + timedelta(seconds=data.get('expire', 7200) - 600)
                    return self.access_token
        except Exception as e:
            self.logger.error(f"Token error: {e}")
        
        return None
    
    def send_text_message(self, message: str) -> bool:
        """Send simple text message."""
        token = self.get_access_token()
        if not token:
            return False
        
        try:
            payload = {
                "receive_id": self.user_open_id,
                "msg_type": "text",
                "content": json.dumps({"text": message})
            }
            
            headers = {
                'Authorization': f'Bearer {token}',
                'Content-Type': 'application/json'
            }
            
            response = requests.post(
                self.message_url,
                json=payload,
                headers=headers,
                params={'receive_id_type': 'open_id'},
                timeout=10
            )
            
            if response.status_code == 200:
                data = response.json()
                if data.get('code') == 0:
                    self.logger.debug("Message sent successfully")
                    return True
                else:
                    self.logger.error(f"Message failed: {data.get('msg', 'Unknown error')}")
                    return False
            else:
                self.logger.error(f"HTTP error: {response.status_code}: {response.text}")
                return False
                
        except Exception as e:
            self.logger.error(f"Failed to send message: {e}")
            return False
    
    def send_draft_notification(self, email_data: Dict[str, Any], 
                              analysis: Dict[str, Any], 
                              draft_content: str,
                              processing_logs: List[str] = None) -> bool:
        """Send draft notification with command instructions."""
        try:
            # Extract information
            sender_name = email_data.get('from_name', 'Unknown')
            sender_email = email_data.get('from_email', 'Unknown')
            subject = email_data.get('subject', 'No Subject')
            received_time = email_data.get('received_time', 'Unknown')
            
            # Analysis details
            email_type = analysis.get('email_type', 'generic')
            confidence = analysis.get('confidence', 0)
            key_points = analysis.get('key_points', [])
            
            # Truncate draft content
            max_draft_preview = 300
            draft_preview = draft_content[:max_draft_preview]
            if len(draft_content) > max_draft_preview:
                draft_preview += "..."
            
            # Format key points
            key_points_text = ""
            if key_points:
                key_points_text = "\n".join([f"  • {point}" for point in key_points[:3]])
            
            # Create comprehensive notification message
            message = f"""📧 **Gmail Draft Created**

📨 **Email Details:**
  From: {sender_name} <{sender_email}>
  Subject: {subject}
  Type: {email_type}
  AI Confidence: {confidence:.1%}
  Received: {received_time}

🎯 **Key Points:**
{key_points_text if key_points_text else '  • No specific key points identified'}

✍️ **Draft Response Preview:**
{draft_preview}

⏰ **Processed:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

🎮 **QUICK COMMANDS - Reply with:**
  /check - Manual email check
  /status - System status
  /test - Run diagnostics

🤖 {self.bot_name} - Command Interface Active"""
            
            return self.send_text_message(message)
            
        except Exception as e:
            self.logger.error(f"Failed to send draft notification: {e}")
            return False
    
    def send_status_notification(self, message: str, message_type: str = "info") -> bool:
        """Send status notification with command instructions."""
        try:
            # Emoji mapping for different message types
            emoji_map = {
                "info": "ℹ️",
                "warning": "⚠️", 
                "error": "❌",
                "success": "✅"
            }
            
            emoji = emoji_map.get(message_type, "📝")
            
            formatted_message = f"""{emoji} **{self.bot_name}**

{message}

🎮 **QUICK COMMANDS - Reply with:**
  /check - Check for new emails
  /status - Get system status
  /test - Run system test

📝 Command interface ready"""
            
            return self.send_text_message(formatted_message)
            
        except Exception as e:
            self.logger.error(f"Status notification error: {e}")
            return False
    
    def send_command_help(self) -> bool:
        """Send help message explaining available commands."""
        help_message = f"""🎮 **{self.bot_name} - Command Interface**

**Available Commands:**
  /check - Trigger manual email check and processing
  /status - Get current system status and diagnostics  
  /test - Run comprehensive system test
  /help - Show this help message

**How to Use:**
Simply reply to this conversation with any of the commands above.

**Examples:**
• Type: /check
• Type: /status
• Type: /test

✅ **No buttons needed - just text commands!**
This avoids the interactive card errors and works reliably.

🤖 {self.bot_name} Command Interface Ready"""
        
        return self.send_text_message(help_message)
    
    def test_connection(self) -> bool:
        """Test the command client connection."""
        try:
            test_message = f"""🔧 **Connection Test - Command Interface**

✅ Text messaging is working!
⏰ Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

🎮 **Test Commands:**
  /check - Manual email processing
  /status - System status  
  /test - Full diagnostics

Ready to receive your commands!"""
            
            result = self.send_text_message(test_message)
            if result:
                self.logger.info("Command interface test successful")
            else:
                self.logger.error("Command interface test failed")
                
            return result
        except Exception as e:
            self.logger.error(f"Connection test failed: {e}")
            return False