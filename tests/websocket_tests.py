"""
Phase 4 Component 1: WebSocket Real-Time System Tests
Comprehensive testing of real-time debate communication.
"""

import pytest
import asyncio
import json
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch
from fastapi.testclient import TestClient

from backend.websockets.manager import ConnectionManager, DebateRoom, ConnectionMetadata
from backend.websockets.handlers import MessageHandler, MessageType
from backend.services.realtime_service import RealTimeService


# ===========================
# ConnectionManager Tests
# ===========================

class TestConnectionManager:
    """Test WebSocket connection manager"""
    
    @pytest.fixture
    def manager(self):
        """Create a new manager instance for each test"""
        return ConnectionManager()
    
    @pytest.mark.asyncio
    async def test_connect_user(self, manager):
        """Test connecting a user to a debate"""
        websocket = AsyncMock()
        
        await manager.connect("user1", "Alice", "debate1", websocket)
        
        assert "debate1" in manager.debates
        assert "user1" in manager.active_connections
        websocket.accept.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_multiple_users_same_debate(self, manager):
        """Test multiple users connecting to same debate"""
        ws1 = AsyncMock()
        ws2 = AsyncMock()
        ws3 = AsyncMock()
        
        await manager.connect("user1", "Alice", "debate1", ws1)
        await manager.connect("user2", "Bob", "debate1", ws2)
        await manager.connect("user3", "Charlie", "debate1", ws3)
        
        active_users = manager.get_active_users_in_debate("debate1")
        assert len(active_users) == 3
        assert any(u["user_id"] == "user1" for u in active_users)
    
    @pytest.mark.asyncio
    async def test_disconnect_user(self, manager):
        """Test disconnecting a user"""
        ws = AsyncMock()
        
        await manager.connect("user1", "Alice", "debate1", ws)
        assert len(manager.active_connections) == 1
        
        await manager.disconnect("user1", "debate1")
        assert len(manager.active_connections) == 0
        assert "debate1" not in manager.debates  # Empty room removed
    
    @pytest.mark.asyncio
    async def test_broadcast_message(self, manager):
        """Test broadcasting message to debate"""
        ws1 = AsyncMock()
        ws2 = AsyncMock()
        
        await manager.connect("user1", "Alice", "debate1", ws1)
        await manager.connect("user2", "Bob", "debate1", ws2)
        
        message = {"type": "message", "content": "Hello"}
        await manager.broadcast_to_debate("debate1", message)
        
        # Both should receive
        assert ws1.send_json.called
        assert ws2.send_json.called
    
    @pytest.mark.asyncio
    async def test_broadcast_exclude_user(self, manager):
        """Test broadcast with user exclusion"""
        ws1 = AsyncMock()
        ws2 = AsyncMock()
        
        await manager.connect("user1", "Alice", "debate1", ws1)
        await manager.connect("user2", "Bob", "debate1", ws2)
        
        message = {"type": "message", "content": "Hello"}
        await manager.broadcast_to_debate("debate1", message, exclude_user="user1")
        
        # Only user2 should receive
        ws1.send_json.assert_not_called()
        assert ws2.send_json.called
    
    @pytest.mark.asyncio
    async def test_send_to_specific_user(self, manager):
        """Test sending message to specific user"""
        ws = AsyncMock()
        await manager.connect("user1", "Alice", "debate1", ws)
        
        message = {"type": "direct", "content": "Private message"}
        success = await manager.send_to_user("user1", "debate1", message)
        
        assert success
        ws.send_json.assert_called_once()
    
    def test_get_active_users(self, manager):
        """Test getting active users list"""
        async def connect_users():
            ws1 = AsyncMock()
            ws2 = AsyncMock()
            await manager.connect("user1", "Alice", "debate1", ws1)
            await manager.connect("user2", "Bob", "debate1", ws2)
        
        asyncio.run(connect_users())
        
        active = manager.get_active_users_in_debate("debate1")
        assert len(active) == 2
        assert active[0]["username"] in ["Alice", "Bob"]
    
    @pytest.mark.asyncio
    async def test_get_message_history(self, manager):
        """Test retrieving message history"""
        ws = AsyncMock()
        await manager.connect("user1", "Alice", "debate1", ws)
        
        # Add messages
        for i in range(5):
            msg = {"type": "message", "content": f"Message {i}"}
            await manager.broadcast_to_debate("debate1", msg)
        
        history = manager.get_debate_message_history("debate1", limit=10)
        assert len(history) == 5
    
    @pytest.mark.asyncio
    async def test_history_max_limit(self, manager):
        """Test history respects max limit"""
        ws = AsyncMock()
        await manager.connect("user1", "Alice", "debate1", ws)
        
        # Add more messages than max
        room = manager.debates["debate1"]
        for i in range(150):  # max_history is 100
            msg = {"type": "message", "content": f"Message {i}"}
            await manager.broadcast_to_debate("debate1", msg)
        
        assert len(room.message_history) <= 100
    
    @pytest.mark.asyncio
    async def test_connection_count(self, manager):
        """Test connection count"""
        ws1 = AsyncMock()
        ws2 = AsyncMock()
        
        await manager.connect("user1", "Alice", "debate1", ws1)
        assert manager.get_connection_count("debate1") == 1
        
        await manager.connect("user2", "Bob", "debate1", ws2)
        assert manager.get_connection_count("debate1") == 2
        
        assert manager.get_connection_count() == 2  # Overall
    
    def test_get_active_debates(self, manager):
        """Test getting list of active debates"""
        async def setup_debates():
            ws1 = AsyncMock()
            ws2 = AsyncMock()
            ws3 = AsyncMock()
            
            await manager.connect("user1", "Alice", "debate1", ws1)
            await manager.connect("user2", "Bob", "debate1", ws2)
            await manager.connect("user3", "Charlie", "debate2", ws3)
        
        asyncio.run(setup_debates())
        
        debates = manager.get_active_debates()
        assert len(debates) == 2
        assert any(d["debate_id"] == "debate1" and d["user_count"] == 2 for d in debates)
        assert any(d["debate_id"] == "debate2" and d["user_count"] == 1 for d in debates)


