#!/usr/bin/env python3
"""
Lark OAuth Authorization Handler

Implements OAuth 2.0 flow to get user authorization and open_id
for direct messaging like professional Lark bots.
"""

import json
import requests
import urllib.parse
import webbrowser
import secrets
import time
from datetime import datetime, timedelta
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
import threading


class LarkOAuthHandler:
    """Handle Lark OAuth 2.0 authorization flow."""
    
    def __init__(self, app_id: str, app_secret: str, redirect_port: int = 8080):
        """Initialize OAuth handler."""
        self.app_id = app_id
        self.app_secret = app_secret
        self.redirect_port = redirect_port
        self.redirect_uri = f"http://localhost:{redirect_port}/oauth/callback"
        self.state = secrets.token_urlsafe(32)
        
        # OAuth endpoints (Lark, not Feishu)
        self.auth_url = "https://open.larksuite.com/open-apis/authen/v1/authorize"
        self.token_url = "https://open.larksuite.com/open-apis/authen/v1/oidc/access_token"
        self.user_info_url = "https://open.larksuite.com/open-apis/authen/v1/user_info"
        
        # Storage for received data
        self.auth_code = None
        self.access_token = None
        self.user_info = None
        self.server = None
        
    def get_authorization_url(self) -> str:
        """Generate OAuth authorization URL."""
        params = {
            'app_id': self.app_id,
            'redirect_uri': self.redirect_uri,
            'response_type': 'code',
            'scope': 'im:message',  # Permission to send messages
            'state': self.state
        }
        
        url = f"{self.auth_url}?" + urllib.parse.urlencode(params)
        return url
    
    def start_callback_server(self):
        """Start local server to handle OAuth callback."""
        
        class CallbackHandler(BaseHTTPRequestHandler):
            def __init__(self, oauth_handler, *args, **kwargs):
                self.oauth_handler = oauth_handler
                super().__init__(*args, **kwargs)
            
            def do_GET(self):
                """Handle OAuth callback."""
                parsed_url = urlparse(self.path)
                query_params = parse_qs(parsed_url.query)
                
                if parsed_url.path == '/oauth/callback':
                    # Check for authorization code
                    if 'code' in query_params and 'state' in query_params:
                        received_state = query_params['state'][0]
                        
                        if received_state == self.oauth_handler.state:
                            self.oauth_handler.auth_code = query_params['code'][0]
                            
                            # Send success response
                            self.send_response(200)
                            self.send_header('Content-type', 'text/html')
                            self.end_headers()
                            
                            success_html = """
                            <html>
                            <head><title>Gmail Auto-Reply Bot - Authorization Success</title></head>
                            <body style="font-family: Arial, sans-serif; text-align: center; padding: 50px;">
                                <h1 style="color: green;">✅ Authorization Successful!</h1>
                                <p>Your Gmail Auto-Reply Bot has been authorized.</p>
                                <p>You can now close this window and return to the terminal.</p>
                                <p style="margin-top: 30px; color: #666;">
                                    The bot will now be able to send direct notifications to your Lark account.
                                </p>
                            </body>
                            </html>
                            """
                            self.wfile.write(success_html.encode())
                        else:
                            # Invalid state
                            self.send_error(400, "Invalid state parameter")
                    else:
                        # Authorization denied or error
                        error = query_params.get('error', ['Unknown error'])[0]
                        self.send_error(400, f"Authorization failed: {error}")
                else:
                    self.send_error(404, "Not found")
            
            def log_message(self, format, *args):
                # Suppress server logs
                pass
        
        # Create handler with oauth_handler reference
        def handler_factory(oauth_handler):
            def create_handler(*args, **kwargs):
                return CallbackHandler(oauth_handler, *args, **kwargs)
            return create_handler
        
        try:
            self.server = HTTPServer(('localhost', self.redirect_port), 
                                   handler_factory(self))
            print(f"🌐 Started OAuth callback server on port {self.redirect_port}")
            return True
        except OSError as e:
            print(f"❌ Failed to start callback server: {e}")
            return False
    
    def exchange_code_for_token(self) -> bool:
        """Exchange authorization code for access token."""
        if not self.auth_code:
            return False
        
        try:
            payload = {
                'grant_type': 'authorization_code',
                'client_id': self.app_id,
                'client_secret': self.app_secret,
                'code': self.auth_code,
                'redirect_uri': self.redirect_uri
            }
            
            response = requests.post(
                self.token_url,
                json=payload,
                headers={'Content-Type': 'application/json'},
                timeout=10
            )
            
            if response.status_code == 200:
                data = response.json()
                if data.get('code') == 0:
                    self.access_token = data['data']['access_token']
                    print("✅ Successfully exchanged code for access token")
                    return True
                else:
                    print(f"❌ Token exchange failed: {data.get('msg', 'Unknown error')}")
                    return False
            else:
                print(f"❌ Token exchange HTTP error: {response.status_code}")
                return False
                
        except Exception as e:
            print(f"❌ Token exchange error: {e}")
            return False
    
    def get_user_info(self) -> dict:
        """Get user information using access token."""
        if not self.access_token:
            return None
        
        try:
            headers = {
                'Authorization': f'Bearer {self.access_token}',
                'Content-Type': 'application/json'
            }
            
            response = requests.get(
                self.user_info_url,
                headers=headers,
                timeout=10
            )
            
            if response.status_code == 200:
                data = response.json()
                if data.get('code') == 0:
                    self.user_info = data['data']
                    print("✅ Successfully retrieved user information")
                    return self.user_info
                else:
                    print(f"❌ User info failed: {data.get('msg', 'Unknown error')}")
                    return None
            else:
                print(f"❌ User info HTTP error: {response.status_code}")
                return None
                
        except Exception as e:
            print(f"❌ User info error: {e}")
            return None
    
    def authorize(self) -> dict:
        """Complete OAuth authorization flow."""
        print("🚀 Starting Lark OAuth Authorization Flow")
        print("=" * 45)
        
        # Start callback server
        if not self.start_callback_server():
            print("❌ Failed to start callback server")
            return None
        
        # Start server in background thread
        server_thread = threading.Thread(target=self.server.serve_forever)
        server_thread.daemon = True
        server_thread.start()
        
        # Generate authorization URL
        auth_url = self.get_authorization_url()
        print(f"🔗 Authorization URL generated")
        print(f"📱 Opening browser for authorization...")
        print()
        print("If the browser doesn't open automatically, visit:")
        print(f"   {auth_url}")
        print()
        
        # Open browser
        try:
            webbrowser.open(auth_url)
        except:
            print("⚠️  Could not open browser automatically")
        
        print("👆 Please authorize the app in your browser...")
        print("⏳ Waiting for authorization...")
        
        # Wait for callback
        timeout = 120  # 2 minutes
        start_time = time.time()
        
        while not self.auth_code and (time.time() - start_time) < timeout:
            time.sleep(1)
        
        # Stop server
        if self.server:
            self.server.shutdown()
            self.server.server_close()
        
        if not self.auth_code:
            print("❌ Authorization timeout or cancelled")
            return None
        
        print("✅ Authorization code received")
        
        # Exchange code for token
        if not self.exchange_code_for_token():
            return None
        
        # Get user information
        user_info = self.get_user_info()
        if not user_info:
            return None
        
        # Prepare result
        result = {
            'access_token': self.access_token,
            'user_info': user_info,
            'open_id': user_info.get('open_id'),
            'name': user_info.get('name'),
            'email': user_info.get('email'),
            'authorized_at': datetime.now().isoformat()
        }
        
        print("🎉 OAuth authorization completed successfully!")
        print(f"   User: {result.get('name', 'Unknown')}")
        print(f"   Open ID: {result.get('open_id', 'Not found')}")
        
        return result
    
    def save_authorization(self, auth_data: dict, filename: str = "lark_user_auth.json"):
        """Save authorization data to file."""
        try:
            with open(filename, 'w') as f:
                json.dump(auth_data, f, indent=2)
            print(f"✅ Authorization saved to {filename}")
        except Exception as e:
            print(f"❌ Failed to save authorization: {e}")
    
    def load_authorization(self, filename: str = "lark_user_auth.json") -> dict:
        """Load authorization data from file."""
        try:
            with open(filename, 'r') as f:
                data = json.load(f)
            print(f"✅ Authorization loaded from {filename}")
            return data
        except FileNotFoundError:
            print(f"⚠️  No authorization file found: {filename}")
            return None
        except Exception as e:
            print(f"❌ Failed to load authorization: {e}")
            return None


