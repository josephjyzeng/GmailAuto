#!/usr/bin/env python3
"""
Lark Email-Based Direct Messaging Client

Sends notifications directly to user's email address.
Works without groups or OAuth complexity.
"""

import json
import logging
import requests
from typing import Dict, Any
from datetime import datetime, timedelta


class LarkEmailClient:
    """Send direct messages to user's email address in Lark."""
    
    def __init__(self, app_id: str, app_secret: str, user_email: str, bot_name: str = "Gmail Auto-Reply Bot"):
        """Initialize email-based client."""
        self.app_id = app_id
        self.app_secret = app_secret
        self.user_email = user_email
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
    
    def send_direct_message(self, content: str) -> bool:
        """Send direct message to user's email."""
        token = self.get_access_token()
        if not token:
            return False
        
        try:
            payload = {
                "receive_id": self.user_email,
                "msg_type": "text",
                "content": json.dumps({"text": content})
            }
            
            headers = {
                'Authorization': f'Bearer {token}',
                'Content-Type': 'application/json'
            }
            
            response = requests.post(
                self.message_url,
                json=payload,
                headers=headers,
                params={'receive_id_type': 'email'},
                timeout=10
            )
            
            if response.status_code == 200:
                data = response.json()
                if data.get('code') == 0:
                    return True
                else:
                    self.logger.error(f"Message failed: {data.get('msg')}")
                    return False
            else:
                self.logger.error(f"HTTP error: {response.status_code}")
                return False
                
        except Exception as e:
            self.logger.error(f"Send error: {e}")
            return False
    
    def send_draft_notification(self, email_data: Dict[str, Any], analysis: Dict[str, Any], draft_content: str) -> bool:
        """Send draft creation notification."""
        try:
            sender_name = email_data.get('from_name', 'Unknown')
            sender_email = email_data.get('from_email', 'Unknown')
            subject = email_data.get('subject', 'No Subject')
            email_type = analysis.get('email_type', 'generic')
            confidence = analysis.get('confidence', 0)
            
            # Truncate draft
            draft_preview = draft_content[:200] + "..." if len(draft_content) > 200 else draft_content
            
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
*Gmail Auto-Reply AI*"""
            
            return self.send_direct_message(message)
            
        except Exception as e:
            self.logger.error(f"Draft notification error: {e}")
            return False
    
    def send_status_notification(self, message: str, message_type: str = "info") -> bool:
        """Send status notification."""
        try:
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
            self.logger.error(f"Status notification error: {e}")
            return False
    
    def test_connection(self) -> bool:
        """Test the email-based connection."""
        try:
            test_message = f"🔧 **Connection Test**\n\n{self.bot_name} email notifications are working!\n\nTime: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
            
            result = self.send_direct_message(test_message)
            if result:
                self.logger.info("Email notification test successful")
            else:
                self.logger.error("Email notification test failed")
                
            return result
        except Exception as e:
            self.logger.error(f"Connection test failed: {e}")
            return False