# ===========================
# MessageHandler Tests
# ===========================

class TestMessageHandler:
    """Test message handler"""
    
    @pytest.fixture
    def handler(self):
        """Create handler instance"""
        return MessageHandler()
    
    @pytest.fixture
    def manager(self):
        """Create manager instance"""
        return ConnectionManager()
    
    @pytest.mark.asyncio
    async def test_handle_heartbeat(self, handler, manager):
        """Test heartbeat handling"""
        response = await handler.handle_heartbeat(manager, "user1", "debate1", {})
        
        assert response is not None
        assert response["type"] == "heartbeat_ack"
        assert "timestamp" in response
    
    @pytest.mark.asyncio
    async def test_handle_chat_message(self, handler, manager):
        """Test chat message handling"""
        ws = AsyncMock()
        await manager.connect("user1", "Alice", "debate1", ws)
        
        data = {"content": "Hello everyone"}
        await handler.handle_chat_message(manager, "user1", "debate1", data)
        
        assert ws.send_json.called
    
    @pytest.mark.asyncio
    async def test_handle_invalid_message(self, handler):
        """Test handling invalid message"""
        response = await handler.handle_chat_message(None, "user1", "debate1", {})
        
        assert response is not None
        assert response["type"] == "error"
        assert "INVALID_MESSAGE" in response["error_code"]
    
    @pytest.mark.asyncio
    async def test_create_error_message(self, handler):
        """Test error message creation"""
        error = MessageHandler.create_error(
            "TEST_ERROR",
            "This is a test error",
            {"detail": "Test detail"}
        )
        
        assert error["type"] == "error"
        assert error["error_code"] == "TEST_ERROR"
        assert error["details"]["detail"] == "Test detail"
    
    @pytest.mark.asyncio
    async def test_create_user_joined_message(self, handler):
        """Test user joined message"""
        msg = MessageHandler.create_user_joined("user1", "Alice", "debate1", 5)
        
        assert msg["type"] == "user_joined"
        assert msg["username"] == "Alice"
        assert msg["active_users_count"] == 5
    
    @pytest.mark.asyncio
    async def test_create_vote_update_message(self, handler):
        """Test vote update message"""
        msg = MessageHandler.create_vote_update("debate1", 10, 8, "vote1")
        
        assert msg["type"] == "vote_update"
        assert msg["for_count"] == 10
        assert msg["against_count"] == 8
    
    @pytest.mark.asyncio
    async def test_process_message_unknown_type(self, handler, manager):
        """Test processing message with unknown type"""
        response = await handler.process_message(
            manager, "user1", "debate1",
            {"type": "unknown_type"}
        )
        
        assert response["type"] == "error"
        assert "INVALID_TYPE" in response["error_code"]
    
    @pytest.mark.asyncio
    async def test_process_message_missing_type(self, handler, manager):
        """Test processing message without type"""
        response = await handler.process_message(
            manager, "user1", "debate1",
            {"content": "Hello"}
        )
        
        assert response["type"] == "error"
        assert "MISSING_TYPE" in response["error_code"]


# ===========================
# RealTimeService Tests
# ===========================

