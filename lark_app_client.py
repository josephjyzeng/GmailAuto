#!/usr/bin/env python3
"""
Lark App API Client

Handles communication with Lark using App ID and App Secret for official API access.
"""

import json
import logging
import requests
import time
from typing import Dict, Any, Optional, List
from datetime import datetime, timedelta


class LarkAppClient:
    """
    Client for sending messages to Lark using App ID and App Secret.
    """
    
    def __init__(self, app_id: str, app_secret: str, bot_name: str = "Gmail Auto-Reply Bot"):
        """Initialize the Lark app client."""
        self.app_id = app_id
        self.app_secret = app_secret
        self.bot_name = bot_name
        self.logger = logging.getLogger(__name__)
        
        # API endpoints (Lark, not Feishu)
        self.auth_url = "https://open.larksuite.com/open-apis/auth/v3/tenant_access_token/internal"
        self.message_url = "https://open.larksuite.com/open-apis/im/v1/messages"
        
        # Token management
        self.access_token = None
        self.token_expires = None
        self.chat_id = None  # Will be set later
        
    def get_access_token(self) -> Optional[str]:
        """Get or refresh the access token."""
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
                    self.logger.debug("Access token refreshed successfully")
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
    
    def set_chat_id(self, chat_id: str):
        """Set the chat ID where messages should be sent."""
        self.chat_id = chat_id
        self.logger.info(f"Chat ID set to: {chat_id}")
    
    def send_message(self, content: str, msg_type: str = "text") -> bool:
        """
        Send a message to the configured chat.
        
        Args:
            content: Message content
            msg_type: Message type (text, rich_text, etc.)
            
        Returns:
            bool: True if message sent successfully
        """
        if not self.chat_id:
            self.logger.error("Chat ID not set. Use set_chat_id() first.")
            return False
        
        token = self.get_access_token()
        if not token:
            self.logger.error("Failed to get access token")
            return False
        
        try:
            # Prepare message payload
            if msg_type == "text":
                message_content = {"text": content}
            else:
                message_content = content
            
            payload = {
                "receive_id": self.chat_id,
                "msg_type": msg_type,
                "content": json.dumps(message_content)
            }
            
            headers = {
                'Authorization': f'Bearer {token}',
                'Content-Type': 'application/json'
            }
            
            response = requests.post(
                self.message_url,
                json=payload,
                headers=headers,
                params={'receive_id_type': 'chat_id'},
                timeout=10
            )
            
            if response.status_code == 200:
                data = response.json()
                if data.get('code') == 0:
                    self.logger.debug("Message sent successfully")
                    return True
                else:
                    self.logger.error(f"Message send failed: {data.get('msg', 'Unknown error')}")
                    return False
            else:
                self.logger.error(f"Message send HTTP error: {response.status_code}: {response.text}")
                return False
                
        except Exception as e:
            self.logger.error(f"Failed to send message: {e}")
            return False
    
    def send_draft_notification(self, email_data: Dict[str, Any], 
                              analysis: Dict[str, Any], 
                              draft_content: str) -> bool:
        """
        Send notification when a draft is created.
        
        Args:
            email_data: Original email information
            analysis: AI analysis of the email
            draft_content: Generated draft response content
            
        Returns:
            bool: True if notification sent successfully
        """
        try:
            # Extract relevant information
            sender_name = email_data.get('from_name', 'Unknown')
            sender_email = email_data.get('from_email', 'Unknown')
            subject = email_data.get('subject', 'No Subject')
            email_type = analysis.get('email_type', 'generic')
            confidence = analysis.get('confidence', 0)
            
            # Truncate draft content if too long
            max_draft_preview = 200
            draft_preview = draft_content[:max_draft_preview]
            if len(draft_content) > max_draft_preview:
                draft_preview += "..."
            
            # Create message content
            message = f"""📧 **New Gmail Draft Created**

**From:** {sender_name} <{sender_email}>
**Subject:** {subject}
**Email Type:** {email_type}
**AI Confidence:** {confidence:.1%}

**Draft Response:**
```
{draft_preview}
```

**Time:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

---
*Powered by Gmail Auto-Reply AI*"""
            
            return self.send_message(message)
            
        except Exception as e:
            self.logger.error(f"Failed to send draft notification: {e}")
            return False
    
    def send_status_notification(self, message: str, message_type: str = "info") -> bool:
        """
        Send a status notification to Lark.
        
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
            
            return self.send_message(formatted_message)
            
        except Exception as e:
            self.logger.error(f"Failed to send status notification: {e}")
            return False
    
    def test_connection(self) -> bool:
        """Test the Lark app connection."""
        if not self.chat_id:
            self.logger.error("Cannot test connection: Chat ID not set")
            return False
        
        try:
            test_message = f"🔧 **Connection Test**\n\n{self.bot_name} is now connected!\n\nTime: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
            
            result = self.send_message(test_message)
            if result:
                self.logger.info("Lark app connection test successful")
            else:
                self.logger.error("Lark app connection test failed")
                
            return result
        except Exception as e:
            self.logger.error(f"Connection test failed: {e}")
            return False
    
    def get_chat_list(self) -> Optional[List[Dict[str, Any]]]:
        """Get list of chats the bot has access to (for finding chat IDs)."""
        token = self.get_access_token()
        if not token:
            return None
        
        try:
            headers = {
                'Authorization': f'Bearer {token}',
                'Content-Type': 'application/json'
            }
            
            response = requests.get(
                "https://open.larksuite.com/open-apis/im/v1/chats",
                headers=headers,
                timeout=10
            )
            
            if response.status_code == 200:
                data = response.json()
                if data.get('code') == 0:
                    return data.get('data', {}).get('items', [])
            
            return None
            
        except Exception as e:
            self.logger.error(f"Failed to get chat list: {e}")
            return None