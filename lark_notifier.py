#!/usr/bin/env python3
"""
Lark Notification Service

Sends notifications to Lark (Feishu) when Gmail drafts are created.
"""

import json
import logging
import requests
from typing import Dict, Any, Optional
from datetime import datetime


class LarkNotifier:
    """
    Service for sending notifications to Lark via webhooks.
    """
    
    def __init__(self, webhook_url: str, bot_name: str = "Gmail Auto-Reply Bot"):
        """Initialize the Lark notifier."""
        self.webhook_url = webhook_url
        self.bot_name = bot_name
        self.logger = logging.getLogger(__name__)
        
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
            
            # Create notification message
            message = self._create_draft_message(
                sender_name, sender_email, subject, 
                email_type, confidence, draft_content
            )
            
            # Send to Lark
            return self._send_message(message)
            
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
            
            payload = {
                "msg_type": "text",
                "content": {
                    "text": formatted_message
                }
            }
            
            return self._send_message(payload)
            
        except Exception as e:
            self.logger.error(f"Failed to send status notification: {e}")
            return False
    
    def _create_draft_message(self, sender_name: str, sender_email: str, 
                            subject: str, email_type: str, 
                            confidence: float, draft_content: str) -> Dict[str, Any]:
        """Create a rich message for draft notifications."""
        
        # Truncate draft content if too long
        max_draft_preview = 200
        draft_preview = draft_content[:max_draft_preview]
        if len(draft_content) > max_draft_preview:
            draft_preview += "..."
        
        # Create rich text message
        message_text = f"""📧 **New Gmail Draft Created**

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

        return {
            "msg_type": "text",
            "content": {
                "text": message_text
            }
        }
    
    def _send_message(self, payload: Dict[str, Any]) -> bool:
        """Send message to Lark webhook."""
        try:
            response = requests.post(
                self.webhook_url,
                json=payload,
                headers={'Content-Type': 'application/json'},
                timeout=10
            )
            
            if response.status_code == 200:
                self.logger.debug("Lark notification sent successfully")
                return True
            else:
                self.logger.error(f"Lark webhook returned {response.status_code}: {response.text}")
                return False
                
        except requests.exceptions.RequestException as e:
            self.logger.error(f"Failed to send Lark webhook: {e}")
            return False
    
    def test_connection(self) -> bool:
        """Test the Lark webhook connection."""
        test_message = {
            "msg_type": "text",
            "content": {
                "text": f"🔧 **Connection Test**\n\n{self.bot_name} is now connected!\n\nTime: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
            }
        }
        
        result = self._send_message(test_message)
        if result:
            self.logger.info("Lark webhook connection test successful")
        else:
            self.logger.error("Lark webhook connection test failed")
            
        return result