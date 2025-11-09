"""
Phase 4 Component 2: Notification System Tests
Comprehensive testing of notification management.
"""

import pytest
import asyncio
from datetime import datetime
from unittest.mock import AsyncMock, MagicMock, patch

from backend.services.notification_service import (
    NotificationService, Notification, NotificationType, NotificationPriority,
    NotificationChannel, NotificationPreferences, EmailService, NotificationQueue,
    NotificationStore
)


class TestNotificationPreferences:
    """Test notification preferences"""
    
    def test_create_preferences(self):
        """Test creating preferences"""
        prefs = NotificationPreferences(user_id="user1")
        
        assert prefs.user_id == "user1"
        assert prefs.email_notifications is True
        assert prefs.in_app_notifications is True
        assert prefs.digest_emails is True
    
    def test_preferences_with_muted_debates(self):
        """Test preferences with muted debates"""
        prefs = NotificationPreferences(
            user_id="user1",
            muted_debates=["debate1", "debate2"]
        )
        
        assert "debate1" in prefs.muted_debates
        assert len(prefs.muted_debates) == 2
    
    def test_disable_notification_type(self):
        """Test disabling specific notification types"""
        prefs = NotificationPreferences(user_id="user1")
        prefs.notification_types[NotificationType.DEBATE_CREATED] = False
        
        assert prefs.notification_types[NotificationType.DEBATE_CREATED] is False
        assert prefs.notification_types[NotificationType.DEBATE_STARTED] is True


class TestNotification:
    """Test notification model"""
    
    def test_create_notification(self):
        """Test creating notification"""
        notif = Notification(
            user_id="user1",
            title="Test",
            message="Test message",
            notification_type=NotificationType.DEBATE_CREATED
        )
        
        assert notif.user_id == "user1"
        assert notif.title == "Test"
        assert notif.read is False
    
    def test_notification_with_data(self):
        """Test notification with data"""
        data = {"debate_id": "123", "topic": "AI"}
        notif = Notification(
            user_id="user1",
            title="New Debate",
            message="A new debate has been created",
            notification_type=NotificationType.DEBATE_CREATED,
            data=data
        )
        
        assert notif.data["debate_id"] == "123"


class TestNotificationQueue:
    """Test notification queue"""
    
    @pytest.fixture
    def queue(self):
        """Create queue instance"""
        return NotificationQueue()
    
    @pytest.mark.asyncio
    async def test_enqueue_notification(self, queue):
        """Test enqueueing notification"""
        notif = Notification(
            user_id="user1",
            title="Test",
            message="Test message",
            notification_type=NotificationType.DEBATE_CREATED
        )
        
        await queue.enqueue(notif)
        
        assert await queue.get_queue_size() == 1
    
    @pytest.mark.asyncio
    async def test_dequeue_notification(self, queue):
        """Test dequeueing notification"""
        notif = Notification(
            user_id="user1",
            title="Test",
            message="Test message",
            notification_type=NotificationType.DEBATE_CREATED
        )
        
        await queue.enqueue(notif)
        dequeued = await queue.dequeue()
        
        assert dequeued.user_id == "user1"
        assert await queue.get_queue_size() == 0
    
    @pytest.mark.asyncio
    async def test_dequeue_empty_queue(self, queue):
        """Test dequeueing from empty queue"""
        result = await queue.dequeue()
        
        assert result is None


