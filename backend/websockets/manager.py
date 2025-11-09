"""
WebSocket Connection Manager
Handles all WebSocket connections, rooms, and message broadcasting.
"""

import logging
from datetime import datetime, timezone
from typing import Dict, Set, List, Optional, Callable, Any
from fastapi import WebSocket
from pydantic import BaseModel, ConfigDict
import asyncio
import json

logger = logging.getLogger(__name__)


class ConnectionMetadata(BaseModel):
    """Metadata for a WebSocket connection"""
    user_id: str
    username: str
    debate_id: Optional[str] = None
    connected_at: datetime
    last_heartbeat: datetime
    
    model_config = ConfigDict(
        json_encoders={
            datetime: lambda v: v.isoformat()
        }
    )


class DebateRoom:
    """Represents a real-time debate room"""
    
    def __init__(self, debate_id: str):
        self.debate_id = debate_id
        self.connections: Dict[str, WebSocket] = {}
        self.metadata: Dict[str, ConnectionMetadata] = {}
        self.message_history: List[Dict[str, Any]] = []
        self.max_history = 100
        self.created_at = datetime.now(timezone.utc)
        
    def add_connection(self, user_id: str, websocket: WebSocket, metadata: ConnectionMetadata):
        """Add connection to room"""
        self.connections[user_id] = websocket
        self.metadata[user_id] = metadata
        logger.info(f"User {metadata.username} joined debate {self.debate_id}")
        
    def remove_connection(self, user_id: str):
        """Remove connection from room"""
        if user_id in self.connections:
            del self.connections[user_id]
            del self.metadata[user_id]
            logger.info(f"User {user_id} left debate {self.debate_id}")
            
    def get_active_users(self) -> List[Dict[str, Any]]:
        """Get list of active users in room"""
        return [
            {
                "user_id": uid,
                "username": meta.username,
                "connected_at": meta.connected_at.isoformat()
            }
            for uid, meta in self.metadata.items()
        ]
    
    def add_to_history(self, message: Dict[str, Any]):
        """Add message to history with max limit"""
        self.message_history.append(message)
        if len(self.message_history) > self.max_history:
            self.message_history.pop(0)
    
    def get_history(self, limit: int = 50) -> List[Dict[str, Any]]:
        """Get message history"""
        return self.message_history[-limit:]
    
    def is_empty(self) -> bool:
        """Check if room has no connections"""
        return len(self.connections) == 0
    
    async def broadcast(self, message: Dict[str, Any], exclude_user: Optional[str] = None):
        """Broadcast message to all users in room"""
        disconnected_users = []
        
        for user_id, websocket in self.connections.items():
            if exclude_user and user_id == exclude_user:
                continue
                
            try:
                await websocket.send_json(message)
            except Exception as e:
                logger.warning(f"Failed to send to {user_id}: {str(e)}")
                disconnected_users.append(user_id)
        
        # Clean up disconnected
        for user_id in disconnected_users:
            self.remove_connection(user_id)
    
    async def send_to_user(self, user_id: str, message: Dict[str, Any]) -> bool:
        """Send message to specific user"""
        if user_id not in self.connections:
            return False
            
        try:
            await self.connections[user_id].send_json(message)
            return True
        except Exception as e:
            logger.warning(f"Failed to send to {user_id}: {str(e)}")
            self.remove_connection(user_id)
            return False


