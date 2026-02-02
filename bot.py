"""
CINEFLIX Telegram Bot
Premium Streaming Bot
"""

import logging
import asyncio
from datetime import datetime
from typing import Dict

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application, CommandHandler, ContextTypes,
    MessageHandler, CallbackQueryHandler, filters
)

from config import Config, Messages, Buttons
from database import db

logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

user_last_request = {}

# ===================== HELPER FUNCTIONS =====================

async def check_spam(user_id: int) -> bool:
    if not Config.ENABLE_ANTI_SPAM:
        return False
    
    current_time = datetime.now()
    if user_id in user_last_request:
        time_diff = (current_time - user_last_request[user_id]).total_seconds()
        if time_diff < Config.ANTI_SPAM_COOLDOWN:
            return True
    
    user_last_request[user_id] = current_time
    return False

async def is_user_member(context: ContextTypes.DEFAULT_TYPE, user_id: int, channel_id: int) -> bool:
    try:
        member = await context.bot.get_chat_member(channel_id, user_id)
        return member.status in ['member', 'administrator', 'creator']
    except:
        return False

async def check_all_channels(context: ContextTypes.DEFAULT_TYPE, user_id: int) -> Dict:
    channels = await db.get_all_channels()
    results = {"all_joined": True, "channels": []}
    
    for channel in channels:
        is_member = await is_user_member(context, user_id, channel["chat_id"])
        results["channels"].append({
            "username": channel["username"],
            "name": channel.get("name", channel["username"]),
            "joined": is_member
        })
        if not is_member:
            results["all_joined"] = False
    
    return results

async def cleanup_old_messages(context: ContextTypes.DEFAULT_TYPE, user_id: int):
    if not Config.ENABLE_AUTO_CLEANUP:
        return
    
    try:
        old_message_ids = await db.get_user_messages(user_id)
        for msg_id in old_message_ids:
            try:
                await context.bot.delete_message(chat_id=user_id, message_id=msg_id)
                await asyncio.sleep(0.05)
            except:
                pass
        await db.clear_user_messages(user_id)
    except Exception as e:
        logger.error(f"Cleanup error: {e}")

def format_channels_list(channels, with_status=False):
    if not channels:
        return "No channels"
    
    lines = []
    for i, ch in enumerate(channels, 1):
        name = ch.get("name", ch["username"])
        username = ch["username"]
        if with_status and "joined" in ch:
            status = "✅" if ch["joined"] else "❌"
            lines.append(f"{status} {i}. {name} ({username})")
        else:
            lines.append(f"   • {name} - {username}")
    return "\n".join(lines)

# ===================== START COMMAND =====================

async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    user_id = user.id
    
    if await db.is_user_banned(user_id):
        await update.message.reply_text(
            "🚫 You are banned.\nContact admin.",
            parse_mode='Markdown'
        )
        return
    
    await db.add_user(user_id, user.username, user.first_name)
    
    # Video request?
    if context.args and len(context.args) > 0:
        video_id = context.args[0]
        await handle_video_request(update, context, video_id)
        return
    
    # Welcome message
    channels = await db.get_all_channels()
    channels_text = format_channels_list(channels)
    
    keyboard = [
        [InlineKeyboardButton(Buttons.OPEN_APP, web_app={"url": Config.MINI_APP_URL})]
    ]
    
    # Add channel buttons
    for channel in channels:
        keyboard.append([
            InlineKeyboardButton(
                f"📢 Join {channel.get('name', channel['username'])}",
                url=f"https://t.me/{channel['username'].replace('@', '')}"
            )
        ])
    
    keyboard.append([InlineKeyboardButton(Buttons.HELP, callback_data="help")])
    
    welcome_text = Messages.WELCOME.format(
        user_name=user.first_name,
        channels_list=channels_text
    )
    
    await update.message.reply_text(
        welcome_text,
        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode='Markdown'
    )

# ===================== VIDEO REQUEST HANDLER =====================

