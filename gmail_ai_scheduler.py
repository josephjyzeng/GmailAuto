#!/usr/bin/env python3
"""
Gmail AI-Enhanced Scheduler

Intelligent Gmail auto-reply system using Claude API for email analysis 
and response generation, with Gmail API for email processing.
"""

import json
import time
import logging
import schedule
import argparse
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional
from pathlib import Path

from gmail_api_client import GmailAPIClient
from claude_api_client import ClaudeAPIClient
from lark_notifier import LarkNotifier
from lark_app_client import LarkAppClient
from lark_direct_client import LarkDirectClient
from lark_email_client import LarkEmailClient
from draft_notification_logger import DraftNotificationLogger


class GmailAIScheduler:
    """
    AI-enhanced Gmail auto-reply scheduler using Claude API for intelligence
    and Gmail API for email processing.
    """
    
    def __init__(self, config_file: str = "gmail_ai_config.json", 
                 credentials_file: str = "credentials.json", 
                 token_file: str = "token.json",
                 status_interval: int = 30):
        """Initialize the AI-enhanced scheduler."""
        self.config_file = config_file
        self.credentials_file = credentials_file
        self.token_file = token_file
        self.status_interval = status_interval
        self.processed_emails_file = "processed_emails_ai.json"
        self.log_file = "gmail_ai_scheduler.log"
        
        self.setup_logging()
        self.config = self.load_config()
        self.processed_emails = self.load_processed_emails()
        
        # Initialize draft notification logger
        self.draft_logger = DraftNotificationLogger(
            log_file="gmail_draft_notifications.log",
            json_log_file="gmail_draft_notifications.json"
        )
        
        # Initialize Gmail API client with custom files
        try:
            self.gmail_client = GmailAPIClient(
                credentials_file=self.credentials_file,
                token_file=self.token_file
            )
            self.logger.info("Gmail API client initialized successfully")
        except Exception as e:
            self.logger.error(f"Failed to initialize Gmail API client: {e}")
            raise
        
        # Initialize Claude API client
        try:
            claude_api_key = self.config.get('claude_api_key') or None
            self.claude_client = ClaudeAPIClient(api_key=claude_api_key)
            self.ai_enabled = True
            self.logger.info("Claude API client initialized successfully")
        except Exception as e:
            self.logger.warning(f"Claude API not available: {e}")
            self.logger.info("Falling back to template-based responses")
            self.claude_client = None
            self.ai_enabled = False
        
        # Initialize Lark notifier
        try:
            lark_config = self.config.get('lark', {})
            if lark_config.get('enabled', False):
                method = lark_config.get('method', 'webhook')
                
                if method == 'email' and lark_config.get('app_id') and lark_config.get('app_secret') and lark_config.get('user_email'):
                    # Use email-based direct messaging client
                    self.lark_notifier = LarkEmailClient(
                        app_id=lark_config['app_id'],
                        app_secret=lark_config['app_secret'],
                        user_email=lark_config['user_email'],
                        bot_name=lark_config.get('bot_name', 'Gmail Auto-Reply Bot')
                    )
                    self.lark_enabled = True
                    self.logger.info("Lark email direct messaging client initialized successfully")
                    
                elif method == 'oauth_direct' and lark_config.get('app_id') and lark_config.get('app_secret') and lark_config.get('user_open_id'):
                    # Use OAuth direct messaging client
                    self.lark_notifier = LarkDirectClient(
                        app_id=lark_config['app_id'],
                        app_secret=lark_config['app_secret'],
                        user_open_id=lark_config['user_open_id'],
                        bot_name=lark_config.get('bot_name', 'Gmail Auto-Reply Bot')
                    )
                    self.lark_enabled = True
                    self.logger.info("Lark OAuth direct messaging client initialized successfully")
                    
                elif method == 'app' and lark_config.get('app_id') and lark_config.get('app_secret'):
                    # Use app-based client
                    self.lark_notifier = LarkAppClient(
                        app_id=lark_config['app_id'],
                        app_secret=lark_config['app_secret'],
                        bot_name=lark_config.get('bot_name', 'Gmail Auto-Reply Bot')
                    )
                    # Set chat ID if provided
                    if lark_config.get('chat_id'):
                        self.lark_notifier.set_chat_id(lark_config['chat_id'])
                    self.lark_enabled = True
                    self.logger.info("Lark app client initialized successfully")
                    
                elif method == 'webhook' and lark_config.get('webhook_url'):
                    # Use webhook client
                    self.lark_notifier = LarkNotifier(
                        webhook_url=lark_config['webhook_url'],
                        bot_name=lark_config.get('bot_name', 'Gmail Auto-Reply Bot')
                    )
                    self.lark_enabled = True
                    self.logger.info("Lark webhook notifier initialized successfully")
                else:
                    self.lark_notifier = None
                    self.lark_enabled = False
                    self.logger.info("Lark notifications disabled - missing configuration")
            else:
                self.lark_notifier = None
                self.lark_enabled = False
                self.logger.info("Lark notifications disabled")
        except Exception as e:
            self.logger.warning(f"Lark notifier not available: {e}")
            self.lark_notifier = None
            self.lark_enabled = False
        
        self.logger.info("Gmail AI Scheduler initialized")
    
    def setup_logging(self):
        """Setup logging configuration."""
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(levelname)s - %(message)s',
            handlers=[
                logging.FileHandler(self.log_file),
                logging.StreamHandler()
            ]
        )
        self.logger = logging.getLogger(__name__)
    
    def load_config(self) -> Dict[str, Any]:
        """Load configuration from file."""
        config_path = Path(self.config_file)
        
        default_config = {
            "claude_api_key": "",  # Will be loaded from environment or specified here
            "lark": {
                "enabled": False,
                "method": "app",  # "app", "oauth_direct", "email", or "webhook"
                "app_id": "",
                "app_secret": "",
                "chat_id": "",
                "user_open_id": "",
                "user_email": "",
                "webhook_url": "",
                "bot_name": "Gmail Auto-Reply Bot",
                "notify_on_draft": True,
                "notify_on_status": True
            },
            "monitoring": {
                "check_interval_hours": 2,
                "max_emails_per_run": 5,
                "process_unread_only": True,
                "categories": ["primary", "personal"]
            },
            "ai_settings": {
                "enable_ai_analysis": True,
                "enable_ai_responses": True,
                "fallback_to_templates": True,
                "confidence_threshold": 0.7,
                "max_response_length": 500
            },
            "user_preferences": {
                "user_name": "Joseph",
                "user_title": "",
                "tone": "professional",  # professional, friendly, formal
                "response_length": "concise",  # brief, concise, detailed
                "user_context": "I am a business professional who receives various types of business and personal emails. I prefer polite but direct responses."
            },
            "response_templates": {
                "business_solicitation": """Hi {sender_name},

Thank you for reaching out about your services.

I appreciate the offer, but I'm not currently looking for additional services in this area. I have existing arrangements that are working well for my needs.

Best of luck with your business.

Best regards,
{user_name}""",
                "existing_business": """Hi {sender_name},

Thank you for your email.

I'll review the information you've provided and get back to you regarding next steps.

Best regards,
{user_name}""",
                "meeting_request": """Hi {sender_name},

Thank you for your email regarding a meeting.

I'll need to review my schedule and get back to you. Could you please provide more details about the proposed meeting?

Best regards,
{user_name}""",
                "generic": """Hi {sender_name},

Thank you for your email.

I'll review your message and get back to you if needed.

Best regards,
{user_name}"""
            },
            "filters": {
                "skip_domains": ["noreply@", "no-reply@", "donotreply@", "newsletter@", "automated@"],
                "skip_keywords": ["unsubscribe", "automated", "notification"],
                "known_business_domains": ["bmo.com", "td.com", "rbc.com", "scotiabank.com"],
                "min_email_length": 50,
                "skip_if_multiple_recipients": True
            }
        }
        
        if config_path.exists():
            try:
                with open(config_path, 'r') as f:
                    loaded_config = json.load(f)
                    # Merge with defaults
                    for key, value in default_config.items():
                        if key not in loaded_config:
                            loaded_config[key] = value
                        elif isinstance(value, dict):
                            for subkey, subvalue in value.items():
                                if subkey not in loaded_config[key]:
                                    loaded_config[key][subkey] = subvalue
                    return loaded_config
            except Exception as e:
                self.logger.warning(f"Failed to load config: {e}. Using defaults.")
        
        with open(config_path, 'w') as f:
            json.dump(default_config, f, indent=2)
        
        return default_config
    
    def load_processed_emails(self) -> Dict[str, Dict[str, Any]]:
        """Load processed emails tracker."""
        processed_path = Path(self.processed_emails_file)
        
        if processed_path.exists():
            try:
                with open(processed_path, 'r') as f:
                    return json.load(f)
            except:
                pass
        
        return {}
    
    def save_processed_emails(self):
        """Save processed emails tracker."""
        try:
            with open(self.processed_emails_file, 'w') as f:
                json.dump(self.processed_emails, f, indent=2)
        except Exception as e:
            self.logger.error(f"Failed to save processed emails: {e}")
    
    def should_process_email(self, email: Dict[str, Any]) -> bool:
        """Enhanced email filtering with AI considerations."""
        email_id = email.get('id', '')
        sender_email = email.get('from_email', '').lower()
        subject = email.get('subject', '').lower()
        body = email.get('body_plain', '').lower()
        to_header = email.get('to', '').lower()
        
        # Skip if already processed
        if email_id in self.processed_emails:
            self.logger.info(f"Email {email_id} already processed")
            return False
        
        # Skip certain domains
        for skip_domain in self.config["filters"]["skip_domains"]:
            if skip_domain in sender_email:
                self.logger.info(f"Skipping email from {sender_email} (excluded domain)")
                return False
        
        # Skip emails with certain keywords
        content = f"{subject} {body}"
        for skip_keyword in self.config["filters"]["skip_keywords"]:
            if skip_keyword in content:
                self.logger.info(f"Skipping email with keyword: {skip_keyword}")
                return False
        
        # Skip very short emails (likely automated)
        min_length = self.config["filters"]["min_email_length"]
        if len(body.strip()) < min_length:
            self.logger.info(f"Skipping short email from {sender_email} (length: {len(body)})")
            return False
        
        # Skip if multiple recipients (likely mass email)
        if self.config["filters"]["skip_if_multiple_recipients"]:
            if ',' in to_header or ';' in to_header:
                self.logger.info(f"Skipping email with multiple recipients")
                return False
        
        return True
    
    def analyze_email_ai(self, email: Dict[str, Any]) -> Dict[str, Any]:
        """Analyze email using Claude AI."""
        if not self.ai_enabled or not self.claude_client:
            return self.analyze_email_fallback(email)
        
        try:
            user_context = self.config["user_preferences"]["user_context"]
            analysis = self.claude_client.analyze_email(email, user_context)
            
            # Validate analysis
            if analysis.get('confidence', 0) < self.config["ai_settings"]["confidence_threshold"]:
                self.logger.warning(f"Low confidence analysis ({analysis.get('confidence', 0):.2f}), using fallback")
                return self.analyze_email_fallback(email)
            
            return analysis
            
        except Exception as e:
            self.logger.error(f"AI analysis failed: {e}")
            return self.analyze_email_fallback(email)
    
    def analyze_email_fallback(self, email: Dict[str, Any]) -> Dict[str, Any]:
        """Fallback email analysis using keyword matching."""
        body = email.get('body_plain', '').lower()
        subject = email.get('subject', '').lower()
        sender_email = email.get('from_email', '').lower()
        content = f"{body} {subject}"
        
        # Check for known business domains
        known_domains = self.config["filters"]["known_business_domains"]
        for domain in known_domains:
            if domain in sender_email:
                return {
                    'email_type': 'existing_business',
                    'confidence': 0.8,
                    'key_points': ['Known business domain'],
                    'sender_relationship': 'business_contact',
                    'requires_response': True,
                    'urgency': 'medium',
                    'sentiment': 'neutral',
                    'response_strategy': 'professional',
                    'context_notes': f'Known business domain: {domain}'
                }
        
        # Keyword-based classification
        if any(word in content for word in ['service', 'offer', 'marketing', 'sale', 'business opportunity']):
            email_type = 'business_solicitation'
        elif any(word in content for word in ['meeting', 'call', 'schedule', 'appointment', 'zoom', 'teams']):
            email_type = 'meeting_request'
        elif any(word in content for word in ['investment', 'portfolio', 'account', 'proposal', 'review']):
            email_type = 'existing_business'
        else:
            email_type = 'generic'
        
        return {
            'email_type': email_type,
            'confidence': 0.6,
            'key_points': ['Keyword-based analysis'],
            'sender_relationship': 'unknown',
            'requires_response': True,
            'urgency': 'low',
            'sentiment': 'neutral',
            'response_strategy': 'standard',
            'context_notes': 'Fallback analysis used'
        }
    
    def generate_response_ai(self, email: Dict[str, Any], analysis: Dict[str, Any]) -> str:
        """Generate response using Claude AI."""
        if not self.ai_enabled or not self.claude_client:
            return self.generate_response_template(email, analysis)
        
        if not self.config["ai_settings"]["enable_ai_responses"]:
            return self.generate_response_template(email, analysis)
        
        try:
            user_preferences = self.config["user_preferences"]
            response = self.claude_client.generate_response(email, analysis, user_preferences)
            
            # Validate response length
            max_length = self.config["ai_settings"]["max_response_length"]
            if len(response) > max_length:
                self.logger.warning(f"AI response too long ({len(response)} chars), using template")
                return self.generate_response_template(email, analysis)
            
            return response
            
        except Exception as e:
            self.logger.error(f"AI response generation failed: {e}")
            if self.config["ai_settings"]["fallback_to_templates"]:
                return self.generate_response_template(email, analysis)
            else:
                raise
    
    def generate_response_template(self, email: Dict[str, Any], analysis: Dict[str, Any]) -> str:
        """Generate response using templates."""
        sender_name = email.get('from_name', 'there')
        user_name = self.config["user_preferences"]["user_name"]
        email_type = analysis.get('email_type', 'generic')
        
        template = self.config["response_templates"].get(email_type, 
                   self.config["response_templates"]["generic"])
        
        return template.format(sender_name=sender_name, user_name=user_name)
    
    def process_email(self, email: Dict[str, Any]) -> bool:
        """Process a single email with AI enhancement."""
        try:
            email_id = email.get('id', '')
            sender_name = email.get('from_name', '')
            sender_email = email.get('from_email', '')
            
            # Log email processing start
            self.draft_logger.log_email_processing_start(email)
            
            self.logger.info(f"Processing email {email_id} from {sender_name} <{sender_email}>")
            self.logger.info(f"Subject: {email.get('subject', '')}")
            
            # Analyze email with AI
            analysis = self.analyze_email_ai(email)
            email_type = analysis.get('email_type', 'generic')
            confidence = analysis.get('confidence', 0)
            
            # Log AI analysis
            self.draft_logger.log_ai_analysis(email_id, analysis, self.ai_enabled)
            
            self.logger.info(f"AI Analysis: {email_type} (confidence: {confidence:.2f})")
            self.logger.info(f"Key points: {', '.join(analysis.get('key_points', []))}")
            
            # Check if email should be archived
            should_archive = analysis.get('should_archive', False)
            archive_reason = analysis.get('archive_reason', '')
            
            if should_archive:
                self.logger.info(f"AI recommends archiving: {archive_reason}")
                # Archive the email
                if self.gmail_client.archive_and_mark_read(email_id):
                    self.logger.info(f"📁 Archived email {email_id}")
                else:
                    self.logger.error(f"❌ Failed to archive email {email_id}")
                
                # Mark as processed
                self.processed_emails[email_id] = {
                    "processed_at": datetime.now().isoformat(),
                    "email_type": email_type,
                    "sender_name": sender_name,
                    "sender_email": sender_email,
                    "subject": email.get('subject', ''),
                    "thread_id": email.get('thread_id', ''),
                    "analysis": analysis,
                    "response_generated": False,
                    "archived": True,
                    "archive_reason": archive_reason,
                    "reason": f"Archived: {archive_reason}"
                }
                return True
            
            # Check if response is required
            if not analysis.get('requires_response', True):
                self.logger.info("AI determined no response required")
                # Just mark as read
                self.gmail_client.mark_as_read(email_id)
                
                # Mark as processed
                self.processed_emails[email_id] = {
                    "processed_at": datetime.now().isoformat(),
                    "email_type": email_type,
                    "sender_name": sender_name,
                    "sender_email": sender_email,
                    "subject": email.get('subject', ''),
                    "thread_id": email.get('thread_id', ''),
                    "analysis": analysis,
                    "response_generated": False,
                    "archived": False,
                    "reason": "No response required"
                }
                return True
            
            # Generate response with AI
            response_method = 'AI' if self.ai_enabled else 'template'
            self.draft_logger.log_draft_creation_start(email_id, response_method)
            
            response_content = self.generate_response_ai(email, analysis)
            
            self.logger.info(f"Generated {response_method} response")
            
            # Create draft using Gmail API
            draft_id = self.gmail_client.create_draft_reply(
                thread_id=email.get('thread_id', ''),
                reply_content=response_content,
                original_message_id=email_id
            )
            
            if draft_id:
                # Log successful draft creation
                self.draft_logger.log_draft_creation_success(email_id, draft_id, response_content)
                
                # Send Lark notification for draft creation
                if self.lark_enabled and self.config.get('lark', {}).get('notify_on_draft', True):
                    lark_method = self.config.get('lark', {}).get('method', 'webhook')
                    self.draft_logger.log_lark_notification_start(email_id, lark_method)
                    
                    try:
                        notification_data = {
                            "sender": f"{sender_name} <{sender_email}>",
                            "subject": email.get('subject', ''),
                            "email_type": email_type,
                            "confidence": confidence
                        }
                        
                        success = self.lark_notifier.send_draft_notification(email, analysis, response_content)
                        
                        if success:
                            self.draft_logger.log_lark_notification_success(email_id, notification_data)
                            self.logger.info("Lark notification sent for draft creation")
                        else:
                            self.draft_logger.log_lark_notification_failed(email_id, "Send method returned False")
                    except Exception as e:
                        error_msg = str(e)
                        self.draft_logger.log_lark_notification_failed(email_id, error_msg)
                        self.logger.warning(f"Failed to send Lark notification: {e}")
                
                # Mark as processed
                self.processed_emails[email_id] = {
                    "processed_at": datetime.now().isoformat(),
                    "email_type": email_type,
                    "sender_name": sender_name,
                    "sender_email": sender_email,
                    "subject": email.get('subject', ''),
                    "thread_id": email.get('thread_id', ''),
                    "draft_id": draft_id,
                    "analysis": analysis,
                    "response_generated": True,
                    "ai_used": self.ai_enabled,
                    "response_preview": response_content[:100] + "..." if len(response_content) > 100 else response_content,
                    "lark_notified": self.lark_enabled
                }
                
                # Optionally mark as read
                self.gmail_client.mark_as_read(email_id)
                
                self.logger.info(f"✅ Successfully processed email {email_id}")
                return True
            else:
                # Log failed draft creation
                self.draft_logger.log_draft_creation_failed(email_id, "Gmail API returned no draft ID")
                self.logger.error(f"❌ Failed to create draft for email {email_id}")
                return False
                
        except Exception as e:
            error_msg = str(e)
            self.draft_logger.log_error("email_processing", error_msg, email_id)
            self.logger.error(f"Error processing email: {e}")
            return False
    
    def run_email_check(self):
        """Run scheduled email check with AI enhancement."""
        return self.run_email_check_with_results()
    
    def run_email_check_with_results(self):
        """Run scheduled email check with AI enhancement and return detailed results."""
        self.logger.info("=== Starting AI-enhanced email check ===")
        
        result = {
            'success': False,
            'emails_found': 0,
            'emails_processed': 0,
            'emails_skipped': 0,
            'drafts_created': 0,
            'emails_archived': 0,
            'ai_enabled': self.ai_enabled,
            'error': None,
            'details': []
        }
        
        try:
            # Test connections
            if not self.gmail_client.test_connection():
                result['error'] = "Gmail API connection failed"
                self.logger.error("Gmail API connection failed")
                return result
            
            if self.ai_enabled and not self.claude_client.test_connection():
                self.logger.warning("Claude API connection failed, falling back to templates")
                self.ai_enabled = False
            
            # Get recent emails
            hours_back = self.config["monitoring"]["check_interval_hours"] + 1
            categories = self.config["monitoring"]["categories"]
            
            emails = self.gmail_client.get_recent_emails(
                hours_back=hours_back,
                categories=categories
            )
            
            result['emails_found'] = len(emails) if emails else 0
            
            if not emails:
                self.logger.info("No new emails found")
                result['success'] = True
                return result
            
            # Filter emails to process
            emails_to_process = [email for email in emails if self.should_process_email(email)]
            result['emails_skipped'] = len(emails) - len(emails_to_process)
            
            # Mark skipped emails as read so they won't be retrieved again
            skipped_emails = [email for email in emails if not self.should_process_email(email)]
            if skipped_emails:
                self.logger.info(f"Marking {len(skipped_emails)} skipped emails as read")
                for email in skipped_emails:
                    try:
                        email_id = email.get('id', '')
                        if email_id:
                            self.gmail_client.mark_as_read(email_id)
                            self.logger.debug(f"Marked email {email_id} as read (skipped: {email.get('from_email', '')})")
                    except Exception as e:
                        self.logger.warning(f"Failed to mark skipped email {email.get('id', '')} as read: {e}")
            
            # Limit processing
            max_emails = self.config["monitoring"]["max_emails_per_run"]
            if len(emails_to_process) > max_emails:
                emails_to_process = emails_to_process[:max_emails]
                self.logger.info(f"Limited to {max_emails} emails per run")
            
            self.logger.info(f"Processing {len(emails_to_process)} emails with {'AI' if self.ai_enabled else 'templates'}")
            
            # Process emails and track details
            processed_count = 0
            for i, email in enumerate(emails_to_process):
                self.logger.info(f"\n--- Processing email {i + 1}/{len(emails_to_process)} ---")
                
                email_detail = {
                    'from': email.get('from_name', ''),
                    'from_email': email.get('from_email', ''),
                    'subject': email.get('subject', ''),
                    'status': 'failed',
                    'summary': email.get('snippet', '')[:100] + '...' if email.get('snippet', '') else ''
                }
                
                if self.process_email(email):
                    processed_count += 1
                    email_detail['status'] = 'processed'
                    # Check if draft was created by looking at processed emails
                    if email.get('id') in self.processed_emails:
                        proc_data = self.processed_emails[email.get('id')]
                        if proc_data.get('response_generated'):
                            result['drafts_created'] += 1
                            email_detail['action'] = 'draft_created'
                            # Add draft response preview
                            email_detail['response_preview'] = proc_data.get('response_preview', '')
                        elif proc_data.get('archived'):
                            result['emails_archived'] += 1
                            email_detail['action'] = 'archived'
                            email_detail['reason'] = proc_data.get('archive_reason', 'Auto-archived by AI')
                        else:
                            email_detail['action'] = 'marked_read'
                            email_detail['reason'] = proc_data.get('reason', 'No response needed')
                
                result['details'].append(email_detail)
                
                # Rate limiting between emails
                time.sleep(3)
                
            result['emails_processed'] = processed_count
            
            # Save progress
            self.save_processed_emails()
            
            # Send Lark status notification if enabled
            if self.lark_enabled and self.config.get('lark', {}).get('notify_on_status', True) and processed_count > 0:
                try:
                    status_message = f"📊 **Email Processing Complete**\n\nProcessed: {processed_count}/{len(emails_to_process)} emails\nAI Mode: {'✅ Enabled' if self.ai_enabled else '⚠️ Template-only'}"
                    success = self.lark_notifier.send_status_notification(status_message, "success")
                    self.draft_logger.log_lark_status_notification(status_message, "success", success)
                except Exception as e:
                    error_msg = str(e)
                    self.draft_logger.log_lark_status_notification(status_message, "success", False)
                    self.draft_logger.log_error("lark_status_notification", error_msg)
                    self.logger.warning(f"Failed to send Lark status notification: {e}")
            
            self.logger.info(f"=== Email check completed: {processed_count}/{len(emails_to_process)} processed ===")
            
            result['success'] = True
            return result
            
        except Exception as e:
            error_msg = str(e)
            result['error'] = error_msg
            self.draft_logger.log_error("email_check", error_msg)
            self.logger.error(f"Email check failed: {e}")
            
            # Send error notification to Lark if enabled
            if self.lark_enabled:
                try:
                    error_notification = f"Email processing failed: {error_msg}"
                    success = self.lark_notifier.send_status_notification(error_notification, "error")
                    self.draft_logger.log_lark_status_notification(error_notification, "error", success)
                except Exception as lark_error:
                    self.draft_logger.log_error("lark_error_notification", str(lark_error))
            
            return result
    
    def start_monitoring(self):
        """Start the automated monitoring."""
        interval = self.config["monitoring"]["check_interval_hours"]
        
        schedule.every(interval).hours.do(self.run_email_check)
        
        # Daily cleanup at 3 AM
        schedule.every().day.at("03:00").do(self.cleanup_old_entries)
        
        ai_status = "✅ AI-Enhanced" if self.ai_enabled else "⚠️ Template-based"
        lark_status = f"📱 Lark: {'✅ Connected' if self.lark_enabled else '❌ Disabled'}"
        
        self.logger.info(f"🚀 Started monitoring ({ai_status}) - checking every {interval} hours")
        print(f"Gmail AI Scheduler running ({ai_status}) - checking every {interval} hours")
        print(f"Status updates every {self.status_interval} minutes")
        print(f"{lark_status}")
        print("Press Ctrl+C to stop")
        
        # Test Lark connection and send startup notification
        if self.lark_enabled:
            try:
                if self.lark_notifier.test_connection():
                    startup_message = f"🚀 **Gmail Auto-Reply Started**\n\nStatus: {ai_status}\nInterval: Every {interval} hours\nLark Notifications: ✅ Active"
                    self.lark_notifier.send_status_notification(startup_message, "success")
                else:
                    self.logger.warning("Lark connection test failed")
            except Exception as e:
                self.logger.warning(f"Failed to test Lark connection: {e}")
        
        # Show initial status
        self.print_status()
        
        # Initial run
        self.run_email_check()
        
        # Keep running with status updates
        try:
            status_counter = 0
            while True:
                schedule.run_pending()
                time.sleep(60)
                
                # Print status based on configured interval
                status_counter += 1
                if status_counter >= self.status_interval:
                    self.print_status()
                    status_counter = 0
                    
        except KeyboardInterrupt:
            self.logger.info("Monitoring stopped by user")
            print("\nMonitoring stopped")
            # Close draft logger
            self.draft_logger.close()
    
    def print_status(self):
        """Print current status information."""
        try:
            current_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            email = self.gmail_client.get_user_email()
            ai_status = "AI-Enhanced" if self.ai_enabled else "Template-based"
            
            # Get next scheduled check time
            next_jobs = schedule.get_jobs()
            next_check = "Unknown"
            if next_jobs:
                next_run = min(job.next_run for job in next_jobs if job.next_run)
                if next_run:
                    next_check = next_run.strftime("%H:%M:%S")
            
            # Count processed emails today
            today = datetime.now().date()
            today_count = 0
            for data in self.processed_emails.values():
                try:
                    processed_date = datetime.fromisoformat(data["processed_at"]).date()
                    if processed_date == today:
                        today_count += 1
                except:
                    pass
            
            print(f"\n{'='*60}")
            print(f"📧 Gmail AI Auto-Reply Status - {current_time}")
            print(f"{'='*60}")
            print(f"Account: {email}")
            print(f"AI Mode: {ai_status}")
            print(f"Next Check: {next_check}")
            print(f"Emails Processed Today: {today_count}")
            print(f"Total Processed: {len(self.processed_emails)}")
            print(f"{'='*60}\n")
            
        except Exception as e:
            print(f"Status update error: {e}")
    
    def cleanup_old_entries(self):
        """Clean up old processed email entries."""
        cutoff = datetime.now() - timedelta(days=7)
        
        to_remove = []
        for email_id, data in self.processed_emails.items():
            try:
                processed_date = datetime.fromisoformat(data["processed_at"])
                if processed_date < cutoff:
                    to_remove.append(email_id)
            except:
                to_remove.append(email_id)
        
        for email_id in to_remove:
            del self.processed_emails[email_id]
        
        if to_remove:
            self.logger.info(f"Cleaned up {len(to_remove)} old entries")
            self.save_processed_emails()


