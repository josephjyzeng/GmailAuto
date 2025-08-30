#!/usr/bin/env python3
"""
Draft Notification Logger

Comprehensive logging system for Gmail draft notifications to track all progress,
errors, and activities related to draft creation and Lark notifications.
"""

import json
import logging
import os
from datetime import datetime
from typing import Dict, Any, Optional
from pathlib import Path


class DraftNotificationLogger:
    """
    Specialized logger for draft notifications with detailed tracking.
    """
    
    def __init__(self, log_file: str = "draft_notifications.log", 
                 json_log_file: str = "draft_notifications.json"):
        """Initialize the draft notification logger."""
        self.log_file = log_file
        self.json_log_file = json_log_file
        
        # Setup structured logging
        self.setup_logging()
        
        # Load existing JSON log
        self.json_log = self.load_json_log()
        
        # Initialize counters
        self.session_start = datetime.now()
        self.session_stats = {
            "drafts_created": 0,
            "notifications_sent": 0,
            "notifications_failed": 0,
            "emails_processed": 0,
            "errors": 0
        }
    
    def setup_logging(self):
        """Setup detailed logging configuration."""
        # Create formatter for detailed logs
        formatter = logging.Formatter(
            '%(asctime)s - %(levelname)s - [DRAFT] - %(message)s',
            datefmt='%Y-%m-%d %H:%M:%S'
        )
        
        # File handler for draft notifications
        file_handler = logging.FileHandler(self.log_file)
        file_handler.setFormatter(formatter)
        file_handler.setLevel(logging.DEBUG)
        
        # Console handler
        console_handler = logging.StreamHandler()
        console_handler.setFormatter(formatter)
        console_handler.setLevel(logging.INFO)
        
        # Create logger
        self.logger = logging.getLogger('draft_notifications')
        self.logger.setLevel(logging.DEBUG)
        self.logger.addHandler(file_handler)
        self.logger.addHandler(console_handler)
        
        # Prevent duplicate logs
        self.logger.propagate = False
        
        self.logger.info(f"Draft notification logger initialized - Session started")
    
    def load_json_log(self) -> Dict[str, Any]:
        """Load existing JSON log file."""
        json_path = Path(self.json_log_file)
        if json_path.exists():
            try:
                with open(json_path, 'r') as f:
                    return json.load(f)
            except Exception as e:
                self.logger.warning(f"Failed to load JSON log: {e}")
        
        return {
            "sessions": [],
            "total_stats": {
                "drafts_created": 0,
                "notifications_sent": 0,
                "notifications_failed": 0,
                "emails_processed": 0,
                "errors": 0
            }
        }
    
    def save_json_log(self):
        """Save JSON log to file."""
        try:
            with open(self.json_log_file, 'w') as f:
                json.dump(self.json_log, f, indent=2, default=str)
        except Exception as e:
            self.logger.error(f"Failed to save JSON log: {e}")
    
    def log_email_processing_start(self, email_data: Dict[str, Any]):
        """Log the start of email processing."""
        email_id = email_data.get('id', 'unknown')
        sender = f"{email_data.get('from_name', 'Unknown')} <{email_data.get('from_email', 'unknown@example.com')}>"
        subject = email_data.get('subject', 'No Subject')
        
        self.logger.info(f"EMAIL_PROCESSING_START - ID: {email_id}")
        self.logger.info(f"  From: {sender}")
        self.logger.info(f"  Subject: {subject}")
        
        # Add to JSON log
        entry = {
            "timestamp": datetime.now().isoformat(),
            "event": "email_processing_start",
            "email_id": email_id,
            "sender_name": email_data.get('from_name'),
            "sender_email": email_data.get('from_email'),
            "subject": subject,
            "thread_id": email_data.get('thread_id')
        }
        
        self.add_json_entry(entry)
        self.session_stats["emails_processed"] += 1
    
    def log_ai_analysis(self, email_id: str, analysis: Dict[str, Any], ai_enabled: bool):
        """Log AI analysis results."""
        email_type = analysis.get('email_type', 'unknown')
        confidence = analysis.get('confidence', 0)
        
        self.logger.info(f"AI_ANALYSIS - ID: {email_id}")
        self.logger.info(f"  AI Enabled: {ai_enabled}")
        self.logger.info(f"  Email Type: {email_type}")
        self.logger.info(f"  Confidence: {confidence:.2%}")
        self.logger.info(f"  Key Points: {', '.join(analysis.get('key_points', []))}")
        
        # Add to JSON log
        entry = {
            "timestamp": datetime.now().isoformat(),
            "event": "ai_analysis",
            "email_id": email_id,
            "ai_enabled": ai_enabled,
            "analysis": analysis
        }
        
        self.add_json_entry(entry)
    
    def log_draft_creation_start(self, email_id: str, response_method: str):
        """Log the start of draft creation."""
        self.logger.info(f"DRAFT_CREATION_START - ID: {email_id}")
        self.logger.info(f"  Response Method: {response_method}")
    
    def log_draft_creation_success(self, email_id: str, draft_id: str, response_content: str):
        """Log successful draft creation."""
        response_preview = response_content[:100] + "..." if len(response_content) > 100 else response_content
        
        self.logger.info(f"DRAFT_CREATION_SUCCESS - ID: {email_id}")
        self.logger.info(f"  Draft ID: {draft_id}")
        self.logger.info(f"  Response Length: {len(response_content)} characters")
        self.logger.debug(f"  Response Preview: {response_preview}")
        
        # Add to JSON log
        entry = {
            "timestamp": datetime.now().isoformat(),
            "event": "draft_created",
            "email_id": email_id,
            "draft_id": draft_id,
            "response_length": len(response_content),
            "response_preview": response_preview
        }
        
        self.add_json_entry(entry)
        self.session_stats["drafts_created"] += 1
    
    def log_draft_creation_failed(self, email_id: str, error: str):
        """Log failed draft creation."""
        self.logger.error(f"DRAFT_CREATION_FAILED - ID: {email_id}")
        self.logger.error(f"  Error: {error}")
        
        # Add to JSON log
        entry = {
            "timestamp": datetime.now().isoformat(),
            "event": "draft_creation_failed",
            "email_id": email_id,
            "error": str(error)
        }
        
        self.add_json_entry(entry)
        self.session_stats["errors"] += 1
    
    def log_lark_notification_start(self, email_id: str, lark_method: str):
        """Log the start of Lark notification."""
        self.logger.info(f"LARK_NOTIFICATION_START - ID: {email_id}")
        self.logger.info(f"  Lark Method: {lark_method}")
    
    def log_lark_notification_success(self, email_id: str, notification_data: Dict[str, Any]):
        """Log successful Lark notification."""
        self.logger.info(f"LARK_NOTIFICATION_SUCCESS - ID: {email_id}")
        self.logger.info(f"  Notification sent successfully")
        
        # Add to JSON log
        entry = {
            "timestamp": datetime.now().isoformat(),
            "event": "lark_notification_sent",
            "email_id": email_id,
            "notification_data": notification_data
        }
        
        self.add_json_entry(entry)
        self.session_stats["notifications_sent"] += 1
    
    def log_lark_notification_failed(self, email_id: str, error: str):
        """Log failed Lark notification."""
        self.logger.warning(f"LARK_NOTIFICATION_FAILED - ID: {email_id}")
        self.logger.warning(f"  Error: {error}")
        
        # Add to JSON log
        entry = {
            "timestamp": datetime.now().isoformat(),
            "event": "lark_notification_failed",
            "email_id": email_id,
            "error": str(error)
        }
        
        self.add_json_entry(entry)
        self.session_stats["notifications_failed"] += 1
    
    def log_lark_status_notification(self, message: str, message_type: str, success: bool):
        """Log Lark status notifications."""
        self.logger.info(f"LARK_STATUS_NOTIFICATION - Type: {message_type}")
        self.logger.info(f"  Success: {success}")
        self.logger.debug(f"  Message: {message}")
        
        # Add to JSON log
        entry = {
            "timestamp": datetime.now().isoformat(),
            "event": "lark_status_notification",
            "message_type": message_type,
            "success": success,
            "message": message
        }
        
        self.add_json_entry(entry)
    
    def log_session_summary(self):
        """Log session summary."""
        duration = datetime.now() - self.session_start
        
        self.logger.info("SESSION_SUMMARY")
        self.logger.info(f"  Duration: {duration}")
        self.logger.info(f"  Emails Processed: {self.session_stats['emails_processed']}")
        self.logger.info(f"  Drafts Created: {self.session_stats['drafts_created']}")
        self.logger.info(f"  Notifications Sent: {self.session_stats['notifications_sent']}")
        self.logger.info(f"  Notifications Failed: {self.session_stats['notifications_failed']}")
        self.logger.info(f"  Errors: {self.session_stats['errors']}")
        
        # Add session to JSON log
        session_entry = {
            "start_time": self.session_start.isoformat(),
            "end_time": datetime.now().isoformat(),
            "duration_seconds": duration.total_seconds(),
            "stats": self.session_stats.copy()
        }
        
        self.json_log["sessions"].append(session_entry)
        
        # Update totals
        for key, value in self.session_stats.items():
            self.json_log["total_stats"][key] += value
        
        self.save_json_log()
    
    def add_json_entry(self, entry: Dict[str, Any]):
        """Add an entry to the current session in JSON log."""
        if "current_entries" not in self.json_log:
            self.json_log["current_entries"] = []
        
        self.json_log["current_entries"].append(entry)
        
        # Save periodically (every 10 entries)
        if len(self.json_log["current_entries"]) % 10 == 0:
            self.save_json_log()
    
    def get_stats(self) -> Dict[str, Any]:
        """Get current statistics."""
        return {
            "session_stats": self.session_stats.copy(),
            "total_stats": self.json_log["total_stats"].copy(),
            "session_duration": (datetime.now() - self.session_start).total_seconds()
        }
    
    def log_error(self, context: str, error: str, email_id: str = None):
        """Log general errors."""
        self.logger.error(f"ERROR - Context: {context}")
        if email_id:
            self.logger.error(f"  Email ID: {email_id}")
        self.logger.error(f"  Error: {error}")
        
        # Add to JSON log
        entry = {
            "timestamp": datetime.now().isoformat(),
            "event": "error",
            "context": context,
            "email_id": email_id,
            "error": str(error)
        }
        
        self.add_json_entry(entry)
        self.session_stats["errors"] += 1
    
    def close(self):
        """Close the logger and save final summary."""
        self.log_session_summary()
        self.logger.info("Draft notification logger session ended")
        
        # Move current entries to the last session
        if "current_entries" in self.json_log and self.json_log["sessions"]:
            self.json_log["sessions"][-1]["entries"] = self.json_log["current_entries"]
            del self.json_log["current_entries"]
            self.save_json_log()