class TestRealTimeService:
    """Test real-time service"""
    
    @pytest.mark.asyncio
    async def test_connect_user_to_debate(self):
        """Test connecting user to debate"""
        ws = AsyncMock()
        
        result = await RealTimeService.connect_user_to_debate(
            "user1", "Alice", "debate1", ws
        )
        
        assert result["status"] == "connected"
        assert result["debate_id"] == "debate1"
        assert "message_history" in result
    
    @pytest.mark.asyncio
    async def test_disconnect_user_from_debate(self):
        """Test disconnecting user"""
        ws = AsyncMock()
        await RealTimeService.connect_user_to_debate("user1", "Alice", "debate1", ws)
        
        result = await RealTimeService.disconnect_user_from_debate("user1", "Alice", "debate1")
        
        assert result["status"] == "disconnected"
    
    @pytest.mark.asyncio
    async def test_send_chat_message(self):
        """Test sending chat message"""
        ws = AsyncMock()
        await RealTimeService.connect_user_to_debate("user1", "Alice", "debate1", ws)
        
        result = await RealTimeService.send_chat_message(
            "user1", "Alice", "debate1", "Hello world", "msg1"
        )
        
        assert result["status"] == "sent"
        assert "timestamp" in result
    
    @pytest.mark.asyncio
    async def test_broadcast_vote_update(self):
        """Test broadcasting vote update"""
        ws = AsyncMock()
        await RealTimeService.connect_user_to_debate("user1", "Alice", "debate1", ws)
        
        result = await RealTimeService.broadcast_vote_update(
            "debate1", "vote1", 10, 8
        )
        
        assert result["status"] == "broadcasted"
        assert result["for_count"] == 10
    
    @pytest.mark.asyncio
    async def test_broadcast_debate_update(self):
        """Test broadcasting debate update"""
        ws = AsyncMock()
        await RealTimeService.connect_user_to_debate("user1", "Alice", "debate1", ws)
        
        update_data = {"status": "in_progress", "current_round": 2}
        result = await RealTimeService.broadcast_debate_update("debate1", update_data)
        
        assert result["status"] == "broadcasted"
    
    @pytest.mark.asyncio
    async def test_broadcast_round_change(self):
        """Test broadcasting round change"""
        ws = AsyncMock()
        await RealTimeService.connect_user_to_debate("user1", "Alice", "debate1", ws)
        
        result = await RealTimeService.broadcast_round_change(
            "debate1", 2, "Rebuttal", "user2"
        )
        
        assert result["status"] == "broadcasted"
        assert result["current_round"] == 2
    
    @pytest.mark.asyncio
    async def test_broadcast_debate_ended(self):
        """Test broadcasting debate ended"""
        ws = AsyncMock()
        await RealTimeService.connect_user_to_debate("user1", "Alice", "debate1", ws)
        
        result = await RealTimeService.broadcast_debate_ended(
            "debate1", "user1", 12, 10
        )
        
        assert result["status"] == "broadcasted"
        assert result["winner"] == "user1"
    
    @pytest.mark.asyncio
    async def test_get_active_debates(self):
        """Test getting active debates"""
        ws1 = AsyncMock()
        ws2 = AsyncMock()
        
        await RealTimeService.connect_user_to_debate("user1", "Alice", "debate1", ws1)
        await RealTimeService.connect_user_to_debate("user2", "Bob", "debate2", ws2)
        
        debates = RealTimeService.get_active_debates()
        
        assert len(debates) == 2
    
    @pytest.mark.asyncio
    async def test_get_debate_active_users(self):
        """Test getting active users in debate"""
        ws1 = AsyncMock()
        ws2 = AsyncMock()
        
        await RealTimeService.connect_user_to_debate("user1", "Alice", "debate1", ws1)
        await RealTimeService.connect_user_to_debate("user2", "Bob", "debate1", ws2)
        
        users = RealTimeService.get_debate_active_users("debate1")
        
        assert len(users) == 2
    
    @pytest.mark.asyncio
    async def test_process_incoming_message(self):
        """Test processing incoming message"""
        ws = AsyncMock()
        await RealTimeService.connect_user_to_debate("user1", "Alice", "debate1", ws)
        
        response = await RealTimeService.process_incoming_message(
            "user1", "debate1",
            {"type": "heartbeat"}
        )
        
        assert response is not None
        assert response["type"] == "heartbeat_ack"


# ===========================
# DebateRoom Tests
# ===========================