def main():
    """Main function to test OAuth flow."""
    # Load app config
    try:
        with open('gmail_config.json', 'r') as f:
            config = json.load(f)
        
        lark_config = config['lark']
        app_id = lark_config['app_id']
        app_secret = lark_config['app_secret']
        
    except Exception as e:
        print(f"❌ Failed to load config: {e}")
        return
    
    # Initialize OAuth handler
    oauth_handler = LarkOAuthHandler(app_id, app_secret)
    
    # Check for existing authorization
    existing_auth = oauth_handler.load_authorization()
    if existing_auth:
        print("📋 Found existing authorization")
        print(f"   User: {existing_auth.get('name', 'Unknown')}")
        print(f"   Open ID: {existing_auth.get('open_id', 'Not found')}")
        print(f"   Authorized: {existing_auth.get('authorized_at', 'Unknown')}")
        
        reauth = input("\nRe-authorize? [y/N]: ").strip().lower()
        if reauth != 'y':
            print("Using existing authorization")
            return existing_auth
    
    # Perform authorization
    auth_data = oauth_handler.authorize()
    
    if auth_data:
        # Save authorization
        oauth_handler.save_authorization(auth_data)
        
        print("\n🎯 Next steps:")
        print("1. Your bot can now send direct messages!")
        print("2. Run: python3 setup_direct_messaging_oauth.py")
        print("3. Test: python3 test_lark_integration.py")
        
        return auth_data
    else:
        print("❌ Authorization failed")
        return None


if __name__ == "__main__":
    main()