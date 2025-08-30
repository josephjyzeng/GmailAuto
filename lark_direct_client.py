#!/usr/bin/env python3
"""
Lark Direct Messaging Client

Enhanced client that supports direct messaging to users using their open_id
obtained through OAuth authorization - just like professional Lark bots.
"""

import json
import logging
import requests
import time
from typing import Dict, Any, List, Optional
from datetime import datetime, timedelta


class LarkDirectClient:
    """
    Client for sending direct messages to users using OAuth-obtained open_id.
    This is how professional Lark bots work.
    """
    
    def __init__(self, app_id: str, app_secret: str, user_open_id: str, bot_name: str = "Gmail Auto-Reply Bot"):
        """Initialize the direct messaging client."""
        self.app_id = app_id
        self.app_secret = app_secret
        self.user_open_id = user_open_id
        self.bot_name = bot_name
        self.logger = logging.getLogger(__name__)
        
        # API endpoints (Lark, not Feishu)
        self.auth_url = "https://open.larksuite.com/open-apis/auth/v3/tenant_access_token/internal"
        self.message_url = "https://open.larksuite.com/open-apis/im/v1/messages"
        
        # Token management
        self.access_token = None
        self.token_expires = None
        
    def get_access_token(self) -> Optional[str]:
        """Get or refresh the tenant access token."""
        # Check if current token is still valid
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
                    # Token expires in ~2 hours, refresh 10 minutes early
                    self.token_expires = datetime.now() + timedelta(seconds=data.get('expire', 7200) - 600)
                    self.logger.debug("Tenant access token refreshed successfully")
                    return self.access_token
                else:
                    self.logger.error(f"Token request failed: {data.get('msg', 'Unknown error')}")
                    return None
            else:
                self.logger.error(f"Token request HTTP error: {response.status_code}")
                return None
                
        except Exception as e:
            self.logger.error(f"Failed to get access token: {e}")
            return None
    
    def send_direct_message(self, content: str, msg_type: str = "text") -> bool:
        """
        Send a direct message to the authorized user.
        
        Args:
            content: Message content
            msg_type: Message type (text, rich_text, etc.)
            
        Returns:
            bool: True if message sent successfully
        """
        token = self.get_access_token()
        if not token:
            self.logger.error("Failed to get access token")
            return False
        
        try:
            # Prepare message payload for direct messaging
            if msg_type == "text":
                message_content = {"text": content}
            else:
                message_content = content
            
            payload = {
                "receive_id": self.user_open_id,
                "msg_type": msg_type,
                "content": json.dumps(message_content)
            }
            
            headers = {
                'Authorization': f'Bearer {token}',
                'Content-Type': 'application/json'
            }
            
            # Use open_id as the receive_id_type for direct messaging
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
                    self.logger.debug("Direct message sent successfully")
                    return True
                else:
                    self.logger.error(f"Message send failed: {data.get('msg', 'Unknown error')}")
                    return False
            else:
                self.logger.error(f"Message send HTTP error: {response.status_code}: {response.text}")
                return False
                
        except Exception as e:
            self.logger.error(f"Failed to send direct message: {e}")
            return False
    
    def send_draft_notification(self, email_data: Dict[str, Any], 
                              analysis: Dict[str, Any], 
                              draft_content: str,
                              processing_logs: List[str] = None) -> bool:
        """
        Send comprehensive draft creation notification directly to user.
        
        Args:
            email_data: Original email information
            analysis: AI analysis of the email
            draft_content: Generated draft response content
            processing_logs: List of processing step logs
            
        Returns:
            bool: True if notification sent successfully
        """
        try:
            # Extract relevant information
            sender_name = email_data.get('from_name', 'Unknown')
            sender_email = email_data.get('from_email', 'Unknown')
            subject = email_data.get('subject', 'No Subject')
            email_id = email_data.get('id', 'Unknown')
            received_time = email_data.get('received_time', 'Unknown')
            
            # Analysis details
            email_type = analysis.get('email_type', 'generic')
            confidence = analysis.get('confidence', 0)
            urgency = analysis.get('urgency', 'unknown')
            sentiment = analysis.get('sentiment', 'neutral')
            key_points = analysis.get('key_points', [])
            sender_relationship = analysis.get('sender_relationship', 'unknown')
            requires_response = analysis.get('requires_response', True)
            
            # Truncate draft content if too long
            max_draft_preview = 300
            draft_preview = draft_content[:max_draft_preview]
            if len(draft_content) > max_draft_preview:
                draft_preview += "..."
            
            # Format key points
            key_points_text = ""
            if key_points:
                key_points_text = "\n".join([f"• {point}" for point in key_points[:5]])
            
            # Format processing logs
            logs_text = ""
            if processing_logs:
                logs_text = "\n".join([f"→ {log}" for log in processing_logs[-10:]])  # Last 10 logs
            
            # Create comprehensive direct message content
            message = f"""📧 **Gmail Draft Created - Complete Report**

**📨 EMAIL DETAILS**
**From:** {sender_name} <{sender_email}>
**Subject:** {subject}
**Email ID:** {email_id}
**Received:** {received_time}

**🤖 AI ANALYSIS**
**Email Type:** {email_type}
**Confidence:** {confidence:.1%}
**Urgency:** {urgency}
**Sentiment:** {sentiment}
**Sender Relationship:** {sender_relationship}
**Requires Response:** {"Yes" if requires_response else "No"}

**🎯 KEY POINTS**
{key_points_text if key_points_text else "• No specific key points identified"}

**✍️ DRAFT RESPONSE**
```
{draft_preview}
```

**📋 PROCESSING LOG**
{logs_text if logs_text else "→ No processing logs available"}

**⏰ TIMESTAMP**
**Processed:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

**🔄 MANUAL TRIGGER COMMANDS**
**Run Email Check:** `python3 manual_trigger.py`
**Quick Status:** `python3 manual_trigger.py --status`
**Test Mode:** `python3 gmail_ai_scheduler.py --test`

---
*🤖 Gmail Auto-Reply AI System*"""
            
            return self.send_direct_message(message)
            
        except Exception as e:
            self.logger.error(f"Failed to send draft notification: {e}")
            return False
    
    def send_status_notification(self, message: str, message_type: str = "info") -> bool:
        """
        Send a status notification directly to user.
        
        Args:
            message: The status message to send
            message_type: Type of message (info, warning, error, success)
            
        Returns:
            bool: True if notification sent successfully
        """
        try:
            # Create status message with emoji
            emoji_map = {
                "info": "ℹ️",
                "warning": "⚠️", 
                "error": "❌",
                "success": "✅"
            }
            
            emoji = emoji_map.get(message_type, "📝")
            formatted_message = f"{emoji} **{self.bot_name}**\n\n{message}"
            
            return self.send_direct_message(formatted_message)
            
        except Exception as e:
            self.logger.error(f"Failed to send status notification: {e}")
            return False
    
    def test_connection(self) -> bool:
        """Test the direct messaging connection."""
        try:
            test_message = f"🔧 **Connection Test**\n\n{self.bot_name} is now connected for direct messaging!\n\nTime: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
            
            result = self.send_direct_message(test_message)
            if result:
                self.logger.info("Direct messaging connection test successful")
            else:
                self.logger.error("Direct messaging connection test failed")
                
            return result
        except Exception as e:
            self.logger.error(f"Connection test failed: {e}")
            return False
    
    def get_user_info(self) -> Dict[str, Any]:
        """Get information about the authorized user."""
        return {
            "user_open_id": self.user_open_id,
            "bot_name": self.bot_name,
            "app_id": self.app_id,
            "messaging_type": "direct_open_id"
        }