async def handle_video_request(update: Update, context: ContextTypes.DEFAULT_TYPE, video_id: str):
    user = update.effective_user
    user_id = user.id
    chat_id = update.effective_chat.id
    
    # Anti-spam
    if await check_spam(user_id):
        return
    
    # Check banned
    if await db.is_user_banned(user_id):
        await update.message.reply_text("🚫 You are banned.")
        return
    
    # Check channels
    membership = await check_all_channels(context, user_id)
    
    if not membership["all_joined"]:
        # Not joined - show force join
        channels_status = format_channels_list(membership["channels"], with_status=True)
        
        keyboard = []
        for ch in membership["channels"]:
            if not ch["joined"]:
                keyboard.append([
                    InlineKeyboardButton(
                        f"📢 Join {ch['name']}",
                        url=f"https://t.me/{ch['username'].replace('@', '')}"
                    )
                ])
        
        keyboard.append([
            InlineKeyboardButton(Buttons.VERIFY_JOIN, callback_data=f"verify_{video_id}")
        ])
        
        force_join_msg = await update.message.reply_text(
            Messages.FORCE_JOIN.format(channels_status=channels_status),
            reply_markup=InlineKeyboardMarkup(keyboard),
            parse_mode='Markdown'
        )
        
        # Save message for cleanup
        await db.save_user_messages(user_id, [force_join_msg.message_id])
        return
    
    # All joined - send video
    await send_video_to_user(update, context, video_id, user_id, chat_id)

async def send_video_to_user(update, context, video_id, user_id, chat_id):
    try:
        # Show loading
        loading_msg = await update.message.reply_text(Messages.LOADING_VIDEO)
        
        # Delay for smooth experience
        await asyncio.sleep(Config.VIDEO_LOAD_DELAY)
        
        # Cleanup old messages
        await cleanup_old_messages(context, user_id)
        
        # Delete loading message
        try:
            await loading_msg.delete()
        except:
            pass
        
        # Send video
        try:
            video_msg = await context.bot.copy_message(
                chat_id=chat_id,
                from_chat_id=Config.DEFAULT_CHANNELS[0]["chat_id"],
                message_id=int(video_id),
                protect_content=Config.ENABLE_DOWNLOAD_PROTECTION
            )
        except Exception as e:
            logger.error(f"Video send error: {e}")
            await update.message.reply_text(Messages.VIDEO_NOT_FOUND, parse_mode='Markdown')
            return
        
        # Success message with back button
        keyboard = [[InlineKeyboardButton(Buttons.BACK_TO_APP, web_app={"url": Config.MINI_APP_URL})]]
        
        success_msg = await update.message.reply_text(
            Messages.VIDEO_READY,
            reply_markup=InlineKeyboardMarkup(keyboard),
            parse_mode='Markdown'
        )
        
        # Save messages for future cleanup
        await db.save_user_messages(user_id, [video_msg.message_id, success_msg.message_id])
        
        # Update stats
        await db.increment_watch_count(user_id)
        
        logger.info(f"Video {video_id} sent to user {user_id}")
        
    except Exception as e:
        logger.error(f"Error in send_video_to_user: {e}")
        await update.message.reply_text(
            "❌ Something went wrong. Try again.",
            parse_mode='Markdown'
        )

# ===================== CALLBACK HANDLER =====================

async def button_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    data = query.data
    
    if data == "help":
        user_id = query.from_user.id
        if user_id == Config.ADMIN_ID:
            help_text = Messages.ADMIN_HELP
        else:
            help_text = Messages.USER_HELP
        await query.message.reply_text(help_text, parse_mode='Markdown')
    
    elif data.startswith("verify_"):
        video_id = data.replace("verify_", "")
        
        # Create fake update for handler
        update.message = query.message
        await handle_video_request(update, context, video_id)

# ===================== CHANNEL POST HANDLER =====================

