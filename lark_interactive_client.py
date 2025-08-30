#!/usr/bin/env python3
"""
Lark Interactive Client with Button Support

Sends interactive card messages with clickable buttons to Lark.
"""

import json
import logging
import requests
import time
from typing import Dict, Any, List, Optional
from datetime import datetime, timedelta


class LarkInteractiveClient:
    """Lark client for sending interactive card messages with buttons."""
    
    def __init__(self, app_id: str, app_secret: str, user_open_id: str, 
                 webhook_url: str, bot_name: str = "Gmail Auto-Reply Bot"):
        """Initialize interactive Lark client."""
        self.app_id = app_id
        self.app_secret = app_secret
        self.user_open_id = user_open_id
        self.webhook_url = webhook_url  # ngrok webhook URL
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
    
    def send_interactive_message(self, card_content: Dict[str, Any]) -> bool:
        """Send interactive card message with buttons."""
        token = self.get_access_token()
        if not token:
            return False
        
        try:
            payload = {
                "receive_id": self.user_open_id,
                "msg_type": "interactive",
                "content": json.dumps(card_content)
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
                    self.logger.debug("Interactive message sent successfully")
                    return True
                else:
                    self.logger.error(f"Interactive message failed: {data.get('msg', 'Unknown error')}")
                    return False
            else:
                self.logger.error(f"Interactive message HTTP error: {response.status_code}: {response.text}")
                return False
                
        except Exception as e:
            self.logger.error(f"Failed to send interactive message: {e}")
            return False
    
    def create_draft_notification_card(self, email_data: Dict[str, Any], 
                                     analysis: Dict[str, Any], 
                                     draft_content: str,
                                     processing_logs: List[str] = None) -> Dict[str, Any]:
        """Create interactive card for draft notifications with buttons."""
        
        # Extract information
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
        
        # Truncate draft content
        max_draft_preview = 200
        draft_preview = draft_content[:max_draft_preview]
        if len(draft_content) > max_draft_preview:
            draft_preview += "..."
        
        # Format key points
        key_points_text = ""
        if key_points:
            key_points_text = "\\n".join([f"• {point}" for point in key_points[:3]])
        
        # Format processing logs
        logs_text = ""
        if processing_logs:
            logs_text = "\\n".join([f"→ {log}" for log in processing_logs[-5:]])  # Last 5 logs
        
        # Create interactive card
        card = {
            "config": {
                "wide_screen_mode": True
            },
            "elements": [
                {
                    "tag": "div",
                    "text": {
                        "content": "📧 **Gmail Draft Created - Complete Report**",
                        "tag": "lark_md"
                    }
                },
                {
                    "tag": "hr"
                },
                {
                    "tag": "div",
                    "fields": [
                        {
                            "is_short": True,
                            "text": {
                                "content": f"**From:**\\n{sender_name} <{sender_email}>",
                                "tag": "lark_md"
                            }
                        },
                        {
                            "is_short": True,
                            "text": {
                                "content": f"**Subject:**\\n{subject}",
                                "tag": "lark_md"
                            }
                        },
                        {
                            "is_short": True,
                            "text": {
                                "content": f"**Email Type:**\\n{email_type}",
                                "tag": "lark_md"
                            }
                        },
                        {
                            "is_short": True,
                            "text": {
                                "content": f"**AI Confidence:**\\n{confidence:.1%}",
                                "tag": "lark_md"
                            }
                        }
                    ]
                },
                {
                    "tag": "div",
                    "text": {
                        "content": f"**🎯 Key Points:**\\n{key_points_text if key_points_text else '• No specific key points identified'}",
                        "tag": "lark_md"
                    }
                },
                {
                    "tag": "div",
                    "text": {
                        "content": f"**✍️ Draft Response:**\\n```\\n{draft_preview}\\n```",
                        "tag": "lark_md"
                    }
                },
                {
                    "tag": "div",
                    "text": {
                        "content": f"**📋 Processing Log:**\\n{logs_text if logs_text else '→ No processing logs available'}",
                        "tag": "lark_md"
                    }
                },
                {
                    "tag": "hr"
                },
                {
                    "tag": "div",
                    "text": {
                        "content": f"**⏰ Processed:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
                        "tag": "lark_md"
                    }
                },
                {
                    "tag": "action",
                    "actions": [
                        {
                            "tag": "button",
                            "text": {
                                "content": "🔄 Manual Check",
                                "tag": "plain_text"
                            },
                            "type": "primary",
                            "value": "manual_check"
                        },
                        {
                            "tag": "button", 
                            "text": {
                                "content": "📊 Status",
                                "tag": "plain_text"
                            },
                            "type": "default",
                            "value": "quick_status"
                        },
                        {
                            "tag": "button",
                            "text": {
                                "content": "🧪 Test",
                                "tag": "plain_text"
                            },
                            "type": "default",
                            "value": "test_mode"
                        }
                    ]
                },
                {
                    "tag": "div",
                    "text": {
                        "content": "*🤖 Gmail Auto-Reply AI System with Interactive Buttons*",
                        "tag": "lark_md"
                    }
                }
            ],
            "header": {
                "template": "blue",
                "title": {
                    "content": "📧 Gmail Draft Created",
                    "tag": "plain_text"
                }
            }
        }
        
        return card
    
    def send_draft_notification(self, email_data: Dict[str, Any], 
                              analysis: Dict[str, Any], 
                              draft_content: str,
                              processing_logs: List[str] = None) -> bool:
        """Send interactive draft notification with buttons."""
        try:
            card = self.create_draft_notification_card(email_data, analysis, draft_content, processing_logs)
            return self.send_interactive_message(card)
        except Exception as e:
            self.logger.error(f"Failed to send interactive draft notification: {e}")
            return False
    
    def send_status_notification(self, message: str, message_type: str = "info") -> bool:
        """Send status notification with buttons."""
        try:
            # Color mapping for different message types
            color_map = {
                "info": "blue",
                "warning": "orange",
                "error": "red",
                "success": "green"
            }
            
            emoji_map = {
                "info": "ℹ️",
                "warning": "⚠️", 
                "error": "❌",
                "success": "✅"
            }
            
            color = color_map.get(message_type, "blue")
            emoji = emoji_map.get(message_type, "📝")
            
            card = {
                "config": {
                    "wide_screen_mode": True
                },
                "elements": [
                    {
                        "tag": "div",
                        "text": {
                            "content": f"{emoji} **{self.bot_name}**\\n\\n{message}",
                            "tag": "lark_md"
                        }
                    },
                    {
                        "tag": "hr"
                    },
                    {
                        "tag": "action",
                        "actions": [
                            {
                                "tag": "button",
                                "text": {
                                    "content": "🔄 Check Emails",
                                    "tag": "plain_text"
                                },
                                "type": "primary",
                                "value": "manual_check"
                            },
                            {
                                "tag": "button",
                                "text": {
                                    "content": "📊 Status",
                                    "tag": "plain_text"
                                },
                                "type": "default",
                                "value": "quick_status"
                            }
                        ]
                    }
                ],
                "header": {
                    "template": color,
                    "title": {
                        "content": f"{emoji} {self.bot_name}",
                        "tag": "plain_text"
                    }
                }
            }
            
            return self.send_interactive_message(card)
            
        except Exception as e:
            self.logger.error(f"Status notification error: {e}")
            return False
    
    def test_connection(self) -> bool:
        """Test the interactive client connection."""
        try:
            test_message = f"🔧 **Connection Test**\\n\\nInteractive buttons are working!\\n\\nTime: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
            
            result = self.send_status_notification(test_message, "success")
            if result:
                self.logger.info("Interactive button test successful")
            else:
                self.logger.error("Interactive button test failed")
                
            return result
        except Exception as e:
            self.logger.error(f"Connection test failed: {e}")
            return False