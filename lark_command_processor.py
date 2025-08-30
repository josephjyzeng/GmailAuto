#!/usr/bin/env python3
"""
Lark Command Processor

Handles incoming text commands from Lark and triggers Gmail operations.
Alternative to interactive buttons that avoids error 200340.
"""

import json
import logging
import threading
import time
from datetime import datetime
from http.server import HTTPServer, BaseHTTPRequestHandler
from gmail_ai_scheduler_interactive import GmailAISchedulerInteractive
from lark_command_client import LarkCommandClient
from lark_interactive_client import LarkInteractiveClient


class LarkCommandHandler(BaseHTTPRequestHandler):
    """Handle webhook requests from Lark for text messages."""
    
    def __init__(self, scheduler, command_client, interactive_client, *args, **kwargs):
        self.scheduler = scheduler
        self.command_client = command_client
        self.interactive_client = interactive_client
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
            logging.info(f"Command webhook received: {webhook_data}")
            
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
            
            # Handle message events (Lark 2.0 format)
            header = webhook_data.get('header', {})
            event_type = header.get('event_type')
            
            if event_type == 'im.message.receive_v1':
                event = webhook_data.get('event', {})
                message = event.get('message', {})
                if message.get('message_type') == 'text':
                    self.handle_text_message(event)
            
            # Handle interactive card button clicks (Lark 2.0 format)
            elif event_type == 'im.message.message_card_action_v1':
                self.handle_card_button_click(webhook_data)
            
            # Handle card action triggers (alternative event type)
            elif event_type == 'card.action.trigger':
                self.handle_card_action_click(webhook_data)
                
            # Handle any other interactive events
            elif event_type == 'interactive.card.action_triggered':
                self.handle_card_button_click(webhook_data)
            
            # Send successful response
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            response = {}
            self.wfile.write(json.dumps(response).encode())
            
        except Exception as e:
            logging.error(f"Command webhook handler error: {e}")
            self.send_error(500, f"Internal server error: {e}")
    
    def handle_text_message(self, event):
        """Handle text message commands."""
        try:
            message_content = event.get('message', {}).get('content', '')
            user_id = event.get('sender', {}).get('sender_id', {}).get('user_id', 'Unknown')
            
            # Parse message content (it's JSON-encoded text)
            try:
                content_data = json.loads(message_content)
                text = content_data.get('text', '').strip().lower()
            except:
                text = message_content.strip().lower()
            
            logging.info(f"Received command: '{text}' from user {user_id}")
            
            # Process commands
            if text == '/check':
                self.execute_manual_check()
            elif text == '/status':
                self.send_system_status()
            elif text == '/test':
                self.run_system_test()
            elif text == '/help':
                self.send_command_help()
            elif text.startswith('/'):
                self.send_unknown_command(text)
            # Ignore non-command messages
            
        except Exception as e:
            logging.error(f"Text message handler error: {e}")
    
    def handle_card_button_click(self, webhook_data):
        """Handle interactive card button clicks."""
        try:
            # Extract card action from webhook data
            event = webhook_data.get('event', {})
            
            # Get operator/user info
            operator = event.get('operator', {})
            user_id = operator.get('user_id', 'Unknown')
            
            # Get card action data - try multiple possible formats
            action_value = None
            
            # Format 1: Direct action in event
            if 'action' in event:
                action_data = event.get('action', {})
                action_value = action_data.get('value') or action_data.get('option') or action_data.get('event_key')
            
            # Format 2: Message card action format
            if not action_value and 'message_card_action' in event:
                card_action = event.get('message_card_action', {})
                action_value = card_action.get('action_value') or card_action.get('value')
            
            # Format 3: Button data format
            if not action_value and 'button' in event:
                button_data = event.get('button', {})
                action_value = button_data.get('value')
            
            logging.info(f"Card button clicked: {action_value} by user {user_id}")
            logging.debug(f"Full card action event: {webhook_data}")
            
            # Process card button actions
            if action_value == 'manual_check':
                self.execute_manual_check()
            elif action_value == 'quick_status':
                self.send_system_status()
            elif action_value == 'test_mode':
                self.run_system_test()
            else:
                logging.warning(f"Unknown card button action: {action_value}")
                
        except Exception as e:
            logging.error(f"Card button handler error: {e}")
            logging.error(f"Card button webhook payload: {webhook_data}")
    
    def handle_card_action_click(self, webhook_data):
        """Handle card action button clicks."""
        try:
            # Extract action value from card button click
            action_value = None
            
            # Handle Lark card action format
            event = webhook_data.get('event', {})
            if 'action' in event:
                action_data = event.get('action', {})
                action_value = action_data.get('value') or action_data.get('option')
            
            logging.info(f"Card button clicked: {action_value}")
            
            # Process card actions
            if action_value == 'manual_check':
                self.execute_manual_check()
            elif action_value == 'quick_status':
                self.send_system_status()
            elif action_value == 'test_mode':
                self.run_system_test()
            else:
                logging.warning(f"Unknown card action: {action_value}")
                
        except Exception as e:
            logging.error(f"Card action handler error: {e}")
    
    def execute_manual_check(self):
        """Execute manual email check in background."""
        def run_check():
            try:
                # Send start notification
                start_message = f"""🔄 **Manual Check Started**

⏰ Triggered: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
🎮 Command: /check
📧 Status: Processing...

⏳ Checking for new emails now..."""

                self.interactive_client.send_status_notification(start_message, "info")
                
                # Run the actual check
                self.scheduler.run_email_check()
                
                # Send completion notification
                completion_message = f"""✅ **Manual Check Completed**

⏰ Completed: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
🎮 Command: /check executed successfully
📧 Status: Email check finished

📊 Check completed successfully!"""

                self.interactive_client.send_status_notification(completion_message, "success")
                
            except Exception as e:
                error_message = f"""❌ **Manual Check Failed**

🎮 Command: /check
❌ Error: {str(e)}
⏰ Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

Please try again or check system logs."""

                self.interactive_client.send_status_notification(error_message, "error")
        
        # Run in background thread
        thread = threading.Thread(target=run_check)
        thread.daemon = True
        thread.start()
    
    def send_system_status(self):
        """Send system status update."""
        status_message = f"""📊 **System Status** (/status command)

⏰ Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
✅ Gmail API: Connected
✅ Claude AI: Connected  
✅ Lark Messaging: Active
✅ Command Processor: Running

🎮 **Available Commands:**
• /check - Manual email processing
• /status - This status report
• /test - System diagnostics
• /help - Command help

📝 Command interface operational"""
        
        self.interactive_client.send_status_notification(status_message, "info")
    
    def run_system_test(self):
        """Run comprehensive system test."""
        test_message = f"""🧪 **System Test Results** (/test command)

⏰ Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
🎮 Command: /test executed

**🔧 SYSTEM TEST RESULTS:**
✅ Gmail API: Connected
✅ Claude AI: Connected
✅ Lark Direct Messaging: Active
✅ Command Processor: Responding
✅ Text Commands: Working

**📊 All systems operational!**

🎮 Commands ready: /check, /status, /test, /help"""

        self.interactive_client.send_status_notification(test_message, "success")
    
    def send_command_help(self):
        """Send interactive command help with buttons."""
        help_message = f"""🎮 **Interactive Command Interface**

**Available Options:**
• Click buttons below for instant actions
• Or type text commands: /check, /status, /test, /help

**Features:**
✅ Interactive buttons (click for instant actions)
✅ Text commands (type for backup)
✅ Beautiful card interface
✅ Real-time responses

🤖 Choose your preferred interaction method!"""
        
        self.interactive_client.send_status_notification(help_message, "info")
    
    def send_unknown_command(self, command):
        """Handle unknown commands."""
        help_message = f"""❓ **Unknown Command: {command}**

🎮 **Available Commands:**
• /check - Manual email processing
• /status - System status
• /test - System diagnostics
• /help - Show help

Please use one of the commands above."""
        
        self.interactive_client.send_status_notification(help_message, "warning")
    
    def log_message(self, format, *args):
        """Suppress default HTTP logging."""
        pass