async def channel_post_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    message = update.channel_post
    
    if not message:
        return
    
    channels = await db.get_all_channels()
    channel_ids = [ch["chat_id"] for ch in channels]
    
    if message.chat.id not in channel_ids:
        return
    
    if message.video or message.document or message.animation:
        message_id = message.message_id
        
        # Add to database
        await db.add_video(message_id)
        
        info_text = f"""🎬 **New Video Uploaded!**

📋 **Message ID:** `{message_id}`
📝 **For Google Sheet:** `{message_id}`

✅ Video saved to database!"""
        
        try:
            await context.bot.send_message(
                chat_id=Config.ADMIN_ID,
                text=info_text,
                parse_mode='Markdown'
            )
        except Exception as e:
            logger.error(f"Error sending to admin: {e}")

# ===================== ADMIN COMMANDS =====================

async def stats_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != Config.ADMIN_ID:
        return
    
    stats = await db.get_stats()
    
    stats_text = f"""📊 **CINEFLIX Bot Statistics**

👥 Total Users: {stats.get('total_users', 0)}
📹 Total Videos: {stats.get('total_videos', 0)}
📢 Active Channels: {stats.get('total_channels', 0)}
🚫 Banned Users: {stats.get('banned_users', 0)}

🤖 Status: ✅ Running
🌐 Mini App: Active
⚡ Database: Connected"""
    
    await update.message.reply_text(stats_text, parse_mode='Markdown')

async def broadcast_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != Config.ADMIN_ID:
        return
    
    if not context.args:
        await update.message.reply_text(
            "Usage: /broadcast Your message here",
            parse_mode='Markdown'
        )
        return
    
    message = ' '.join(context.args)
    user_ids = await db.get_all_user_ids()
    
    success = 0
    failed = 0
    
    status_msg = await update.message.reply_text("📤 Broadcasting...")
    
    for uid in user_ids:
        try:
            await context.bot.send_message(
                chat_id=uid,
                text=f"📢 **Broadcast:**\n\n{message}",
                parse_mode='Markdown'
            )
            success += 1
            await asyncio.sleep(0.05)
        except:
            failed += 1
    
    await status_msg.edit_text(
        f"✅ Broadcast Complete!\n\n"
        f"✔️ Sent: {success}\n"
        f"❌ Failed: {failed}",
        parse_mode='Markdown'
    )

async def addchannel_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != Config.ADMIN_ID:
        return
    
    if len(context.args) < 2:
        await update.message.reply_text(
            "Usage: /addchannel @username chat_id [name]",
            parse_mode='Markdown'
        )
        return
    
    username = context.args[0]
    try:
        chat_id = int(context.args[1])
    except:
        await update.message.reply_text("Invalid chat_id")
        return
    
    name = ' '.join(context.args[2:]) if len(context.args) > 2 else username
    
    success = await db.add_channel(username, chat_id, name)
    
    if success:
        await update.message.reply_text(f"✅ Channel {username} added!", parse_mode='Markdown')
    else:
        await update.message.reply_text("❌ Failed to add channel", parse_mode='Markdown')

async def removechannel_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != Config.ADMIN_ID:
        return
    
    if not context.args:
        await update.message.reply_text("Usage: /removechannel @username")
        return
    
    username = context.args[0]
    success = await db.remove_channel(username)
    
    if success:
        await update.message.reply_text(f"✅ Channel {username} removed!", parse_mode='Markdown')
    else:
        await update.message.reply_text("❌ Channel not found", parse_mode='Markdown')

async def listchannels_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != Config.ADMIN_ID:
        return
    
    channels = await db.get_all_channels()
    
    if not channels:
        await update.message.reply_text("No channels configured")
        return
    
    text = "📢 **Active Channels:**\n\n"
    for i, ch in enumerate(channels, 1):
        text += f"{i}. {ch.get('name', ch['username'])}\n"
        text += f"   Username: {ch['username']}\n"
        text += f"   Chat ID: `{ch['chat_id']}`\n\n"
    
    await update.message.reply_text(text, parse_mode='Markdown')

