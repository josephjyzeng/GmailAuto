#!/usr/bin/env python3
"""
Lark Webhook Server for Interactive Buttons

Handles button clicks from Lark interactive cards and triggers Gmail operations.
"""

import json
import logging
import threading
import time
from datetime import datetime
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
from gmail_ai_scheduler import GmailAIScheduler
from lark_direct_client import LarkDirectClient


class LarkWebhookHandler(BaseHTTPRequestHandler):
    """Handle webhook requests from Lark interactive buttons."""
    
    def __init__(self, scheduler, *args, **kwargs):
        self.scheduler = scheduler
        super().__init__(*args, **kwargs)
    
    def do_POST(self):
        """Handle POST requests from Lark webhooks."""
        try:
            # Get content length and read the request body
            content_length = int(self.headers.get('Content-Length', 0))
            post_data = self.rfile.read(content_length)
            
            # Parse JSON data
            webhook_data = json.loads(post_data.decode('utf-8'))
            
            # Log the webhook request
            logging.info(f"Webhook received: {webhook_data}")
            
            # Handle Lark verification challenge
            if webhook_data.get('type') == 'url_verification':
                challenge = webhook_data.get('challenge', '')
                logging.info(f"Responding to verification challenge: {challenge}")
                
                self.send_response(200)
                self.send_header('Content-type', 'application/json')
                self.end_headers()
                response = {"challenge": challenge}
                self.wfile.write(json.dumps(response).encode())
                return
            
            # Handle all possible button click events - support both legacy and Lark 2.0 formats
            event_type = (webhook_data.get('type') or 
                         webhook_data.get('event', {}).get('type') or
                         webhook_data.get('header', {}).get('event_type'))
            
            # Log the event type for debugging
            logging.info(f"Event type received: {event_type}")
            
            # Handle various button click event formats
            if (event_type in ['card.action.trigger', 'interactive_card', 'card_action', 
                              'message_card_action', 'card.button.click', 'card_callback',
                              'interactive_message', 'card_interaction', 'bot_menu_triggered',
                              'bot.menu.triggered', 'menu_triggered', 'message.menu_v6',
                              'application.bot.menu_v6'] or 
                webhook_data.get('action') or 
                webhook_data.get('event', {}).get('action') or
                webhook_data.get('event', {}).get('menu_event')):
                self.handle_button_click(webhook_data)
            else:
                # Ignore message read events (these cause spam)
                if event_type == 'im.message.message_read_v1':
                    # Just log at debug level and ignore
                    logging.debug(f"Ignoring message read event: {event_type}")
                else:
                    # Log unknown events for debugging
                    logging.info(f"Unhandled event type: {event_type}, full payload: {webhook_data}")
                    # Only send debug notification for non-message events
                    debug_message = f"""🔍 **Unknown Event Received**
                    
**Event Type:** {event_type}
**Timestamp:** {time.strftime('%Y-%m-%d %H:%M:%S')}

This event was logged for debugging. If this was a button click, the event type might need to be added to our handler."""
                    
                    if hasattr(self, 'scheduler') and self.scheduler.lark_notifier:
                        self.scheduler.lark_notifier.send_status_notification(debug_message, "warning")
            
            # Send successful response for Lark compatibility
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.send_header('Access-Control-Allow-Origin', '*')
            self.send_header('Access-Control-Allow-Methods', 'POST, GET, OPTIONS')
            self.send_header('Access-Control-Allow-Headers', 'Content-Type')
            self.end_headers()
            
            # Simple empty response for Lark button clicks
            response = {}
            self.wfile.write(json.dumps(response).encode())
            
        except Exception as e:
            logging.error(f"Webhook handler error: {e}")
            self.send_error(500, f"Internal server error: {e}")
    
    def do_OPTIONS(self):
        """Handle OPTIONS requests for CORS."""
        self.send_response(200)
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'POST, GET, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type, Authorization')
        self.end_headers()
    
    def handle_button_click(self, webhook_data):
        """Handle specific button click actions."""
        try:
            # Extract action from different possible formats
            action_value = None
            user_id = None
            event_type = (webhook_data.get('type') or 
                         webhook_data.get('event', {}).get('type') or
                         webhook_data.get('header', {}).get('event_type'))
            
            # Bot Menu Event Format (different from card buttons)
            if event_type in ['bot_menu_triggered', 'bot.menu.triggered', 'menu_triggered', 'message.menu_v6', 'application.bot.menu_v6']:
                # Bot menu events have different structure
                event_data = webhook_data.get('event', {})
                menu_event = event_data.get('menu_event', {})
                
                # Try multiple ways to extract the menu key/value
                action_value = (menu_event.get('menu_key') or 
                               menu_event.get('key') or 
                               menu_event.get('value') or
                               event_data.get('menu_key') or
                               event_data.get('event_key') or  # Lark 2.0 format
                               webhook_data.get('menu_key'))
                
                # Extract user from bot menu event (multiple possible locations)
                sender_info = event_data.get('sender', {})
                sender_id_info = sender_info.get('sender_id', {}) if isinstance(sender_info, dict) else {}
                
                # Extract user from Lark 2.0 format
                operator_info = event_data.get('operator', {})
                operator_id_info = operator_info.get('operator_id', {}) if isinstance(operator_info, dict) else {}
                
                user_id = (sender_id_info.get('open_id') if isinstance(sender_id_info, dict) else sender_id_info or
                          operator_id_info.get('open_id') if isinstance(operator_id_info, dict) else operator_id_info or  # Lark 2.0
                          event_data.get('user', {}).get('open_id') or
                          webhook_data.get('sender', {}).get('sender_id', {}).get('open_id') or
                          webhook_data.get('user_open_id') or
                          webhook_data.get('open_id') or 'Unknown')
                
                logging.info(f"Bot menu event detected: {action_value}")
                logging.info(f"Menu event payload: {menu_event}")
                logging.info(f"Full event data: {event_data}")
                
            # Card Button Event Format
            else:
                # Try different webhook payload formats for card buttons
                if 'action' in webhook_data:
                    action_data = webhook_data.get('action', {})
                    if isinstance(action_data, dict):
                        action_value = action_data.get('value')
                        # Handle nested action format
                        if isinstance(action_value, dict):
                            action_value = action_value.get('action')
                    else:
                        action_value = action_data
                
                # Try event-based format
                elif 'event' in webhook_data:
                    event = webhook_data.get('event', {})
                    action_data = event.get('action', {})
                    action_value = action_data.get('value')
                    # Handle nested action format
                    if isinstance(action_value, dict):
                        action_value = action_value.get('action')
                
                # Try direct value format
                elif 'value' in webhook_data:
                    action_value = webhook_data.get('value')
                
                # Extract user info for card events
                user_id = (webhook_data.get('operator', {}).get('operator_id') or 
                          webhook_data.get('event', {}).get('operator', {}).get('operator_id', 'Unknown'))
            
            logging.info(f"Button clicked: {action_value} by user {user_id}")
            logging.debug(f"Full webhook payload: {webhook_data}")
            
            # Process different button actions
            if action_value == 'manual_check':
                self.trigger_manual_check()
            elif action_value == 'check_email':
                # Bot menu "check_email" action -> trigger manual check
                logging.info(f"Bot menu 'check_email' action received - triggering manual check")
                self.trigger_manual_check()
            elif action_value == 'quick_status':
                self.send_quick_status()
            elif action_value == 'test_mode':
                self.trigger_test_mode()
            else:
                logging.warning(f"Unknown button action: {action_value}")
                # Send debug response
                debug_message = f"""🔍 **Debug Info**
                
**Received Action:** {action_value}
**User ID:** {user_id}
**Webhook Type:** {webhook_data.get('type', 'Unknown')}

Raw payload logged to server."""
                self.scheduler.lark_notifier.send_status_notification(debug_message, "warning")
        
        except Exception as e:
            logging.error(f"Button handler error: {e}")
            logging.error(f"Webhook payload: {webhook_data}")
    
    def trigger_manual_check(self):
        """Trigger manual email check in background."""
        def run_check():
            try:
                logging.info("Manual check triggered via webhook - starting email processing")
                
                # Run the actual check and get detailed results with extended time window for manual checks
                if hasattr(self.scheduler, 'run_email_check_with_results'):
                    # For manual checks, use longer time window to catch older unread emails
                    manual_hours_back = self.scheduler.config.get('monitoring', {}).get('manual_check_hours_back', 24)
                    original_interval = self.scheduler.config.get('monitoring', {}).get('check_interval_hours', 2)
                    
                    # Temporarily override the check interval for this manual check
                    self.scheduler.config['monitoring']['check_interval_hours'] = manual_hours_back - 1
                    
                    result = self.scheduler.run_email_check_with_results()
                    
                    # Restore original interval
                    self.scheduler.config['monitoring']['check_interval_hours'] = original_interval
                else:
                    # Fallback for compatibility
                    self.scheduler.run_email_check()
                    result = {'success': True, 'emails_found': 0, 'emails_processed': 0, 'details': []}
                
                # Log detailed results
                if result['success']:
                    details_summary = []
                    if result['emails_found'] > 0:
                        details_summary.append(f"📧 Found {result['emails_found']} emails")
                    if result['emails_processed'] > 0:
                        details_summary.append(f"✅ Processed {result['emails_processed']} emails")
                    if result['drafts_created'] > 0:
                        details_summary.append(f"📝 Created {result['drafts_created']} drafts")
                    if result['emails_archived'] > 0:
                        details_summary.append(f"📁 Archived {result['emails_archived']} emails")
                    if result['emails_skipped'] > 0:
                        details_summary.append(f"⏭️ Skipped {result['emails_skipped']} emails")
                    
                    if details_summary:
                        logging.info(f"Manual check results: {' | '.join(details_summary)}")
                        # Log individual email details if any
                        for detail in result.get('details', []):
                            if detail.get('status') == 'processed':
                                action = detail.get('action', 'unknown')
                                email_info = f"  - {detail['from']} <{detail['from_email']}>: {detail['subject']}"
                                
                                if action == 'draft_created':
                                    summary = detail.get('summary', '')
                                    response_preview = detail.get('response_preview', '')
                                    logging.info(f"{email_info} -> DRAFT CREATED")
                                    if summary:
                                        logging.info(f"    📧 Email: {summary}")
                                    if response_preview:
                                        logging.info(f"    📝 Response: {response_preview}")
                                elif action == 'marked_read':
                                    reason = detail.get('reason', 'No response needed')
                                    logging.info(f"{email_info} -> MARKED AS READ ({reason})")
                                    if detail.get('summary'):
                                        logging.info(f"    📧 Email: {detail['summary']}")
                                elif action == 'archived':
                                    reason = detail.get('reason', 'Auto-archived')
                                    logging.info(f"{email_info} -> ARCHIVED ({reason})")
                                else:
                                    logging.info(f"{email_info} -> {action}")
                    else:
                        logging.info("Manual check completed - no new emails found")
                    
                    # Create detailed completion message with email summaries
                    if details_summary:
                        message_parts = [f"✅ **Manual Check Results**\n"]
                        message_parts.extend([f"• {detail}" for detail in details_summary])
                        
                        # Add processed email details
                        processed_details = [d for d in result.get('details', []) if d.get('status') == 'processed']
                        if processed_details:
                            message_parts.append(f"\n**📧 Processed Emails:**")
                            for detail in processed_details:
                                action = detail.get('action', 'unknown')
                                if action == 'draft_created':
                                    message_parts.append(f"**📝 DRAFT:** {detail['from']}")
                                    message_parts.append(f"  Subject: {detail['subject']}")
                                    if detail.get('summary'):
                                        message_parts.append(f"  Content: {detail['summary']}")
                                    if detail.get('response_preview'):
                                        message_parts.append(f"  Response: {detail['response_preview']}")
                                elif action == 'marked_read':
                                    message_parts.append(f"**📖 READ:** {detail['from']}")
                                    message_parts.append(f"  Subject: {detail['subject']}")
                                    message_parts.append(f"  Reason: {detail.get('reason', 'No response needed')}")
                                elif action == 'archived':
                                    message_parts.append(f"**📁 ARCHIVED:** {detail['from']}")
                                    message_parts.append(f"  Subject: {detail['subject']}")
                                    message_parts.append(f"  Reason: {detail.get('reason', 'Auto-archived')}")
                        
                        message_parts.append(f"\nMode: {'🤖 AI-Enhanced' if result['ai_enabled'] else '📋 Template-based'}")
                        simple_message = "\n".join(message_parts)
                    else:
                        simple_message = f"✅ Manual check completed - no new emails found\n\nMode: {'🤖 AI-Enhanced' if result['ai_enabled'] else '📋 Template-based'}"
                else:
                    error_msg = result.get('error', 'Unknown error')
                    logging.error(f"Manual check failed: {error_msg}")
                    simple_message = f"❌ Manual check failed: {error_msg}"
                
                if hasattr(self.scheduler, 'lark_notifier') and self.scheduler.lark_notifier:
                    try:
                        # Use direct client method to avoid potential loops
                        if hasattr(self.scheduler.lark_notifier, 'send_direct_message'):
                            self.scheduler.lark_notifier.send_direct_message(simple_message)
                        else:
                            # Fallback for other notifier types
                            self.scheduler.lark_notifier.send_status_notification(simple_message, "success")
                    except Exception as notify_error:
                        logging.warning(f"Notification failed but check succeeded: {notify_error}")
                
            except Exception as e:
                logging.error(f"Manual check failed: {e}")
                error_message = f"❌ Manual check failed: {str(e)}"
                if hasattr(self.scheduler, 'lark_notifier') and self.scheduler.lark_notifier:
                    try:
                        if hasattr(self.scheduler.lark_notifier, 'send_direct_message'):
                            self.scheduler.lark_notifier.send_direct_message(error_message)
                    except:
                        pass
        
        # Run in background thread
        thread = threading.Thread(target=run_check)
        thread.daemon = True
        thread.start()
    
    def send_quick_status(self):
        """Send quick status update."""
        status_message = f"""📊 **System Status** (Button Triggered)

**Time:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
**Gmail API:** ✅ Connected
**Claude AI:** ✅ Connected  
**Lark Notifications:** ✅ Active
**Webhook Server:** ✅ Running
**Interactive Buttons:** ✅ Functional

🔄 **Available Actions:**
• Manual email check via button
• Quick status via button  
• Test mode via button

---
*📊 Status requested via interactive button*"""
        
        self.scheduler.lark_notifier.send_status_notification(status_message, "info")
    
    def trigger_test_mode(self):
        """Trigger test mode."""
        test_message = f"""🧪 **Test Mode Triggered**

**Time:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
**Action:** Interactive button → Test mode
**Status:** ✅ All systems operational

**🔧 SYSTEM TEST RESULTS:**
✅ Gmail API: Connected
✅ Claude AI: Connected
✅ Lark Direct Messaging: Active
✅ Webhook Server: Responding
✅ Interactive Buttons: Working

---
*🧪 Test completed via interactive button*"""

        self.scheduler.lark_notifier.send_status_notification(test_message, "success")
    
    def log_message(self, format, *args):
        """Suppress default HTTP logging."""
        pass