class TestNotificationStore:
    """Test notification store"""
    
    @pytest.fixture
    def store(self):
        """Create store instance"""
        return NotificationStore()
    
    @pytest.mark.asyncio
    async def test_store_notification(self, store):
        """Test storing notification"""
        notif = Notification(
            id="notif_1",
            user_id="user1",
            title="Test",
            message="Test message",
            notification_type=NotificationType.DEBATE_CREATED
        )
        
        await store.store_notification(notif)
        
        notifications = await store.get_notifications("user1")
        assert len(notifications) == 1
    
    @pytest.mark.asyncio
    async def test_get_notifications(self, store):
        """Test getting notifications"""
        for i in range(5):
            notif = Notification(
                id=f"notif_{i}",
                user_id="user1",
                title=f"Test {i}",
                message="Test message",
                notification_type=NotificationType.DEBATE_CREATED
            )
            await store.store_notification(notif)
        
        notifications = await store.get_notifications("user1", limit=3)
        assert len(notifications) == 3
    
    @pytest.mark.asyncio
    async def test_mark_as_read(self, store):
        """Test marking notification as read"""
        notif = Notification(
            id="notif_1",
            user_id="user1",
            title="Test",
            message="Test message",
            notification_type=NotificationType.DEBATE_CREATED
        )
        
        await store.store_notification(notif)
        success = await store.mark_as_read("user1", "notif_1")
        
        assert success is True
        notifications = await store.get_notifications("user1")
        assert notifications[0].read is True
    
    @pytest.mark.asyncio
    async def test_get_unread_count(self, store):
        """Test getting unread count"""
        notif1 = Notification(
            id="notif_1",
            user_id="user1",
            title="Test 1",
            message="Message 1",
            notification_type=NotificationType.DEBATE_CREATED
        )
        notif2 = Notification(
            id="notif_2",
            user_id="user1",
            title="Test 2",
            message="Message 2",
            notification_type=NotificationType.DEBATE_STARTED
        )
        
        await store.store_notification(notif1)
        await store.store_notification(notif2)
        
        count = await store.get_unread_count("user1")
        assert count == 2
        
        await store.mark_as_read("user1", "notif_1")
        count = await store.get_unread_count("user1")
        assert count == 1
    
    @pytest.mark.asyncio
    async def test_delete_notification(self, store):
        """Test deleting notification"""
        notif = Notification(
            id="notif_1",
            user_id="user1",
            title="Test",
            message="Test message",
            notification_type=NotificationType.DEBATE_CREATED
        )
        
        await store.store_notification(notif)
        success = await store.delete_notification("user1", "notif_1")
        
        assert success is True
        notifications = await store.get_notifications("user1")
        assert len(notifications) == 0
    
    @pytest.mark.asyncio
    async def test_store_preferences(self, store):
        """Test storing preferences"""
        prefs = NotificationPreferences(user_id="user1")
        await store.store_preferences(prefs)
        
        retrieved = await store.get_preferences("user1")
        assert retrieved.user_id == "user1"
    
    @pytest.mark.asyncio
    async def test_get_default_preferences(self, store):
        """Test getting default preferences"""
        prefs = await store.get_preferences("user_unknown")
        
        assert prefs.user_id == "user_unknown"
        assert prefs.email_notifications is True


class TestEmailService:
    """Test email service"""
    
    @pytest.fixture
    def email_service(self):
        """Create email service instance"""
        return EmailService()
    
    def test_templates_initialized(self, email_service):
        """Test templates are initialized"""
        assert "debate_created" in email_service.templates
        assert "debate_started" in email_service.templates
        assert "new_message" in email_service.templates
    
    @pytest.mark.asyncio
    async def test_send_email(self, email_service):
        """Test sending email"""
        success = await email_service.send_email(
            "user@example.com",
            "debate_created",
            {"topic": "AI Rights"},
            "user1"
        )
        
        assert success is True
        assert len(email_service.sent_emails) == 1
    
    @pytest.mark.asyncio
    async def test_send_email_invalid_template(self, email_service):
        """Test sending email with invalid template"""
        success = await email_service.send_email(
            "user@example.com",
            "invalid_template",
            {},
            "user1"
        )
        
        assert success is False
    
    @pytest.mark.asyncio
    async def test_email_sent_list(self, email_service):
        """Test email sent list"""
        await email_service.send_email(
            "user1@example.com",
            "debate_created",
            {"topic": "Topic 1"},
            "user1"
        )
        await email_service.send_email(
            "user2@example.com",
            "debate_started",
            {"topic": "Topic 2"},
            "user2"
        )
        
        assert len(email_service.sent_emails) == 2