class ConnectionManager:
    """Global WebSocket connection manager"""
    
    def __init__(self):
        self.debates: Dict[str, DebateRoom] = {}
        self.user_debates: Dict[str, Set[str]] = {}  # user_id -> set of debate_ids
        self.active_connections: Dict[str, WebSocket] = {}  # user_id -> websocket
        self.lock = asyncio.Lock()
        
    async def connect(
        self,
        user_id: str,
        username: str,
        debate_id: str,
        websocket: WebSocket
    ):
        """Connect user to debate room"""
        async with self.lock:
            await websocket.accept()
            
            # Create room if needed
            if debate_id not in self.debates:
                self.debates[debate_id] = DebateRoom(debate_id)
            
            # Add to room
            metadata = ConnectionMetadata(
                user_id=user_id,
                username=username,
                debate_id=debate_id,
                connected_at=datetime.now(timezone.utc),
                last_heartbeat=datetime.now(timezone.utc)
            )
            
            self.debates[debate_id].add_connection(user_id, websocket, metadata)
            self.active_connections[user_id] = websocket
            
            # Track user's debates
            if user_id not in self.user_debates:
                self.user_debates[user_id] = set()
            self.user_debates[user_id].add(debate_id)
            
            logger.info(f"User {username} connected to debate {debate_id}")
    
    async def disconnect(self, user_id: str, debate_id: str):
        """Disconnect user from debate room"""
        async with self.lock:
            if debate_id in self.debates:
                self.debates[debate_id].remove_connection(user_id)
                
                # Clean up empty rooms
                if self.debates[debate_id].is_empty():
                    del self.debates[debate_id]
            
            # Remove from user's debates
            if user_id in self.user_debates:
                self.user_debates[user_id].discard(debate_id)
                if not self.user_debates[user_id]:
                    del self.user_debates[user_id]
            
            # Remove active connection
            if user_id in self.active_connections:
                del self.active_connections[user_id]
            
            logger.info(f"User {user_id} disconnected from debate {debate_id}")
    
    async def broadcast_to_debate(
        self,
        debate_id: str,
        message: Dict[str, Any],
        exclude_user: Optional[str] = None
    ):
        """Broadcast message to all users in a debate"""
        if debate_id in self.debates:
            message["timestamp"] = datetime.now(timezone.utc).isoformat()
            self.debates[debate_id].add_to_history(message)
            await self.debates[debate_id].broadcast(message, exclude_user)
    
    async def send_to_user(
        self,
        user_id: str,
        debate_id: str,
        message: Dict[str, Any]
    ) -> bool:
        """Send message to specific user in debate"""
        if debate_id in self.debates:
            message["timestamp"] = datetime.now(timezone.utc).isoformat()
            return await self.debates[debate_id].send_to_user(user_id, message)
        return False
    
    def get_active_users_in_debate(self, debate_id: str) -> List[Dict[str, Any]]:
        """Get active users in a debate"""
        if debate_id in self.debates:
            return self.debates[debate_id].get_active_users()
        return []
    
    def get_user_debates(self, user_id: str) -> Set[str]:
        """Get debates user is connected to"""
        return self.user_debates.get(user_id, set())
    
    def get_debate_message_history(self, debate_id: str, limit: int = 50) -> List[Dict[str, Any]]:
        """Get message history for a debate"""
        if debate_id in self.debates:
            return self.debates[debate_id].get_history(limit)
        return []
    
    def get_connection_count(self, debate_id: Optional[str] = None) -> int:
        """Get number of active connections"""
        if debate_id:
            return len(self.debates.get(debate_id, DebateRoom(debate_id)).connections)
        return len(self.active_connections)
    
    def get_active_debates(self) -> List[Dict[str, Any]]:
        """Get all active debates with user counts"""
        return [
            {
                "debate_id": debate_id,
                "user_count": len(room.connections),
                "users": room.get_active_users(),
                "created_at": room.created_at.isoformat()
            }
            for debate_id, room in self.debates.items()
        ]
    
    async def cleanup_inactive_connections(self, timeout_seconds: int = 300):
        """Clean up inactive connections (for heartbeat monitoring)"""
        async with self.lock:
            now = datetime.now(timezone.utc)
            inactive_users = []
            
            for debate_id, room in list(self.debates.items()):
                for user_id, metadata in list(room.metadata.items()):
                    seconds_inactive = (now - metadata.last_heartbeat).total_seconds()
                    if seconds_inactive > timeout_seconds:
                        inactive_users.append((user_id, debate_id))
            
            # Disconnect inactive users
            for user_id, debate_id in inactive_users:
                logger.warning(f"Disconnecting inactive user {user_id} from debate {debate_id}")
                await self.disconnect(user_id, debate_id)
    
    async def update_heartbeat(self, user_id: str, debate_id: str):
        """Update user's last heartbeat"""
        if debate_id in self.debates and user_id in self.debates[debate_id].metadata:
            self.debates[debate_id].metadata[user_id].last_heartbeat = datetime.now(timezone.utc)


# Global instance
manager = ConnectionManager()
