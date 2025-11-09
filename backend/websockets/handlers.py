"""
WebSocket Message Handlers
Handles different types of WebSocket messages.
"""

import logging
from datetime import datetime, timezone
from typing import Dict, Any, Optional
from pydantic import BaseModel, Field, ConfigDict
from enum import Enum

logger = logging.getLogger(__name__)


class MessageType(str, Enum):
    """WebSocket message types"""
    # Connection
    CONNECT = "connect"
    DISCONNECT = "disconnect"
    HEARTBEAT = "heartbeat"
    
    # Messaging
    MESSAGE = "message"
    TYPING = "typing"
    STOPPED_TYPING = "stopped_typing"
    
    # Voting
    VOTE = "vote"
    VOTE_UPDATE = "vote_update"
    
    # Room events
    USER_JOINED = "user_joined"
    USER_LEFT = "user_left"
    ACTIVE_USERS = "active_users"
    
    # Debate events
    DEBATE_UPDATE = "debate_update"
    ROUND_CHANGE = "round_change"
    DEBATE_ENDED = "debate_ended"
    
    # Errors
    ERROR = "error"


class BaseMessage(BaseModel):
    """Base WebSocket message"""
    type: MessageType
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    user_id: str
    username: str
    debate_id: str
    
    model_config = ConfigDict(
        json_encoders={
            datetime: lambda v: v.isoformat()
        }
    )


class ChatMessage(BaseMessage):
    """Chat message"""
    type: MessageType = MessageType.MESSAGE
    content: str
    message_id: Optional[str] = None
    edited: bool = False
    edited_at: Optional[datetime] = None


class TypingMessage(BaseMessage):
    """User typing indicator"""
    type: MessageType = MessageType.TYPING


class StoppedTypingMessage(BaseMessage):
    """User stopped typing"""
    type: MessageType = MessageType.STOPPED_TYPING


class VoteMessage(BaseMessage):
    """Vote message"""
    type: MessageType = MessageType.VOTE
    vote: str  # "for" or "against"
    vote_id: Optional[str] = None


class VoteUpdateMessage(BaseMessage):
    """Vote update broadcast"""
    type: MessageType = MessageType.VOTE_UPDATE
    for_count: int
    against_count: int
    vote_id: str


class UserJoinedMessage(BaseMessage):
    """User joined room"""
    type: MessageType = MessageType.USER_JOINED
    active_users_count: int


class UserLeftMessage(BaseMessage):
    """User left room"""
    type: MessageType = MessageType.USER_LEFT
    active_users_count: int


class ActiveUsersMessage(BaseMessage):
    """Active users list"""
    type: MessageType = MessageType.ACTIVE_USERS
    users: list


class DebateUpdateMessage(BaseMessage):
    """Debate state update"""
    type: MessageType = MessageType.DEBATE_UPDATE
    debate_data: Dict[str, Any]


class RoundChangeMessage(BaseMessage):
    """Round change notification"""
    type: MessageType = MessageType.ROUND_CHANGE
    current_round: int
    round_name: str
    next_speaker: Optional[str] = None


class DebateEndedMessage(BaseMessage):
    """Debate ended notification"""
    type: MessageType = MessageType.DEBATE_ENDED
    winner: Optional[str] = None
    final_votes_for: int
    final_votes_against: int


class HeartbeatMessage(BaseMessage):
    """Heartbeat/ping message"""
    type: MessageType = MessageType.HEARTBEAT


class ErrorMessage(BaseMessage):
    """Error message"""
    type: MessageType = MessageType.ERROR
    error_code: str
    error_message: str
    details: Optional[Dict[str, Any]] = None