class TestNotificationService:
    """Test main notification service"""
    
    @pytest.fixture
    def notif_service(self):
        """Create notification service instance"""
        return NotificationService()
    
    @pytest.mark.asyncio
    async def test_create_notification(self, notif_service):
        """Test creating notification"""
        notif = await notif_service.create_notification(
            "user1",
            "New Debate",
            "A new debate has been created",
            NotificationType.DEBATE_CREATED
        )
        
        assert notif is not None
        assert notif.user_id == "user1"
        assert notif.title == "New Debate"
    
    @pytest.mark.asyncio
    async def test_create_notification_with_channels(self, notif_service):
        """Test creating notification with specific channels"""
        channels = [NotificationChannel.IN_APP, NotificationChannel.EMAIL]
        notif = await notif_service.create_notification(
            "user1",
            "Test",
            "Test message",
            NotificationType.DEBATE_STARTED,
            channels=channels
        )
        
        assert NotificationChannel.IN_APP in notif.channels
        assert NotificationChannel.EMAIL in notif.channels
    
    @pytest.mark.asyncio
    async def test_get_notifications(self, notif_service):
        """Test getting notifications"""
        await notif_service.create_notification(
            "user1",
            "Notif 1",
            "Message 1",
            NotificationType.DEBATE_CREATED
        )
        await notif_service.create_notification(
            "user1",
            "Notif 2",
            "Message 2",
            NotificationType.DEBATE_STARTED
        )
        
        notifications = await notif_service.get_notifications("user1")
        
        assert len(notifications) == 2
    
    @pytest.mark.asyncio
    async def test_mark_as_read(self, notif_service):
        """Test marking notification as read"""
        notif = await notif_service.create_notification(
            "user1",
            "Test",
            "Test message",
            NotificationType.DEBATE_CREATED
        )
        
        success = await notif_service.mark_as_read("user1", notif.id)
        
        assert success is True
        notifications = await notif_service.get_notifications("user1")
        assert notifications[0].read is True
    
    @pytest.mark.asyncio
    async def test_delete_notification(self, notif_service):
        """Test deleting notification"""
        notif = await notif_service.create_notification(
            "user1",
            "Test",
            "Test message",
            NotificationType.DEBATE_CREATED
        )
        
        success = await notif_service.delete_notification("user1", notif.id)
        
        assert success is True
        notifications = await notif_service.get_notifications("user1")
        assert len(notifications) == 0
    
    @pytest.mark.asyncio
    async def test_get_unread_count(self, notif_service):
        """Test getting unread count"""
        await notif_service.create_notification(
            "user1",
            "Notif 1",
            "Message 1",
            NotificationType.DEBATE_CREATED
        )
        await notif_service.create_notification(
            "user1",
            "Notif 2",
            "Message 2",
            NotificationType.DEBATE_STARTED
        )
        
        count = await notif_service.get_unread_count("user1")
        
        assert count == 2
    
    @pytest.mark.asyncio
    async def test_update_preferences(self, notif_service):
        """Test updating preferences"""
        prefs = NotificationPreferences(
            user_id="user1",
            email_notifications=False
        )
        
        success = await notif_service.update_preferences(prefs)
        
        assert success is True
        retrieved = await notif_service.get_preferences("user1")
        assert retrieved.email_notifications is False
    
    @pytest.mark.asyncio
    async def test_notification_respects_disabled_type(self, notif_service):
        """Test notification respects disabled notification type"""
        prefs = NotificationPreferences(user_id="user1")
        prefs.notification_types[NotificationType.DEBATE_CREATED] = False
        await notif_service.update_preferences(prefs)
        
        notif = await notif_service.create_notification(
            "user1",
            "Test",
            "Test message",
            NotificationType.DEBATE_CREATED
        )
        
        assert notif is None
    
    @pytest.mark.asyncio
    async def test_notification_respects_muted_debate(self, notif_service):
        """Test notification respects muted debates"""
        prefs = NotificationPreferences(
            user_id="user1",
            muted_debates=["debate1"]
        )
        await notif_service.update_preferences(prefs)
        
        notif = await notif_service.create_notification(
            "user1",
            "Test",
            "Test message",
            NotificationType.DEBATE_CREATED,
            debate_id="debate1"
        )
        
        assert notif is None
    
    @pytest.mark.asyncio
    async def test_send_digest_email(self, notif_service):
        """Test sending digest email"""
        await notif_service.create_notification(
            "user1",
            "Notif 1",
            "Message 1",
            NotificationType.DEBATE_CREATED
        )
        await notif_service.create_notification(
            "user1",
            "Notif 2",
            "Message 2",
            NotificationType.DEBATE_STARTED
        )
        
        success = await notif_service.send_digest_email("user1")
        
        assert success is True
    
    @pytest.mark.asyncio
    async def test_queue_statistics(self, notif_service):
        """Test queue statistics"""
        await notif_service.create_notification(
            "user1",
            "Test",
            "Test message",
            NotificationType.DEBATE_CREATED
        )
        
        stats = await notif_service.get_queue_stats()
        
        assert "queue_size" in stats
        assert "processed_count" in stats
        assert "total_emails_sent" in stats


class TestNotificationIntegration:
    """Integration tests for notification system"""
    
    @pytest.mark.asyncio
    async def test_multi_user_notifications(self):
        """Test notifications for multiple users"""
        service = NotificationService()
        
        for i in range(3):
            await service.create_notification(
                f"user{i}",
                f"Notification {i}",
                f"Message {i}",
                NotificationType.DEBATE_CREATED
            )
        
        for i in range(3):
            notifications = await service.get_notifications(f"user{i}")
            assert len(notifications) == 1
    
    @pytest.mark.asyncio
    async def test_notification_workflow(self):
        """Test complete notification workflow"""
        service = NotificationService()
        
        # Create notification
        notif = await service.create_notification(
            "user1",
            "Debate Started",
            "Your debate has started",
            NotificationType.DEBATE_STARTED
        )
        
        # Check unread count
        count = await service.get_unread_count("user1")
        assert count == 1
        
        # Mark as read
        await service.mark_as_read("user1", notif.id)
        
        # Check unread count again
        count = await service.get_unread_count("user1")
        assert count == 0
        
        # Delete
        await service.delete_notification("user1", notif.id)
        
        # Check it's gone
        notifications = await service.get_notifications("user1")
        assert len(notifications) == 0


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
