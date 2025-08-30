#!/usr/bin/env python3
"""
Gmail API Client

Standalone Gmail client using Google Gmail API for email processing.
This runs completely independent of Claude Code.
"""

import os
import json
import base64
import logging
from typing import Dict, Any, List, Optional
from datetime import datetime, timedelta

# Gmail API imports
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

# Email parsing
import email
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart


class GmailAPIClient:
    """
    Gmail API client for email processing and automation.
    """
    
    # Gmail API scopes
    SCOPES = [
        'https://www.googleapis.com/auth/gmail.readonly',
        'https://www.googleapis.com/auth/gmail.compose',
        'https://www.googleapis.com/auth/gmail.modify'
    ]
    
    def __init__(self, credentials_file: str = "credentials.json", token_file: str = "token.json"):
        """Initialize Gmail API client."""
        self.credentials_file = credentials_file
        self.token_file = token_file
        self.service = None
        self.logger = self._setup_logging()
        
        # Authenticate and build service
        self._authenticate()
    
    def _setup_logging(self) -> logging.Logger:
        """Setup logging for the Gmail client."""
        logger = logging.getLogger('gmail_api_client')
        logger.setLevel(logging.INFO)
        
        if not logger.handlers:
            handler = logging.StreamHandler()
            formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
            handler.setFormatter(formatter)
            logger.addHandler(handler)
        
        return logger
    
    def _authenticate(self):
        """Authenticate with Gmail API using OAuth2."""
        creds = None
        
        # Load existing token
        if os.path.exists(self.token_file):
            creds = Credentials.from_authorized_user_file(self.token_file, self.SCOPES)
        
        # If no valid credentials, get new ones
        if not creds or not creds.valid:
            if creds and creds.expired and creds.refresh_token:
                creds.refresh(Request())
            else:
                if not os.path.exists(self.credentials_file):
                    raise FileNotFoundError(
                        f"Credentials file '{self.credentials_file}' not found. "
                        "Please download it from Google Cloud Console."
                    )
                
                flow = InstalledAppFlow.from_client_secrets_file(
                    self.credentials_file, self.SCOPES
                )
                creds = flow.run_local_server(port=0)
            
            # Save credentials for next run
            with open(self.token_file, 'w') as token:
                token.write(creds.to_json())
        
        # Build Gmail service
        self.service = build('gmail', 'v1', credentials=creds)
        self.logger.info("Successfully authenticated with Gmail API")
    
    def get_user_email(self) -> str:
        """Get the authenticated user's email address."""
        try:
            profile = self.service.users().getProfile(userId='me').execute()
            return profile.get('emailAddress', 'Unknown')
        except Exception as e:
            self.logger.error(f"Failed to get user email: {e}")
            return "Unknown"
    
    def _decode_base64_safe(self, data: str) -> str:
        """Safely decode base64 data."""
        try:
            # Add padding if needed
            missing_padding = len(data) % 4
            if missing_padding:
                data += '=' * (4 - missing_padding)
            
            return base64.urlsafe_b64decode(data).decode('utf-8')
        except Exception as e:
            self.logger.warning(f"Failed to decode base64 data: {e}")
            return ""
    
    def _get_message_body(self, message: Dict[str, Any]) -> str:
        """Extract plain text body from Gmail message."""
        try:
            payload = message.get('payload', {})
            
            # Handle multipart messages
            if 'parts' in payload:
                for part in payload['parts']:
                    if part.get('mimeType') == 'text/plain':
                        body_data = part.get('body', {}).get('data', '')
                        if body_data:
                            return self._decode_base64_safe(body_data)
                    
                    # Check nested parts
                    if 'parts' in part:
                        for nested_part in part['parts']:
                            if nested_part.get('mimeType') == 'text/plain':
                                body_data = nested_part.get('body', {}).get('data', '')
                                if body_data:
                                    return self._decode_base64_safe(body_data)
            
            # Handle single part messages
            elif payload.get('mimeType') == 'text/plain':
                body_data = payload.get('body', {}).get('data', '')
                if body_data:
                    return self._decode_base64_safe(body_data)
            
            return ""
            
        except Exception as e:
            self.logger.error(f"Error extracting message body: {e}")
            return ""
    
    def _get_header_value(self, headers: List[Dict[str, str]], name: str) -> str:
        """Get header value by name."""
        for header in headers:
            if header.get('name', '').lower() == name.lower():
                return header.get('value', '')
        return ""
    
    def search_emails(self, query: str, max_results: int = 10) -> List[Dict[str, Any]]:
        """
        Search for emails using Gmail search query.
        
        Args:
            query: Gmail search query (e.g., "is:unread category:primary")
            max_results: Maximum number of emails to return
            
        Returns:
            List of email dictionaries with parsed content
        """
        try:
            self.logger.info(f"Searching emails with query: {query}")
            
            # Search for messages
            results = self.service.users().messages().list(
                userId='me',
                q=query,
                maxResults=max_results
            ).execute()
            
            messages = results.get('messages', [])
            self.logger.info(f"Found {len(messages)} messages")
            
            if not messages:
                return []
            
            # Get full message details
            emails = []
            for msg in messages:
                try:
                    message = self.service.users().messages().get(
                        userId='me',
                        id=msg['id'],
                        format='full'
                    ).execute()
                    
                    # Parse message
                    headers = message.get('payload', {}).get('headers', [])
                    
                    email_data = {
                        'id': message['id'],
                        'thread_id': message['threadId'],
                        'snippet': message.get('snippet', ''),
                        'subject': self._get_header_value(headers, 'Subject'),
                        'from_name': self._extract_name_from_email(self._get_header_value(headers, 'From')),
                        'from_email': self._extract_email_from_header(self._get_header_value(headers, 'From')),
                        'to': self._get_header_value(headers, 'To'),
                        'date': self._get_header_value(headers, 'Date'),
                        'body_plain': self._get_message_body(message),
                        'labels': message.get('labelIds', []),
                        'internal_date': message.get('internalDate', ''),
                        'raw_message': message
                    }
                    
                    emails.append(email_data)
                    
                except Exception as e:
                    self.logger.error(f"Error processing message {msg['id']}: {e}")
                    continue
            
            return emails
            
        except HttpError as e:
            self.logger.error(f"Gmail API error: {e}")
            return []
        except Exception as e:
            self.logger.error(f"Unexpected error searching emails: {e}")
            return []
    
    def _extract_name_from_email(self, from_header: str) -> str:
        """Extract name from email header like 'John Doe <john@example.com>'."""
        try:
            if '<' in from_header:
                name_part = from_header.split('<')[0].strip()
                # Remove quotes
                name_part = name_part.strip('"\'')
                return name_part if name_part else "Unknown"
            return from_header.strip()
        except:
            return "Unknown"
    
    def _extract_email_from_header(self, from_header: str) -> str:
        """Extract email address from header like 'John Doe <john@example.com>'."""
        try:
            if '<' in from_header and '>' in from_header:
                start = from_header.find('<') + 1
                end = from_header.find('>')
                return from_header[start:end].strip()
            return from_header.strip()
        except:
            return ""
    
    def create_draft_reply(self, thread_id: str, reply_content: str, original_message_id: str = None) -> Optional[str]:
        """
        Create a draft reply to an email thread.
        
        Args:
            thread_id: Gmail thread ID to reply to
            reply_content: Plain text content of the reply
            original_message_id: Original message ID (optional)
            
        Returns:
            Draft ID if successful, None otherwise
        """
        try:
            self.logger.info(f"Creating draft reply for thread: {thread_id}")
            
            # Get original message for reference
            if original_message_id:
                original_msg = self.service.users().messages().get(
                    userId='me',
                    id=original_message_id,
                    format='full'
                ).execute()
                
                headers = original_msg.get('payload', {}).get('headers', [])
                original_subject = self._get_header_value(headers, 'Subject')
                original_from = self._get_header_value(headers, 'From')
                original_to = self._get_header_value(headers, 'To')
                message_id = self._get_header_value(headers, 'Message-ID')
            else:
                # Get any message from the thread for reference
                thread = self.service.users().threads().get(
                    userId='me',
                    id=thread_id
                ).execute()
                
                if thread.get('messages'):
                    original_msg = thread['messages'][0]
                    headers = original_msg.get('payload', {}).get('headers', [])
                    original_subject = self._get_header_value(headers, 'Subject')
                    original_from = self._get_header_value(headers, 'From')
                    original_to = self._get_header_value(headers, 'To')
                    message_id = self._get_header_value(headers, 'Message-ID')
                else:
                    self.logger.error("No messages found in thread")
                    return None
            
            # Create reply message
            reply_msg = MIMEText(reply_content)
            
            # Set reply headers
            reply_subject = original_subject
            if not reply_subject.startswith('Re:'):
                reply_subject = f"Re: {reply_subject}"
            
            reply_msg['Subject'] = reply_subject
            reply_msg['To'] = self._extract_email_from_header(original_from)
            reply_msg['In-Reply-To'] = message_id
            reply_msg['References'] = message_id
            
            # Create draft
            draft_body = {
                'message': {
                    'threadId': thread_id,
                    'raw': base64.urlsafe_b64encode(reply_msg.as_bytes()).decode('utf-8')
                }
            }
            
            draft = self.service.users().drafts().create(
                userId='me',
                body=draft_body
            ).execute()
            
            draft_id = draft['id']
            self.logger.info(f"Created draft reply with ID: {draft_id}")
            
            return draft_id
            
        except HttpError as e:
            self.logger.error(f"Gmail API error creating draft: {e}")
            return None
        except Exception as e:
            self.logger.error(f"Unexpected error creating draft: {e}")
            return None
    
    def get_recent_emails(self, hours_back: int = 3, categories: List[str] = None) -> List[Dict[str, Any]]:
        """
        Get recent emails from specified categories.
        
        Args:
            hours_back: Number of hours to look back
            categories: List of categories to search (e.g., ['primary', 'personal'])
            
        Returns:
            List of email dictionaries
        """
        if categories is None:
            categories = ['primary', 'personal']
        
        # Build query
        category_query = " OR ".join([f"category:{cat}" for cat in categories])
        query = f"({category_query}) is:unread newer_than:{hours_back}h"
        
        return self.search_emails(query, max_results=10)
    
    def mark_as_read(self, message_id: str) -> bool:
        """Mark a message as read."""
        try:
            self.service.users().messages().modify(
                userId='me',
                id=message_id,
                body={'removeLabelIds': ['UNREAD']}
            ).execute()
            
            self.logger.info(f"Marked message {message_id} as read")
            return True
            
        except HttpError as e:
            self.logger.error(f"Error marking message as read: {e}")
            return False
    
    def archive_message(self, message_id: str) -> bool:
        """Archive a message by removing it from inbox."""
        try:
            self.service.users().messages().modify(
                userId='me',
                id=message_id,
                body={'removeLabelIds': ['INBOX']}
            ).execute()
            
            self.logger.info(f"Archived message {message_id}")
            return True
            
        except HttpError as e:
            self.logger.error(f"Error archiving message: {e}")
            return False
    
    def archive_and_mark_read(self, message_id: str) -> bool:
        """Archive a message and mark it as read."""
        try:
            self.service.users().messages().modify(
                userId='me',
                id=message_id,
                body={'removeLabelIds': ['INBOX', 'UNREAD']}
            ).execute()
            
            self.logger.info(f"Archived and marked message {message_id} as read")
            return True
            
        except HttpError as e:
            self.logger.error(f"Error archiving and marking message as read: {e}")
            return False
    
    def test_connection(self) -> bool:
        """Test Gmail API connection."""
        try:
            profile = self.service.users().getProfile(userId='me').execute()
            email_address = profile.get('emailAddress', 'Unknown')
            self.logger.info(f"Successfully connected to Gmail API for: {email_address}")
            return True
            
        except Exception as e:
            self.logger.error(f"Failed to connect to Gmail API: {e}")
            return False