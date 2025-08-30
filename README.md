# Gmail AI Auto-Reply System

An intelligent Gmail auto-reply system powered by Claude 4 Opus AI that automatically analyzes incoming emails and generates contextual draft responses with real-time Lark/Feishu notifications.

## Features

- **🤖 AI-Powered Email Analysis**: Uses Claude 4 Opus to intelligently categorize and analyze emails
- **📧 Automated Draft Responses**: Generates contextual draft replies based on email content
- **🔔 Real-time Notifications**: Sends notifications to Lark/Feishu with email summaries
- **👥 Multi-Account Support**: Manage multiple Gmail accounts simultaneously
- **🛡️ Smart Filtering**: Automatically filters spam, marketing emails, and excluded domains
- **📊 Comprehensive Logging**: Detailed logging with draft notification tracking
- **⚙️ Configurable**: Customizable email processing rules and AI prompts
- **🔄 Background Monitoring**: Runs continuously with configurable check intervals

## System Architecture

```
┌─────────────────┐    ┌──────────────┐    ┌─────────────────┐
│   Gmail API     │────│   Scheduler  │────│   Claude AI     │
│   (OAuth2)      │    │   (Main)     │    │   (Analysis)    │
└─────────────────┘    └──────────────┘    └─────────────────┘
                              │
                              │
┌─────────────────┐    ┌──────────────┐    ┌─────────────────┐
│   Lark/Feishu   │────│   Draft      │────│   Multi-Account │
│   (Notifications│    │   Generator  │    │   Manager       │
└─────────────────┘    └──────────────┘    └─────────────────┘
```

## Requirements

- Python 3.8+
- Gmail API credentials
- Anthropic Claude API key
- Lark/Feishu webhook (optional)

## Installation

1. **Clone the repository**
   ```bash
   git clone https://github.com/josephjyzeng/GmailAuto.git
   cd GmailAuto
   ```

2. **Set up Python virtual environment**
   ```bash
   python -m venv .venv
   source .venv/bin/activate  # On Windows: .venv\Scripts\activate
   ```

3. **Install dependencies**
   ```bash
   pip install -r requirements_ai.txt
   ```

4. **Configure environment variables**
   ```bash
   cp .env.example .env
   # Edit .env and add your API keys
   ```

## Configuration

### Gmail API Setup
1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Create a new project or select existing one
3. Enable Gmail API
4. Create credentials (OAuth 2.0 Client ID)
5. Download credentials as `credentials.json`

### Claude API Setup
1. Get your API key from [Anthropic Console](https://console.anthropic.com/)
2. Add to `.env` file:
   ```
   ANTHROPIC_API_KEY=your_api_key_here
   ```

### Lark/Feishu Setup (Optional)
1. Create a Lark app and get webhook URL
2. Configure in `lark_user_auth.json`

## Usage

### Single Account
```bash
python gmail_ai_scheduler.py --status-interval 10
```

### Multiple Accounts
```bash
# Start all accounts in background
./start_all_accounts.sh --background

# Monitor logs
tail -f gmail_ai_monitor_main.log

# Stop all accounts
./stop_all_accounts.sh
```

### Add New Account
```bash
./add_account.sh account_name email@example.com
```

## Core Components

### `gmail_ai_scheduler.py`
Main scheduler that runs email checks every 2 hours:
- Connects to Gmail API
- Fetches unread emails from primary/personal categories
- Filters emails based on configured rules
- Processes emails with Claude AI
- Creates draft responses
- Sends notifications to Lark

### `claude_api_client.py`
Handles communication with Claude 4 Opus:
- Loads system prompt from `system_prompt.md`
- Analyzes email content and context
- Generates appropriate responses
- Categorizes email types (business, personal, spam, etc.)

### `gmail_api_client.py`
Gmail API interface:
- OAuth2 authentication
- Email fetching and searching
- Draft creation and management
- Email marking (read/unread)

### `lark_direct_client.py`
Lark/Feishu integration:
- OAuth authentication
- Direct messaging
- Notification formatting
- Status updates

## Email Processing Rules

The system automatically:
- ✅ Processes emails from primary/personal categories
- ✅ Handles business inquiries, personal messages
- ❌ Skips marketing emails, newsletters
- ❌ Ignores excluded domains (configurable)
- ❌ Filters out automated/no-reply emails

## System Prompt

The AI behavior is controlled by `system_prompt.md`, which contains:
- Role definition (CEO of HouseSigma)
- Response guidelines and tone
- Email categorization rules
- Specific handling instructions

## Monitoring & Persistence

### macOS LaunchAgent (Recommended)
For persistent background operation that survives system sleep:

```bash
# The system can automatically create a LaunchAgent
# See logs in launchd_stderr.log
```

### Manual Monitoring
```bash
# View live logs
tail -f gmail_ai_monitor_main.log

# Check processing status
grep "Email check completed" gmail_ai_monitor_main.log
```

## File Structure

```
GmailAuto/
├── gmail_ai_scheduler.py      # Main scheduler
├── claude_api_client.py       # Claude AI integration
├── gmail_api_client.py        # Gmail API client
├── lark_direct_client.py      # Lark notifications
├── system_prompt.md           # AI system prompt
├── requirements_ai.txt        # Python dependencies
├── start_all_accounts.sh      # Multi-account startup
├── stop_all_accounts.sh       # Stop all processes
├── add_account.sh             # Add new account
└── account_personal/          # Additional account configs
```

## Security & Privacy

- **🔐 OAuth2**: Secure Gmail authentication
- **🛡️ Local Storage**: All data stored locally
- **🚫 No Email Storage**: Only processes emails, doesn't store content
- **🔑 API Keys**: Environment variables for sensitive data
- **📝 Audit Trail**: Comprehensive logging for transparency

## Troubleshooting

### Common Issues

1. **Gmail API Connection Failed**
   ```bash
   # Check credentials and token files
   ls -la credentials.json token.json
   ```

2. **Claude API Errors**
   ```bash
   # Verify API key in .env
   grep ANTHROPIC_API_KEY .env
   ```

3. **Permission Errors**
   ```bash
   # Fix script permissions
   chmod +x *.sh
   ```

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests if applicable
5. Submit a pull request

## License

This project is licensed under the MIT License - see the LICENSE file for details.

## Disclaimer

This tool is designed for legitimate email management purposes. Users are responsible for:
- Reviewing all AI-generated drafts before sending
- Ensuring compliance with email privacy laws
- Proper handling of sensitive information
- Regular monitoring of system behavior

## Support

For issues and questions:
- 📋 [Create an Issue](https://github.com/josephjyzeng/GmailAuto/issues)
- 📖 [Documentation](https://github.com/josephjyzeng/GmailAuto/wiki)
- 💬 [Discussions](https://github.com/josephjyzeng/GmailAuto/discussions)