async def ban_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != Config.ADMIN_ID:
        return
    
    if not context.args:
        await update.message.reply_text("Usage: /ban user_id [reason]")
        return
    
    try:
        user_id = int(context.args[0])
    except:
        await update.message.reply_text("Invalid user_id")
        return
    
    reason = ' '.join(context.args[1:]) if len(context.args) > 1 else "No reason"
    
    success = await db.ban_user(user_id, reason)
    
    if success:
        await update.message.reply_text(f"✅ User {user_id} banned!", parse_mode='Markdown')
    else:
        await update.message.reply_text("❌ Failed to ban", parse_mode='Markdown')

async def unban_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != Config.ADMIN_ID:
        return
    
    if not context.args:
        await update.message.reply_text("Usage: /unban user_id")
        return
    
    try:
        user_id = int(context.args[0])
    except:
        await update.message.reply_text("Invalid user_id")
        return
    
    success = await db.unban_user(user_id)
    
    if success:
        await update.message.reply_text(f"✅ User {user_id} unbanned!", parse_mode='Markdown')
    else:
        await update.message.reply_text("❌ User not found", parse_mode='Markdown')

async def banlist_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != Config.ADMIN_ID:
        return
    
    banned = await db.get_banned_users()
    
    if not banned:
        await update.message.reply_text("No banned users")
        return
    
    text = "🚫 **Banned Users:**\n\n"
    for b in banned:
        text += f"User ID: `{b['user_id']}`\n"
        text += f"Reason: {b.get('reason', 'N/A')}\n\n"
    
    await update.message.reply_text(text, parse_mode='Markdown')

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    
    if user_id == Config.ADMIN_ID:
        help_text = Messages.ADMIN_HELP
    else:
        help_text = Messages.USER_HELP
    
    await update.message.reply_text(help_text, parse_mode='Markdown')

async def getid_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != Config.ADMIN_ID:
        return
    
    chat_id = update.effective_chat.id
    user_id = update.effective_user.id
    
    await update.message.reply_text(
        f"User ID: `{user_id}`\n"
        f"Chat ID: `{chat_id}`",
        parse_mode='Markdown'
    )

# ===================== ERROR HANDLER =====================

async def error_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    logger.error(f"Update {update} caused error {context.error}")

# ===================== MAIN =====================

def main():
    logger.info("🚀 Starting CINEFLIX Bot...")
    
    application = Application.builder().token(Config.BOT_TOKEN).build()
    
    # Commands
    application.add_handler(CommandHandler("start", start_command))
    application.add_handler(CommandHandler("help", help_command))
    application.add_handler(CommandHandler("stats", stats_command))
    application.add_handler(CommandHandler("broadcast", broadcast_command))
    application.add_handler(CommandHandler("addchannel", addchannel_command))
    application.add_handler(CommandHandler("removechannel", removechannel_command))
    application.add_handler(CommandHandler("listchannels", listchannels_command))
    application.add_handler(CommandHandler("ban", ban_command))
    application.add_handler(CommandHandler("unban", unban_command))
    application.add_handler(CommandHandler("banlist", banlist_command))
    application.add_handler(CommandHandler("getid", getid_command))
    
    # Callbacks
    application.add_handler(CallbackQueryHandler(button_callback))
    
    # Channel posts
    application.add_handler(MessageHandler(
        filters.ChatType.CHANNEL & (filters.VIDEO | filters.Document.ALL | filters.ANIMATION),
        channel_post_handler
    ))
    
    # Error handler
    application.add_error_handler(error_handler)
    
    # Initialize database
    async def post_init(application: Application):
        connected = await db.connect()
        if not connected:
            logger.error("❌ Failed to connect to MongoDB! Check MONGO_URI.")
            logger.error("Bot will continue but features requiring database will not work.")
        else:
            logger.info("✅ Database initialized successfully!")
    
    application.post_init = post_init
    
    logger.info("✅ Bot is running!")
    application.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == '__main__':
    main()
