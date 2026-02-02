"""
CINEFLIX Database Operations
"""

import logging
from datetime import datetime
from typing import List, Dict, Optional
from motor.motor_asyncio import AsyncIOMotorClient
from config import Config

logger = logging.getLogger(__name__)

class Database:
    def __init__(self):
        self.client = None
        self.db = None
        
    async def connect(self):
        try:
            if not Config.MONGO_URI:
                logger.error("❌ MONGO_URI not set in environment variables!")
                return False
                
            self.client = AsyncIOMotorClient(
                Config.MONGO_URI,
                serverSelectionTimeoutMS=5000,
                connectTimeoutMS=10000
            )
            self.db = self.client[Config.DATABASE_NAME]
            
            # Test connection
            await self.client.admin.command('ping')
            logger.info(f"✅ Connected to database: {Config.DATABASE_NAME}")
            
            # Collections
            self.users = self.db.users
            self.videos = self.db.videos
            self.channels = self.db.channels
            self.banned_users = self.db.banned_users
            self.user_messages = self.db.user_messages
            
            # Indexes
            await self.users.create_index("user_id", unique=True)
            await self.videos.create_index("message_id", unique=True)
            await self.channels.create_index("username", unique=True)
            await self.user_messages.create_index("user_id", unique=True)
            await self.banned_users.create_index("user_id", unique=True)
            
            # Initialize defaults
            await self.initialize_defaults()
            
            logger.info("✅ Database connected!")
            return True
            
        except Exception as e:
            logger.error(f"❌ Database error: {e}")
            return False
    
    async def initialize_defaults(self):
        for channel in Config.DEFAULT_CHANNELS:
            existing = await self.channels.find_one({"username": channel["username"]})
            if not existing:
                await self.channels.insert_one({
                    **channel,
                    "is_active": True,
                    "added_date": datetime.now()
                })
    
    # USER OPERATIONS
    async def add_user(self, user_id: int, username: str = None, first_name: str = None):
        try:
            await self.users.update_one(
                {"user_id": user_id},
                {
                    "$set": {
                        "username": username,
                        "first_name": first_name,
                        "last_active": datetime.now()
                    },
                    "$setOnInsert": {
                        "join_date": datetime.now(),
                        "total_videos_watched": 0
                    }
                },
                upsert=True
            )
        except Exception as e:
            logger.error(f"Error adding user: {e}")
    
    async def get_total_users(self) -> int:
        try:
            return await self.users.count_documents({})
        except:
            return 0
    
    async def get_all_user_ids(self) -> List[int]:
        try:
            users = await self.users.find({}, {"user_id": 1}).to_list(length=None)
            return [u["user_id"] for u in users]
        except:
            return []
    
    async def increment_watch_count(self, user_id: int):
        try:
            await self.users.update_one(
                {"user_id": user_id},
                {"$inc": {"total_videos_watched": 1}}
            )
        except:
            pass
    
    # VIDEO OPERATIONS
    async def add_video(self, message_id: int, title: str = None):
        try:
            await self.videos.update_one(
                {"message_id": message_id},
                {
                    "$set": {
                        "message_id": message_id,
                        "title": title,
                        "added_date": datetime.now()
                    }
                },
                upsert=True
            )
            return True
        except Exception as e:
            logger.error(f"Error adding video: {e}")
            return False
    
    async def video_exists(self, message_id: int) -> bool:
        try:
            video = await self.videos.find_one({"message_id": message_id})
            return video is not None
        except:
            return False
    
    async def get_total_videos(self) -> int:
        try:
            return await self.videos.count_documents({})
        except:
            return 0
    
    # CHANNEL OPERATIONS
    async def get_all_channels(self) -> List[Dict]:
        try:
            channels = await self.channels.find(
                {"is_active": True}
            ).sort("position", 1).to_list(length=None)
            return channels
        except:
            return []
    
    async def add_channel(self, username: str, chat_id: int, name: str = None) -> bool:
        try:
            channels = await self.get_all_channels()
            max_pos = max([c.get("position", 0) for c in channels], default=0)
            
            await self.channels.insert_one({
                "username": username,
                "chat_id": chat_id,
                "name": name or username,
                "position": max_pos + 1,
                "is_active": True,
                "added_date": datetime.now()
            })
            return True
        except Exception as e:
            logger.error(f"Error adding channel: {e}")
            return False
    
    async def remove_channel(self, username: str) -> bool:
        try:
            result = await self.channels.update_one(
                {"username": username},
                {"$set": {"is_active": False}}
            )
            return result.modified_count > 0
        except:
            return False
    
    # MESSAGE TRACKING
    async def save_user_messages(self, user_id: int, message_ids: List[int]):
        try:
            await self.user_messages.update_one(
                {"user_id": user_id},
                {
                    "$set": {
                        "message_ids": message_ids,
                        "updated_at": datetime.now()
                    }
                },
                upsert=True
            )
        except:
            pass
    
    async def get_user_messages(self, user_id: int) -> List[int]:
        try:
            data = await self.user_messages.find_one({"user_id": user_id})
            return data.get("message_ids", []) if data else []
        except:
            return []
    
    async def clear_user_messages(self, user_id: int):
        try:
            await self.user_messages.delete_one({"user_id": user_id})
        except:
            pass
    
    # BAN OPERATIONS
    async def ban_user(self, user_id: int, reason: str = None) -> bool:
        try:
            await self.banned_users.update_one(
                {"user_id": user_id},
                {
                    "$set": {
                        "user_id": user_id,
                        "reason": reason,
                        "banned_at": datetime.now()
                    }
                },
                upsert=True
            )
            return True
        except:
            return False
    
    async def unban_user(self, user_id: int) -> bool:
        try:
            result = await self.banned_users.delete_one({"user_id": user_id})
            return result.deleted_count > 0
        except:
            return False
    
    async def is_user_banned(self, user_id: int) -> bool:
        try:
            banned = await self.banned_users.find_one({"user_id": user_id})
            return banned is not None
        except:
            return False
    
    async def get_banned_users(self) -> List[Dict]:
        try:
            return await self.banned_users.find({}).to_list(length=None)
        except:
            return []
    
    # STATISTICS
    async def get_stats(self) -> Dict:
        try:
            return {
                "total_users": await self.get_total_users(),
                "total_videos": await self.get_total_videos(),
                "total_channels": len(await self.get_all_channels()),
                "banned_users": len(await self.get_banned_users())
            }
        except:
            return {}

db = Database()
