"""
Real-Time Service
Manages real-time debate operations and state synchronization.
"""

import logging
from typing import Dict, List, Optional, Any
from datetime import datetime, timezone
from websockets.manager import manager as ws_manager
from websockets.handlers import handler as msg_handler

logger = logging.getLogger(__name__)


class RealTimeService:
    """Service for managing real-time debate features"""
    
    @staticmethod
    async def connect_user_to_debate(
        user_id: str,
        username: str,
        debate_id: str,
        websocket
    ) -> Dict[str, Any]:
        """Connect user to a debate's real-time channel"""
        try:
            await ws_manager.connect(user_id, username, debate_id, websocket)
            
            # Get active users
            active_users = ws_manager.get_active_users_in_debate(debate_id)
            
            # Notify others
            join_message = msg_handler.create_user_joined(
                user_id, username, debate_id, len(active_users)
            )
            await ws_manager.broadcast_to_debate(debate_id, join_message, exclude_user=user_id)
            
            # Get message history
            history = ws_manager.get_debate_message_history(debate_id, limit=50)
            
            return {
                "status": "connected",
                "debate_id": debate_id,
                "user_id": user_id,
                "active_users": active_users,
                "message_history": history
            }
        except Exception as e:
            logger.error(f"Error connecting user {user_id} to debate {debate_id}: {str(e)}")
            raise
    
    @staticmethod
    async def disconnect_user_from_debate(
        user_id: str,
        username: str,
        debate_id: str
    ) -> Dict[str, str]:
        """Disconnect user from debate"""
        try:
            # Get active users before disconnect
            active_before = ws_manager.get_active_users_in_debate(debate_id)
            
            # Disconnect
            await ws_manager.disconnect(user_id, debate_id)
            
            # Get active users after disconnect
            active_after = ws_manager.get_active_users_in_debate(debate_id)
            
            # Notify others
            leave_message = msg_handler.create_user_left(
                user_id, username, debate_id, len(active_after)
            )
            await ws_manager.broadcast_to_debate(debate_id, leave_message)
            
            return {
                "status": "disconnected",
                "debate_id": debate_id,
                "user_id": user_id
            }
        except Exception as e:
            logger.error(f"Error disconnecting user {user_id} from debate {debate_id}: {str(e)}")
            raise
    
    @staticmethod
    async def send_chat_message(
        user_id: str,
        username: str,
        debate_id: str,
        content: str,
        message_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """Send chat message to debate room"""
        try:
            message = {
                "type": "message",
                "user_id": user_id,
                "username": username,
                "debate_id": debate_id,
                "content": content,
                "message_id": message_id,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "edited": False
            }
            
            await ws_manager.broadcast_to_debate(debate_id, message)
            
            return {
                "status": "sent",
                "message_id": message_id,
                "timestamp": message["timestamp"]
            }
        except Exception as e:
            logger.error(f"Error sending message: {str(e)}")
            raise
    
    @staticmethod
    async def broadcast_vote_update(
        debate_id: str,
        vote_id: str,
        for_count: int,
        against_count: int
    ) -> Dict[str, Any]:
        """Broadcast updated vote counts to debate room"""
        try:
            message = msg_handler.create_vote_update(
                debate_id, for_count, against_count, vote_id
            )
            await ws_manager.broadcast_to_debate(debate_id, message)
            
            return {
                "status": "broadcasted",
                "for_count": for_count,
                "against_count": against_count
            }
        except Exception as e:
            logger.error(f"Error broadcasting vote update: {str(e)}")
            raise
    
    @staticmethod
    async def broadcast_debate_update(
        debate_id: str,
        debate_data: Dict[str, Any]
    ) -> Dict[str, str]:
        """Broadcast debate state update"""
        try:
            message = {
                "type": "debate_update",
                "debate_id": debate_id,
                "debate_data": debate_data,
                "timestamp": datetime.now(timezone.utc).isoformat()
            }
            
            await ws_manager.broadcast_to_debate(debate_id, message)
            
            return {"status": "broadcasted"}
        except Exception as e:
            logger.error(f"Error broadcasting debate update: {str(e)}")
            raise
    
    @staticmethod
    async def broadcast_round_change(
        debate_id: str,
        current_round: int,
        round_name: str,
        next_speaker: Optional[str] = None
    ) -> Dict[str, Any]:
        """Broadcast round change to debate room"""
        try:
            message = {
                "type": "round_change",
                "debate_id": debate_id,
                "current_round": current_round,
                "round_name": round_name,
                "next_speaker": next_speaker,
                "timestamp": datetime.now(timezone.utc).isoformat()
            }
            
            await ws_manager.broadcast_to_debate(debate_id, message)
            
            return {
                "status": "broadcasted",
                "current_round": current_round,
                "round_name": round_name
            }
        except Exception as e:
            logger.error(f"Error broadcasting round change: {str(e)}")
            raise
    
    @staticmethod
    async def broadcast_debate_ended(
        debate_id: str,
        winner: Optional[str],
        final_votes_for: int,
        final_votes_against: int
    ) -> Dict[str, Any]:
        """Broadcast debate ended notification"""
        try:
            message = {
                "type": "debate_ended",
                "debate_id": debate_id,
                "winner": winner,
                "final_votes_for": final_votes_for,
                "final_votes_against": final_votes_against,
                "timestamp": datetime.now(timezone.utc).isoformat()
            }
            
            await ws_manager.broadcast_to_debate(debate_id, message)
            
            return {
                "status": "broadcasted",
                "winner": winner,
                "final_votes_for": final_votes_for,
                "final_votes_against": final_votes_against
            }
        except Exception as e:
            logger.error(f"Error broadcasting debate ended: {str(e)}")
            raise
    
    @staticmethod
    def get_active_debates() -> List[Dict[str, Any]]:
        """Get list of all active debates with user counts"""
        return ws_manager.get_active_debates()
    
    @staticmethod
    def get_debate_active_users(debate_id: str) -> List[Dict[str, Any]]:
        """Get active users in a debate"""
        return ws_manager.get_active_users_in_debate(debate_id)
    
    @staticmethod
    def get_debate_connection_count(debate_id: str) -> int:
        """Get number of connected users in a debate"""
        return ws_manager.get_connection_count(debate_id)
    
    @staticmethod
    def get_debate_message_history(debate_id: str, limit: int = 50) -> List[Dict[str, Any]]:
        """Get message history for a debate"""
        return ws_manager.get_debate_message_history(debate_id, limit)
    
    @staticmethod
    async def process_incoming_message(
        user_id: str,
        debate_id: str,
        message_data: Dict[str, Any]
    ) -> Optional[Dict[str, Any]]:
        """Process incoming WebSocket message"""
        try:
            return await msg_handler.process_message(
                ws_manager,
                user_id,
                debate_id,
                message_data
            )
        except Exception as e:
            logger.error(f"Error processing message: {str(e)}")
            return msg_handler.create_error(
                "PROCESSING_ERROR",
                f"Error processing message: {str(e)}"
            )
    
    @staticmethod
    async def cleanup_inactive_connections(timeout_seconds: int = 300):
        """Clean up inactive connections"""
        await ws_manager.cleanup_inactive_connections(timeout_seconds)
    
    @staticmethod
    def get_connection_stats() -> Dict[str, Any]:
        """Get connection statistics"""
        active_debates = ws_manager.get_active_debates()
        total_connections = sum(d["user_count"] for d in active_debates)
        
        return {
            "total_active_debates": len(active_debates),
            "total_active_connections": total_connections,
            "active_debates": active_debates
        }