def main():
    """Main function."""
    parser = argparse.ArgumentParser(description='Gmail AI Auto-Reply Scheduler')
    parser.add_argument('--config', default='gmail_config.json', 
                       help='Configuration file path (default: gmail_config.json)')
    parser.add_argument('--credentials', default='credentials.json',
                       help='Google credentials file path (default: credentials.json)')
    parser.add_argument('--token', default='token.json',
                       help='OAuth token file path (default: token.json)')
    parser.add_argument('--test', action='store_true',
                       help='Run a test email check instead of continuous monitoring')
    parser.add_argument('--status-interval', type=int, default=30,
                       help='Status update interval in minutes (default: 30)')
    
    args = parser.parse_args()
    
    try:
        scheduler = GmailAIScheduler(
            config_file=args.config,
            credentials_file=args.credentials,
            token_file=args.token,
            status_interval=args.status_interval
        )
        
        if args.test:
            print("Running AI-enhanced test email check...")
            scheduler.run_email_check()
        else:
            scheduler.start_monitoring()
            
    except Exception as e:
        print(f"Error starting AI scheduler: {e}")
        print("\nMake sure you have:")
        print("1. Downloaded credentials.json from Google Cloud Console")
        print("2. Installed required packages: pip install -r requirements_ai.txt")
        print("3. Set ANTHROPIC_API_KEY environment variable")
        print("4. Run the initial authentication")


if __name__ == "__main__":
    main()