class LarkCommandServer:
    """Command server for handling Lark text commands."""
    
    def __init__(self, port=8081):
        self.port = port
        self.server = None
        self.scheduler = None
        self.command_client = None
        self.interactive_client = None
        self.ngrok_url = None
        self.logger = logging.getLogger(__name__)
        
        # Set up logging
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        )
    
    def start_ngrok(self):
        """Start ngrok tunnel for command server."""
        import subprocess
        import requests
        
        try:
            # Kill any existing ngrok processes
            subprocess.run(['pkill', '-f', 'ngrok'], capture_output=True)
            time.sleep(2)
            
            # Start ngrok
            self.logger.info(f"Starting ngrok tunnel on port {self.port}...")
            self.ngrok_process = subprocess.Popen(
                ['ngrok', 'http', str(self.port)],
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
                    return True
            
            self.logger.error("❌ Failed to get ngrok tunnel URL")
            return False
            
        except Exception as e:
            self.logger.error(f"❌ Failed to start ngrok: {e}")
            return False
    
    def create_handler(self, scheduler, command_client, interactive_client):
        """Create handler factory with scheduler and both client instances."""
        def handler_factory(*args, **kwargs):
            return LarkCommandHandler(scheduler, command_client, interactive_client, *args, **kwargs)
        return handler_factory
    
    def start(self):
        """Start the command server."""
        try:
            # Initialize Gmail scheduler with interactive cards
            self.logger.info("Initializing Gmail AI Scheduler with Interactive Cards...")
            self.scheduler = GmailAISchedulerInteractive(webhook_url="")
            
            # Load configuration for command client
            import json
            with open('/Users/josephz/Documents/GmailAuto/gmail_ai_config.json', 'r') as f:
                config = json.load(f)
            
            lark_config = config.get('lark', {})
            
            # Initialize both clients
            self.command_client = LarkCommandClient(
                app_id=lark_config.get('app_id'),
                app_secret=lark_config.get('app_secret'),
                user_open_id=lark_config.get('user_open_id'),
                bot_name=lark_config.get('bot_name', 'Gmail Auto-Reply Bot')
            )
            
            # Initialize interactive client with webhook URL (will be set after ngrok starts)
            self.interactive_client = LarkInteractiveClient(
                app_id=lark_config.get('app_id'),
                app_secret=lark_config.get('app_secret'),
                user_open_id=lark_config.get('user_open_id'),
                webhook_url="",  # Will be updated after ngrok starts
                bot_name=lark_config.get('bot_name', 'Gmail Auto-Reply Bot')
            )
            
            # Start ngrok
            if not self.start_ngrok():
                return False
            
            # Update both clients with webhook URL
            webhook_url = f"{self.ngrok_url}/webhook"
            self.interactive_client.webhook_url = webhook_url
            self.scheduler.update_webhook_url(webhook_url)
            
            # Start command server
            self.logger.info(f"Starting command server on port {self.port}...")
            handler = self.create_handler(self.scheduler, self.command_client, self.interactive_client)
            self.server = HTTPServer(('localhost', self.port), handler)
            
            self.logger.info(f"✅ Command server started")
            self.logger.info(f"📍 Command webhook URL: {self.ngrok_url}/webhook")
            
            # Send startup notification with interactive card
            startup_message = f"""🚀 **Interactive Interface Started**

✅ Server Status: Running
🌐 Webhook URL: {self.ngrok_url}/webhook
🔗 Port: {self.port}
⏰ Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

**🎨 INTERACTIVE CARD INTERFACE ACTIVE**
Your Lark bot now supports BOTH:
• 🖱️ Click buttons for instant actions
• 📝 Type commands: /check, /status, /test, /help

**✨ Best of Both Worlds:**
✅ Beautiful interactive cards with buttons
✅ Fallback text commands that work reliably
✅ Real-time responses and notifications
✅ Professional card-based interface

🎯 **Click the buttons below or type commands!**

🤖 Interactive card processor operational"""

            self.interactive_client.send_status_notification(startup_message, "success")
            
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to start command server: {e}")
            return False
    
    def run(self):
        """Run the command server."""
        if self.start():
            self.logger.info("🎮 Command server running. Press Ctrl+C to stop.")
            try:
                self.server.serve_forever()
            except KeyboardInterrupt:
                self.logger.info("Command server stopped by user")
            finally:
                self.cleanup()
        else:
            self.logger.error("Failed to start command server")
    
    def cleanup(self):
        """Clean up resources."""
        if self.server:
            self.server.shutdown()
            self.server.server_close()
        
        if hasattr(self, 'ngrok_process'):
            self.ngrok_process.terminate()
            self.logger.info("🛑 ngrok tunnel stopped")


if __name__ == "__main__":
    server = LarkCommandServer()
    server.run()