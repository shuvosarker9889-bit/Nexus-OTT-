# 🎬 CINEFLIX Telegram Bot

Premium Streaming Bot with Auto Cleanup & Multi-Channel Force Join

## ✨ Features

- ✅ MongoDB Database (Persistent Storage)
- ✅ Multi-Channel Force Join System
- ✅ Auto Message Cleanup (Premium Look)
- ✅ Download Protection
- ✅ Anti-Spam System
- ✅ Admin Panel
- ✅ Ban/Unban Users
- ✅ Broadcast Messages
- ✅ Video Statistics

## 🚀 Railway Deployment

### Step 1: MongoDB Setup

1. Go to https://www.mongodb.com/cloud/atlas
2. Create FREE account
3. Create FREE Cluster (M0)
4. Go to Database Access → Add User
5. Go to Network Access → Add IP → Allow from Anywhere (0.0.0.0/0)
6. Go to Databases → Connect → Drivers
7. Copy Connection String (looks like: `mongodb+srv://username:password@cluster.mongodb.net/`)

### Step 2: Railway Deployment

1. Go to https://railway.app
2. Sign in with GitHub
3. Click "New Project"
4. Select "Deploy from GitHub repo"
5. Connect your GitHub and select this repo
6. Go to "Variables" tab
7. Add these environment variables:

```
BOT_TOKEN=your_bot_token_here
MONGO_URI=your_mongodb_connection_string_here
ADMIN_ID=your_telegram_user_id_here
MINI_APP_URL=your_mini_app_url_here
```

8. Click "Deploy"
9. Wait 2-3 minutes
10. Bot will start automatically!

## 🎛️ Admin Commands

```
/start - Start bot
/help - Help message
/stats - Bot statistics
/broadcast - Send message to all users
/addchannel @username chat_id [name] - Add force join channel
/removechannel @username - Remove channel
/listchannels - List all channels
/ban user_id - Ban user
/unban user_id - Unban user
/banlist - List banned users
/getid - Get your IDs
```

## 📋 How It Works

1. User starts bot → Sees welcome message with channels
2. User opens Mini App → Selects video
3. Bot checks if user joined all channels
4. If not joined → Shows force join message
5. If joined → Sends video with auto cleanup
6. Old messages auto deleted → Clean chat!

## 🔧 Configuration

Edit `config.py` to customize:
- Messages
- Buttons
- Performance settings
- Features toggle

## ⚡ Performance

- Optimized for Railway Free Tier
- Low memory usage (~100-150MB)
- Fast response time (<1 second)
- Handles 10,000+ users easily

## 📞 Support

For issues or questions, contact bot admin.

## 📄 License

MIT License - Free to use and modify
