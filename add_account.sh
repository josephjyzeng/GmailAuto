#!/bin/bash
# Quick script to add another Gmail account

echo "📧 Add Another Gmail Account"
echo "============================"

# Get account details
read -p "Enter account name (e.g., 'work', 'personal2'): " ACCOUNT_NAME
read -p "Enter email address: " EMAIL

if [ -z "$ACCOUNT_NAME" ] || [ -z "$EMAIL" ]; then
    echo "❌ Account name and email are required"
    exit 1
fi

# Create account directory
ACCOUNT_DIR="account_${ACCOUNT_NAME}"
mkdir -p "$ACCOUNT_DIR"

# Copy base configuration
cp gmail_config.json "$ACCOUNT_DIR/"
cp .env "$ACCOUNT_DIR/"

echo ""
echo "✅ Created account directory: $ACCOUNT_DIR"
echo ""
echo "🔧 Next steps:"
echo "1. Get Google Cloud credentials for $EMAIL:"
echo "   - Go to: https://console.cloud.google.com/"
echo "   - Create/select project"
echo "   - Enable Gmail API"
echo "   - Create credentials (OAuth 2.0)"
echo "   - Download and save as: $ACCOUNT_DIR/credentials.json"
echo ""
echo "2. Authenticate the account:"
echo "   cd $ACCOUNT_DIR"
echo "   python ../setup_gmail_api.py --credentials credentials.json --token token.json"
echo ""
echo "3. Test the account:"
echo "   python ../gmail_ai_scheduler.py --config gmail_config.json --credentials credentials.json --token token.json --test"
echo ""
echo "4. Run the account monitor:"
echo "   cd $ACCOUNT_DIR"
echo "   export ANTHROPIC_API_KEY=\$(grep ANTHROPIC_API_KEY .env | cut -d'=' -f2)"
echo "   nohup python ../gmail_ai_scheduler.py --config gmail_config.json --credentials credentials.json --token token.json > gmail_monitor.log 2>&1 &"
echo ""
echo "5. Monitor logs:"
echo "   tail -f $ACCOUNT_DIR/gmail_monitor.log"