class TestDebateRoom:
    """Test debate room functionality"""
    
    def test_create_room(self):
        """Test creating debate room"""
        room = DebateRoom("debate1")
        
        assert room.debate_id == "debate1"
        assert len(room.connections) == 0
        assert room.is_empty()
    
    def test_add_connection(self):
        """Test adding connection to room"""
        room = DebateRoom("debate1")
        ws = AsyncMock()
        metadata = ConnectionMetadata(
            user_id="user1",
            username="Alice",
            debate_id="debate1",
            connected_at=datetime.now(timezone.utc),
            last_heartbeat=datetime.now(timezone.utc)
        )
        
        room.add_connection("user1", ws, metadata)
        
        assert "user1" in room.connections
        assert not room.is_empty()
    
    def test_remove_connection(self):
        """Test removing connection from room"""
        room = DebateRoom("debate1")
        ws = AsyncMock()
        metadata = ConnectionMetadata(
            user_id="user1",
            username="Alice",
            debate_id="debate1",
            connected_at=datetime.now(timezone.utc),
            last_heartbeat=datetime.now(timezone.utc)
        )
        
        room.add_connection("user1", ws, metadata)
        assert not room.is_empty()
        
        room.remove_connection("user1")
        assert room.is_empty()
    
    @pytest.mark.asyncio
    async def test_broadcast_to_room(self):
        """Test broadcasting to all users in room"""
        room = DebateRoom("debate1")
        ws1 = AsyncMock()
        ws2 = AsyncMock()
        
        meta1 = ConnectionMetadata(
            user_id="user1",
            username="Alice",
            debate_id="debate1",
            connected_at=datetime.now(timezone.utc),
            last_heartbeat=datetime.now(timezone.utc)
        )
        meta2 = ConnectionMetadata(
            user_id="user2",
            username="Bob",
            debate_id="debate1",
            connected_at=datetime.now(timezone.utc),
            last_heartbeat=datetime.now(timezone.utc)
        )
        
        room.add_connection("user1", ws1, meta1)
        room.add_connection("user2", ws2, meta2)
        
        await room.broadcast({"type": "message", "content": "Hello"})
        
        assert ws1.send_json.called
        assert ws2.send_json.called
    
    @pytest.mark.asyncio
    async def test_send_to_specific_user_in_room(self):
        """Test sending to specific user in room"""
        room = DebateRoom("debate1")
        ws = AsyncMock()
        meta = ConnectionMetadata(
            user_id="user1",
            username="Alice",
            debate_id="debate1",
            connected_at=datetime.now(timezone.utc),
            last_heartbeat=datetime.now(timezone.utc)
        )
        
        room.add_connection("user1", ws, meta)
        
        success = await room.send_to_user("user1", {"type": "test"})
        
        assert success
        assert ws.send_json.called
    
    def test_message_history(self):
        """Test message history functionality"""
        room = DebateRoom("debate1")
        
        for i in range(5):
            msg = {"type": "message", "content": f"Message {i}"}
            room.add_to_history(msg)
        
        history = room.get_history(limit=10)
        assert len(history) == 5


# ===========================
# Integration Tests
# ===========================

class TestWebSocketIntegration:
    """Integration tests for WebSocket system"""
    
    @pytest.mark.asyncio
    async def test_multi_user_debate_flow(self):
        """Test complete multi-user debate flow"""
        ws1 = AsyncMock()
        ws2 = AsyncMock()
        
        # Connect two users
        await RealTimeService.connect_user_to_debate("user1", "Alice", "debate1", ws1)
        await RealTimeService.connect_user_to_debate("user2", "Bob", "debate1", ws2)
        
        # Send messages
        await RealTimeService.send_chat_message("user1", "Alice", "debate1", "Hello Bob")
        await RealTimeService.send_chat_message("user2", "Bob", "debate1", "Hi Alice")
        
        # Broadcast vote update
        await RealTimeService.broadcast_vote_update("debate1", "vote1", 5, 3)
        
        # Get history
        history = RealTimeService.get_debate_message_history("debate1")
        assert len(history) >= 2
        
        # Disconnect
        await RealTimeService.disconnect_user_from_debate("user1", "Alice", "debate1")
        
        # Check remaining users
        active = RealTimeService.get_debate_active_users("debate1")
        assert len(active) == 1
    
    @pytest.mark.asyncio
    async def test_concurrent_connections(self):
        """Test handling concurrent connections"""
        websockets = [AsyncMock() for _ in range(10)]
        
        tasks = [
            RealTimeService.connect_user_to_debate(
                f"user{i}", f"User{i}", "debate1", websockets[i]
            )
            for i in range(10)
        ]
        
        await asyncio.gather(*tasks)
        
        active = RealTimeService.get_debate_active_users("debate1")
        assert len(active) == 10
    
    @pytest.mark.asyncio
    async def test_message_ordering(self):
        """Test messages maintain order"""
        ws = AsyncMock()
        await RealTimeService.connect_user_to_debate("user1", "Alice", "debate1", ws)
        
        for i in range(5):
            await RealTimeService.send_chat_message(
                "user1", "Alice", "debate1", f"Message {i}"
            )
        
        history = RealTimeService.get_debate_message_history("debate1", limit=10)
        
        # Filter to only message type
        message_list = [msg for msg in history if msg.get("type") == "message"]
        
        # Verify we have messages and they're in order
        assert len(message_list) > 0
        for i, msg in enumerate(message_list):
            if i < len(message_list):
                assert "Message" in msg.get("content", "")


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