class MessageHandler:
    """Handles WebSocket message processing"""
    
    def __init__(self):
        self.handlers: Dict[MessageType, callable] = {
            MessageType.HEARTBEAT: self.handle_heartbeat,
            MessageType.MESSAGE: self.handle_chat_message,
            MessageType.TYPING: self.handle_typing,
            MessageType.STOPPED_TYPING: self.handle_stopped_typing,
            MessageType.VOTE: self.handle_vote,
        }
    
    async def handle_heartbeat(self, manager, user_id: str, debate_id: str, data: Dict) -> Optional[Dict]:
        """Handle heartbeat message"""
        await manager.update_heartbeat(user_id, debate_id)
        return {
            "type": "heartbeat_ack",
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
    
    async def handle_chat_message(self, manager, user_id: str, debate_id: str, data: Dict) -> Optional[Dict]:
        """Handle chat message"""
        if not data.get("content"):
            return self.create_error("INVALID_MESSAGE", "Message content required")
        
        message = {
            "type": "message",
            "user_id": user_id,
            "username": data.get("username", "Unknown"),
            "debate_id": debate_id,
            "content": data["content"],
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "message_id": data.get("message_id")
        }
        
        await manager.broadcast_to_debate(debate_id, message)
        return None  # Broadcast handles response
    
    async def handle_typing(self, manager, user_id: str, debate_id: str, data: Dict) -> Optional[Dict]:
        """Handle typing indicator"""
        message = {
            "type": "typing",
            "user_id": user_id,
            "username": data.get("username", "Unknown"),
            "debate_id": debate_id,
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
        
        await manager.broadcast_to_debate(debate_id, message, exclude_user=user_id)
        return None
    
    async def handle_stopped_typing(self, manager, user_id: str, debate_id: str, data: Dict) -> Optional[Dict]:
        """Handle stopped typing"""
        message = {
            "type": "stopped_typing",
            "user_id": user_id,
            "username": data.get("username", "Unknown"),
            "debate_id": debate_id,
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
        
        await manager.broadcast_to_debate(debate_id, message, exclude_user=user_id)
        return None
    
    async def handle_vote(self, manager, user_id: str, debate_id: str, data: Dict) -> Optional[Dict]:
        """Handle vote message"""
        if data.get("vote") not in ["for", "against"]:
            return self.create_error("INVALID_VOTE", "Vote must be 'for' or 'against'")
        
        message = {
            "type": "vote",
            "user_id": user_id,
            "debate_id": debate_id,
            "vote": data["vote"],
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "vote_id": data.get("vote_id")
        }
        
        await manager.broadcast_to_debate(debate_id, message)
        return None
    
    async def process_message(
        self,
        manager,
        user_id: str,
        debate_id: str,
        data: Dict
    ) -> Optional[Dict]:
        """Process incoming message"""
        message_type = data.get("type")
        
        if not message_type:
            return self.create_error("MISSING_TYPE", "Message type required")
        
        try:
            message_type = MessageType(message_type)
        except ValueError:
            return self.create_error("INVALID_TYPE", f"Unknown message type: {message_type}")
        
        handler = self.handlers.get(message_type)
        if handler:
            try:
                return await handler(manager, user_id, debate_id, data)
            except Exception as e:
                logger.error(f"Error processing {message_type}: {str(e)}")
                return self.create_error(
                    "PROCESSING_ERROR",
                    f"Error processing message: {str(e)}"
                )
        else:
            logger.warning(f"No handler for message type: {message_type}")
            return None
    
    @staticmethod
    def create_error(error_code: str, error_message: str, details: Optional[Dict] = None) -> Dict:
        """Create error message"""
        return {
            "type": "error",
            "error_code": error_code,
            "error_message": error_message,
            "details": details,
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
    
    @staticmethod
    def create_user_joined(user_id: str, username: str, debate_id: str, active_count: int) -> Dict:
        """Create user joined message"""
        return {
            "type": "user_joined",
            "user_id": user_id,
            "username": username,
            "debate_id": debate_id,
            "active_users_count": active_count,
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
    
    @staticmethod
    def create_user_left(user_id: str, username: str, debate_id: str, active_count: int) -> Dict:
        """Create user left message"""
        return {
            "type": "user_left",
            "user_id": user_id,
            "username": username,
            "debate_id": debate_id,
            "active_users_count": active_count,
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
    
    @staticmethod
    def create_active_users(debate_id: str, users: list) -> Dict:
        """Create active users message"""
        return {
            "type": "active_users",
            "debate_id": debate_id,
            "users": users,
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
    
    @staticmethod
    def create_vote_update(debate_id: str, for_count: int, against_count: int, vote_id: str) -> Dict:
        """Create vote update message"""
        return {
            "type": "vote_update",
            "debate_id": debate_id,
            "for_count": for_count,
            "against_count": against_count,
            "vote_id": vote_id,
            "timestamp": datetime.now(timezone.utc).isoformat()
        }


# Global instance
handler = MessageHandler()
