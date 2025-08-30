#!/usr/bin/env python3
"""
Claude API Client for Email Analysis

This module provides intelligent email analysis and response generation
using Anthropic's Claude API.
"""

import os
import json
import logging
from typing import Dict, Any, Optional, List
from datetime import datetime
from pathlib import Path

try:
    import anthropic
    from dotenv import load_dotenv
    CLAUDE_AVAILABLE = True
except ImportError:
    CLAUDE_AVAILABLE = False
    anthropic = None


class ClaudeAPIClient:
    """
    Claude API client for intelligent email processing.
    """
    
    def __init__(self, api_key: str = None, system_prompt_file: str = "system_prompt.md"):
        """Initialize Claude API client."""
        self.logger = self._setup_logging()
        self.system_prompt_file = system_prompt_file
        
        if not CLAUDE_AVAILABLE:
            self.logger.error("Claude API dependencies not installed. Run: pip install anthropic python-dotenv")
            raise ImportError("anthropic package required for AI-enhanced features")
        
        # Load environment variables
        load_dotenv()
        
        # Get API key
        self.api_key = api_key or os.getenv('ANTHROPIC_API_KEY')
        if not self.api_key:
            raise ValueError(
                "Claude API key required. Set ANTHROPIC_API_KEY environment variable "
                "or pass api_key parameter"
            )
        
        # Load system prompt
        self.system_prompt = self._load_system_prompt()
        
        # Initialize Claude client
        self.client = anthropic.Anthropic(api_key=self.api_key)
        self.logger.info("Claude API client initialized successfully")
    
    def _setup_logging(self) -> logging.Logger:
        """Setup logging for Claude client."""
        logger = logging.getLogger('claude_api_client')
        logger.setLevel(logging.INFO)
        
        if not logger.handlers:
            handler = logging.StreamHandler()
            formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
            handler.setFormatter(formatter)
            logger.addHandler(handler)
        
        return logger
    
    def _load_system_prompt(self) -> str:
        """Load system prompt from external markdown file."""
        try:
            prompt_path = Path(self.system_prompt_file)
            if prompt_path.exists():
                with open(prompt_path, 'r', encoding='utf-8') as f:
                    content = f.read()
                self.logger.info(f"System prompt loaded from {self.system_prompt_file}")
                return content
            else:
                self.logger.warning(f"System prompt file {self.system_prompt_file} not found, using default")
                return self._default_system_prompt()
        except Exception as e:
            self.logger.error(f"Error loading system prompt: {e}, using default")
            return self._default_system_prompt()
    
    def _default_system_prompt(self) -> str:
        """Default system prompt if external file is not available."""
        return """
You are an intelligent email assistant. Analyze emails and generate appropriate responses 
based on the user's context and preferences. Be professional, concise, and helpful.
"""
    
    def analyze_email(self, email: Dict[str, Any], user_context: str = "") -> Dict[str, Any]:
        """
        Analyze email content using Claude API.
        
        Args:
            email: Email dictionary with content
            user_context: Additional context about the user
            
        Returns:
            Analysis dictionary with classification and insights
        """
        try:
            sender_name = email.get('from_name', 'Unknown')
            sender_email = email.get('from_email', '')
            subject = email.get('subject', '')
            body = email.get('body_plain', '')
            
            analysis_prompt = f"""
{self.system_prompt}

TASK: Analyze this email and provide a detailed assessment for automated response generation.

EMAIL DETAILS:
From: {sender_name} <{sender_email}>
Subject: {subject}

EMAIL CONTENT:
{body}

USER CONTEXT:
{user_context}

Please analyze this email and respond with a JSON object containing:

1. "email_type": One of these categories:
   - "business_solicitation": Cold outreach, sales pitches, unsolicited services
   - "existing_business": Legitimate business from known contacts/companies
   - "meeting_request": Scheduling, calls, appointments
   - "personal": Friends, family, personal matters
   - "newsletter": Newsletters, updates, marketing emails
   - "promotional": Promotional offers, sales, discounts, marketing campaigns
   - "notification": System notifications, receipts, confirmations (usually automated)
   - "urgent": Time-sensitive matters requiring prompt attention
   - "spam": Likely spam or suspicious emails
   - "generic": Everything else

2. "confidence": Confidence level (0.0-1.0) in the classification
3. "key_points": List of 2-3 main points from the email
4. "sender_relationship": One of "unknown", "business_contact", "service_provider", "colleague", "personal"
5. "requires_response": Boolean indicating if this email warrants a response
6. "urgency": "low", "medium", "high"
7. "sentiment": "positive", "neutral", "negative"
8. "response_strategy": Recommended approach for response
9. "context_notes": Any important context or background information
10. "should_archive": Boolean indicating if this email should be archived (true for promotional, newsletters, notifications that don't need response)
11. "archive_reason": If should_archive is true, brief reason (e.g., "promotional content", "newsletter", "automated notification")

Respond ONLY with the JSON object, no additional text.
"""

            response = self.client.messages.create(
                model="claude-opus-4-1-20250805",
                max_tokens=1000,
                temperature=0.1,
                messages=[{
                    "role": "user",
                    "content": analysis_prompt
                }]
            )
            
            # Parse JSON response
            analysis_text = response.content[0].text.strip()
            
            # Clean up response if it has markdown formatting
            if analysis_text.startswith('```json'):
                analysis_text = analysis_text.split('```json')[1].split('```')[0].strip()
            elif analysis_text.startswith('```'):
                analysis_text = analysis_text.split('```')[1].split('```')[0].strip()
            
            analysis = json.loads(analysis_text)
            
            self.logger.info(f"Email classified as: {analysis.get('email_type')} (confidence: {analysis.get('confidence', 0):.2f})")
            
            return analysis
            
        except json.JSONDecodeError as e:
            self.logger.error(f"Failed to parse Claude analysis response: {e}")
            return self._fallback_analysis(email)
        except Exception as e:
            self.logger.error(f"Claude API analysis failed: {e}")
            return self._fallback_analysis(email)
    
    def generate_response(self, email: Dict[str, Any], analysis: Dict[str, Any], user_preferences: Dict[str, Any] = None) -> str:
        """
        Generate intelligent response using Claude API.
        
        Args:
            email: Original email dictionary
            analysis: Email analysis from analyze_email()
            user_preferences: User preferences for response style
            
        Returns:
            Generated response text
        """
        try:
            if user_preferences is None:
                user_preferences = {}
            
            sender_name = email.get('from_name', 'there')
            sender_email = email.get('from_email', '')
            subject = email.get('subject', '')
            body = email.get('body_plain', '')
            
            email_type = analysis.get('email_type', 'generic')
            key_points = analysis.get('key_points', [])
            sender_relationship = analysis.get('sender_relationship', 'unknown')
            urgency = analysis.get('urgency', 'low')
            
            # Prepare user preferences context
            tone = user_preferences.get('tone', 'professional')
            response_length = user_preferences.get('length', 'concise')
            user_name = user_preferences.get('user_name', 'Joseph')
            user_title = user_preferences.get('user_title', '')
            
            response_prompt = f"""
{self.system_prompt}

TASK: Generate a professional email response based on the analysis below.

ORIGINAL EMAIL:
From: {sender_name} <{sender_email}>
Subject: {subject}
Content: {body}

EMAIL ANALYSIS:
Type: {email_type}
Relationship: {sender_relationship}
Key Points: {', '.join(key_points)}
Urgency: {urgency}

USER PREFERENCES:
Name: {user_name}
Title: {user_title}
Preferred tone: {tone}
Response length: {response_length}

Generate ONLY the email response content (no subject line, no "Here's the response:" prefix).
"""

            response = self.client.messages.create(
                model="claude-opus-4-1-20250805",
                max_tokens=500,
                temperature=0.3,
                messages=[{
                    "role": "user", 
                    "content": response_prompt
                }]
            )
            
            generated_response = response.content[0].text.strip()
            
            self.logger.info(f"Generated AI response for {email_type} email")
            
            return generated_response
            
        except Exception as e:
            self.logger.error(f"Claude API response generation failed: {e}")
            return self._fallback_response(email, analysis, user_preferences)
    
    def _fallback_analysis(self, email: Dict[str, Any]) -> Dict[str, Any]:
        """Fallback analysis using simple keyword matching."""
        body = email.get('body_plain', '').lower()
        subject = email.get('subject', '').lower()
        content = f"{body} {subject}"
        
        # Simple keyword-based classification
        should_archive = False
        archive_reason = ""
        requires_response = True
        
        if any(word in content for word in ['unsubscribe', 'newsletter', 'promotional', 'marketing', 'advertisement']):
            email_type = 'promotional'
            should_archive = True
            archive_reason = 'promotional content'
            requires_response = False
        elif any(word in content for word in ['notification', 'receipt', 'confirmation', 'automated', 'no-reply']):
            email_type = 'notification'
            should_archive = True
            archive_reason = 'automated notification'
            requires_response = False
        elif any(word in content for word in ['service', 'offer', 'marketing', 'sale', 'business']):
            email_type = 'business_solicitation'
        elif any(word in content for word in ['meeting', 'call', 'schedule', 'appointment']):
            email_type = 'meeting_request'
        elif any(word in content for word in ['investment', 'portfolio', 'account', 'proposal']):
            email_type = 'existing_business'
        else:
            email_type = 'generic'
        
        return {
            'email_type': email_type,
            'confidence': 0.6,
            'key_points': ['Automated analysis'],
            'sender_relationship': 'unknown',
            'requires_response': requires_response,
            'urgency': 'low',
            'sentiment': 'neutral',
            'response_strategy': 'standard',
            'context_notes': 'Fallback analysis used',
            'should_archive': should_archive,
            'archive_reason': archive_reason
        }
    
    def _fallback_response(self, email: Dict[str, Any], analysis: Dict[str, Any], user_preferences: Dict[str, Any] = None) -> str:
        """Fallback response using templates."""
        sender_name = email.get('from_name', 'there')
        user_name = (user_preferences or {}).get('user_name', 'Joseph')
        email_type = analysis.get('email_type', 'generic')
        
        templates = {
            'business_solicitation': f"""Hi {sender_name},

Thank you for reaching out about your services.

I appreciate the offer, but I'm not currently looking for additional services in this area. I have existing arrangements that are working well for my needs.

Best of luck with your business.

Best regards,
{user_name}""",
            
            'existing_business': f"""Hi {sender_name},

Thank you for your email.

I'll review the information you've provided and get back to you regarding next steps.

Best regards,
{user_name}""",
            
            'meeting_request': f"""Hi {sender_name},

Thank you for your email regarding a meeting.

I'll need to review my schedule and get back to you. Could you please provide more details about the proposed meeting?

Best regards,
{user_name}""",
            
            'generic': f"""Hi {sender_name},

Thank you for your email.

I'll review your message and get back to you if needed.

Best regards,
{user_name}"""
        }
        
        return templates.get(email_type, templates['generic'])
    
    def test_connection(self) -> bool:
        """Test Claude API connection."""
        try:
            response = self.client.messages.create(
                model="claude-opus-4-1-20250805",
                max_tokens=50,
                messages=[{
                    "role": "user",
                    "content": "Please respond with 'API connection successful'"
                }]
            )
            
            result = response.content[0].text.strip()
            if "successful" in result.lower():
                self.logger.info("Claude API connection test successful")
                return True
            else:
                self.logger.warning(f"Unexpected test response: {result}")
                return False
                
        except Exception as e:
            self.logger.error(f"Claude API connection test failed: {e}")
            return False