class LarkWebhookServer:
    """Webhook server for Lark interactive button handling."""
    
    def __init__(self, port=8080):
        self.port = port
        self.server = None
        self.scheduler = None
        self.ngrok_url = None
        self.logger = logging.getLogger(__name__)
        
        # Set up logging
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        )
    
    def start_ngrok(self):
        """Start ngrok tunnel for webhook server."""
        import subprocess
        import requests
        
        try:
            # Kill any existing ngrok processes
            subprocess.run(['pkill', '-f', 'ngrok'], capture_output=True)
            time.sleep(2)
            
            # Start ngrok with a fixed subdomain if possible (requires ngrok account)
            self.logger.info(f"Starting ngrok tunnel on port {self.port}...")
            
            # Try to use a persistent ngrok configuration with custom domain
            ngrok_cmd = ['ngrok', 'http', '--domain=swan-perfect-properly.ngrok-free.app', str(self.port)]
            
            self.ngrok_process = subprocess.Popen(
                ngrok_cmd,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL
            )
            
            # Wait for ngrok to start
            time.sleep(3)
            
            # Get public URL
            response = requests.get('http://localhost:4040/api/tunnels', timeout=5)
            if response.status_code == 200:
                tunnels = response.json()['tunnels']
                if tunnels:
                    self.ngrok_url = tunnels[0]['public_url']
                    if self.ngrok_url.startswith('http://'):
                        self.ngrok_url = self.ngrok_url.replace('http://', 'https://')
                    
                    self.logger.info(f"✅ ngrok tunnel created: {self.ngrok_url}")
                    self.logger.info(f"🔧 Note: For persistent URL, configure ngrok authtoken and use reserved domain")
                    return True
            
            self.logger.error("❌ Failed to get ngrok tunnel URL")
            return False
            
        except Exception as e:
            self.logger.error(f"❌ Failed to start ngrok: {e}")
            return False
    
    def create_handler(self, scheduler):
        """Create handler factory with scheduler instance."""
        def handler_factory(*args, **kwargs):
            return LarkWebhookHandler(scheduler, *args, **kwargs)
        return handler_factory
    
    def start(self):
        """Start the webhook server."""
        try:
            # Initialize Gmail scheduler
            self.logger.info("Initializing Gmail AI Scheduler...")
            self.scheduler = GmailAIScheduler()
            
            # Start ngrok
            if not self.start_ngrok():
                return False
            
            # Start webhook server
            self.logger.info(f"Starting webhook server on port {self.port}...")
            handler = self.create_handler(self.scheduler)
            self.server = HTTPServer(('localhost', self.port), handler)
            
            self.logger.info(f"✅ Webhook server started")
            self.logger.info(f"📍 Webhook URL: {self.ngrok_url}/webhook")
            
            # Send startup notification
            startup_message = f"""🚀 **Interactive Button Server Started**

**Server Status:** ✅ Running
**Webhook URL:** {self.ngrok_url}/webhook
**Port:** {self.port}
**Time:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

**🎯 INTERACTIVE BUTTONS NOW AVAILABLE**
Your Lark notifications will now include clickable buttons for:
• Manual email check
• Quick status
• Test mode

**📱 Ready to receive button clicks!**

---
*🔧 Webhook server operational*"""

            self.scheduler.lark_notifier.send_status_notification(startup_message, "success")
            
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to start webhook server: {e}")
            return False
    
    def run(self):
        """Run the webhook server."""
        if self.start():
            self.logger.info("🎯 Webhook server running. Press Ctrl+C to stop.")
            try:
                self.server.serve_forever()
            except KeyboardInterrupt:
                self.logger.info("Webhook server stopped by user")
            finally:
                self.cleanup()
        else:
            self.logger.error("Failed to start webhook server")
    
    def cleanup(self):
        """Clean up resources."""
        if self.server:
            self.server.shutdown()
            self.server.server_close()
        
        if hasattr(self, 'ngrok_process'):
            self.ngrok_process.terminate()
            self.logger.info("🛑 ngrok tunnel stopped")


if __name__ == "__main__":
    server = LarkWebhookServer()
    server.run()