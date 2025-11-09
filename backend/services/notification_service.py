"""
Phase 4 Component 2: Notification Service
Manages all notification operations: email, in-app, and push-ready.
"""

import logging
import asyncio
from datetime import datetime, timezone
from typing import Dict, List, Optional, Any
from enum import Enum
from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_serializer

logger = logging.getLogger(__name__)


class NotificationType(str, Enum):
    """Types of notifications"""
    DEBATE_CREATED = "debate_created"
    DEBATE_STARTED = "debate_started"
    DEBATE_ENDED = "debate_ended"
    USER_JOINED = "user_joined"
    NEW_MESSAGE = "new_message"
    VOTE_UPDATE = "vote_update"
    ROUND_CHANGE = "round_change"
    USER_MENTIONED = "user_mentioned"
    SYSTEM_ALERT = "system_alert"


class NotificationChannel(str, Enum):
    """Notification delivery channels"""
    EMAIL = "email"
    IN_APP = "in_app"
    PUSH = "push"


class NotificationPriority(str, Enum):
    """Notification priority levels"""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    URGENT = "urgent"


class NotificationPreferences(BaseModel):
    """User notification preferences"""
    user_id: str
    email_notifications: bool = True
    in_app_notifications: bool = True
    push_notifications: bool = False
    digest_emails: bool = True
    digest_frequency: str = "daily"  # daily, weekly
    quiet_hours_enabled: bool = False
    quiet_hours_start: Optional[str] = "22:00"
    quiet_hours_end: Optional[str] = "08:00"
    muted_debates: List[str] = Field(default_factory=list)
    muted_users: List[str] = Field(default_factory=list)
    notification_types: Dict[str, bool] = Field(
        default_factory=lambda: {
            NotificationType.DEBATE_CREATED: True,
            NotificationType.DEBATE_STARTED: True,
            NotificationType.DEBATE_ENDED: True,
            NotificationType.NEW_MESSAGE: True,
            NotificationType.VOTE_UPDATE: True,
            NotificationType.USER_MENTIONED: True,
        }
    )
    
    model_config = ConfigDict(use_enum_values=False)


class Notification(BaseModel):
    """Notification data model"""
    id: Optional[str] = None
    user_id: str
    title: str
    message: str
    notification_type: NotificationType
    priority: NotificationPriority = NotificationPriority.MEDIUM
    channels: List[NotificationChannel] = Field(default_factory=lambda: [NotificationChannel.IN_APP])
    debate_id: Optional[str] = None
    related_user_id: Optional[str] = None
    data: Dict[str, Any] = Field(default_factory=dict)
    read: bool = False
    read_at: Optional[datetime] = None
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    expires_at: Optional[datetime] = None
    
    model_config = ConfigDict()
    
    @field_serializer('created_at', 'read_at', 'expires_at', when_used='json')
    def serialize_datetime(self, value: Optional[datetime]) -> Optional[str]:
        return value.isoformat() if value else None


class EmailTemplate(BaseModel):
    """Email template"""
    template_id: str
    subject: str
    body_html: str
    body_text: str
    placeholders: List[str]


class NotificationQueue:
    """In-memory notification queue"""
    
    def __init__(self):
        self.queue: List[Notification] = []
        self.lock = asyncio.Lock()
        self.processed: List[str] = []
    
    async def enqueue(self, notification: Notification):
        """Add notification to queue"""
        async with self.lock:
            self.queue.append(notification)
            logger.info(f"Notification queued for {notification.user_id}: {notification.title}")
    
    async def dequeue(self) -> Optional[Notification]:
        """Remove notification from queue"""
        async with self.lock:
            if self.queue:
                return self.queue.pop(0)
        return None
    
    async def get_queue_size(self) -> int:
        """Get current queue size"""
        async with self.lock:
            return len(self.queue)
    
    async def mark_processed(self, notification_id: str):
        """Mark notification as processed"""
        async with self.lock:
            self.processed.append(notification_id)


class NotificationStore:
    """In-memory notification storage"""
    
    def __init__(self):
        self.notifications: Dict[str, List[Notification]] = {}
        self.preferences: Dict[str, NotificationPreferences] = {}
        self.lock = asyncio.Lock()
    
    async def store_notification(self, notification: Notification):
        """Store notification"""
        async with self.lock:
            if notification.user_id not in self.notifications:
                self.notifications[notification.user_id] = []
            self.notifications[notification.user_id].append(notification)
    
    async def get_notifications(self, user_id: str, limit: int = 50, offset: int = 0) -> List[Notification]:
        """Get user's notifications"""
        async with self.lock:
            notifications = self.notifications.get(user_id, [])
            return sorted(notifications, key=lambda x: x.created_at, reverse=True)[offset:offset+limit]
    
    async def get_unread_count(self, user_id: str) -> int:
        """Get unread notification count"""
        async with self.lock:
            notifications = self.notifications.get(user_id, [])
            return sum(1 for n in notifications if not n.read)
    
    async def mark_as_read(self, user_id: str, notification_id: str) -> bool:
        """Mark notification as read"""
        async with self.lock:
            notifications = self.notifications.get(user_id, [])
            for notif in notifications:
                if notif.id == notification_id:
                    notif.read = True
                    notif.read_at = datetime.now(timezone.utc)
                    return True
        return False
    
    async def delete_notification(self, user_id: str, notification_id: str) -> bool:
        """Delete notification"""
        async with self.lock:
            notifications = self.notifications.get(user_id, [])
            original_len = len(notifications)
            self.notifications[user_id] = [n for n in notifications if n.id != notification_id]
            return len(self.notifications[user_id]) < original_len
    
    async def store_preferences(self, preferences: NotificationPreferences):
        """Store user preferences"""
        async with self.lock:
            self.preferences[preferences.user_id] = preferences
    
    async def get_preferences(self, user_id: str) -> NotificationPreferences:
        """Get user preferences"""
        async with self.lock:
            return self.preferences.get(user_id, NotificationPreferences(user_id=user_id))


class EmailService:
    """Email sending service"""
    
    def __init__(self):
        self.templates: Dict[str, EmailTemplate] = self._initialize_templates()
        self.sent_emails: List[Dict[str, Any]] = []
    
    def _initialize_templates(self) -> Dict[str, EmailTemplate]:
        """Initialize email templates"""
        return {
            "debate_created": EmailTemplate(
                template_id="debate_created",
                subject="New Debate Created: {topic}",
                body_html="<p>A new debate has been created: <strong>{topic}</strong></p>",
                body_text="A new debate has been created: {topic}",
                placeholders=["topic", "url"]
            ),
            "debate_started": EmailTemplate(
                template_id="debate_started",
                subject="Debate Started: {topic}",
                body_html="<p>The debate <strong>{topic}</strong> has started!</p>",
                body_text="The debate {topic} has started!",
                placeholders=["topic", "url"]
            ),
            "debate_ended": EmailTemplate(
                template_id="debate_ended",
                subject="Debate Ended: {topic}",
                body_html="<p>The debate <strong>{topic}</strong> has ended. Winner: {winner}</p>",
                body_text="The debate {topic} has ended. Winner: {winner}",
                placeholders=["topic", "winner", "url"]
            ),
            "new_message": EmailTemplate(
                template_id="new_message",
                subject="New Message from {username}",
                body_html="<p>{username} sent: {message}</p>",
                body_text="{username} sent: {message}",
                placeholders=["username", "message", "debate_id", "url"]
            ),
            "vote_update": EmailTemplate(
                template_id="vote_update",
                subject="Vote Update: {debate_topic}",
                body_html="<p>Votes updated - For: {for_count}, Against: {against_count}</p>",
                body_text="Votes updated - For: {for_count}, Against: {against_count}",
                placeholders=["debate_topic", "for_count", "against_count", "url"]
            ),
        }
    
    async def send_email(
        self,
        to_email: str,
        template_id: str,
        data: Dict[str, Any],
        user_id: str
    ) -> bool:
        """Send email (simulated)"""
        try:
            template = self.templates.get(template_id)
            if not template:
                logger.warning(f"Email template not found: {template_id}")
                return False
            
            # Simulate email sending
            subject = template.subject
            for key, value in data.items():
                subject = subject.replace(f"{{{key}}}", str(value))
            
            self.sent_emails.append({
                "to": to_email,
                "user_id": user_id,
                "template_id": template_id,
                "subject": subject,
                "sent_at": datetime.now(timezone.utc).isoformat(),
                "data": data
            })
            
            logger.info(f"Email sent to {to_email}: {subject}")
            return True
        except Exception as e:
            logger.error(f"Error sending email: {str(e)}")
            return False


class NotificationService:
    """Main notification service"""
    
    def __init__(self):
        self.store = NotificationStore()
        self.queue = NotificationQueue()
        self.email_service = EmailService()
        self.notification_id_counter = 0
    
    def _generate_notification_id(self) -> str:
        """Generate unique notification ID"""
        self.notification_id_counter += 1
        return f"notif_{self.notification_id_counter}_{datetime.now(timezone.utc).timestamp()}"
    
    async def create_notification(
        self,
        user_id: str,
        title: str,
        message: str,
        notification_type: NotificationType,
        priority: NotificationPriority = NotificationPriority.MEDIUM,
        channels: Optional[List[NotificationChannel]] = None,
        debate_id: Optional[str] = None,
        related_user_id: Optional[str] = None,
        data: Optional[Dict[str, Any]] = None
    ) -> Notification:
        """Create and send notification"""
        
        # Get user preferences
        preferences = await self.store.get_preferences(user_id)
        
        # Check if notification type is enabled
        if notification_type not in preferences.notification_types or not preferences.notification_types[notification_type]:
            logger.info(f"Notification type {notification_type} disabled for user {user_id}")
            return None
        
        # Check if user is muted
        if debate_id and debate_id in preferences.muted_debates:
            logger.info(f"Debate {debate_id} is muted for user {user_id}")
            return None
        
        if related_user_id and related_user_id in preferences.muted_users:
            logger.info(f"User {related_user_id} is muted for user {user_id}")
            return None
        
        # Determine channels based on preferences
        if channels is None:
            channels = []
            if preferences.email_notifications:
                channels.append(NotificationChannel.EMAIL)
            if preferences.in_app_notifications:
                channels.append(NotificationChannel.IN_APP)
            if preferences.push_notifications:
                channels.append(NotificationChannel.PUSH)
        
        # Create notification
        notification = Notification(
            id=self._generate_notification_id(),
            user_id=user_id,
            title=title,
            message=message,
            notification_type=notification_type,
            priority=priority,
            channels=channels,
            debate_id=debate_id,
            related_user_id=related_user_id,
            data=data or {}
        )
        
        # Store in database
        await self.store.store_notification(notification)
        
        # Send via channels
        if NotificationChannel.EMAIL in channels and preferences.email_notifications:
            await self._send_email_notification(notification, user_id)
        
        if NotificationChannel.IN_APP in channels:
            # In-app is stored by default
            pass
        
        if NotificationChannel.PUSH in channels:
            await self._send_push_notification(notification)
        
        # Queue for async processing
        await self.queue.enqueue(notification)
        
        logger.info(f"Notification created for {user_id}: {title}")
        return notification
    
    async def _send_email_notification(self, notification: Notification, user_id: str):
        """Send email notification"""
        template_id = notification.notification_type.value
        data = notification.data.copy()
        data["title"] = notification.title
        data["message"] = notification.message
        
        # In a real system, get user email from database
        user_email = f"{user_id}@example.com"
        
        await self.email_service.send_email(
            user_email,
            template_id,
            data,
            user_id
        )
    
    async def _send_push_notification(self, notification: Notification):
        """Send push notification (placeholder)"""
        logger.info(f"Push notification would be sent to {notification.user_id}")
    
    async def get_notifications(
        self,
        user_id: str,
        limit: int = 50,
        offset: int = 0,
        unread_only: bool = False
    ) -> List[Notification]:
        """Get user notifications"""
        notifications = await self.store.get_notifications(user_id, limit, offset)
        
        if unread_only:
            notifications = [n for n in notifications if not n.read]
        
        return notifications
    
    async def mark_as_read(self, user_id: str, notification_id: str) -> bool:
        """Mark notification as read"""
        return await self.store.mark_as_read(user_id, notification_id)
    
    async def delete_notification(self, user_id: str, notification_id: str) -> bool:
        """Delete notification"""
        return await self.store.delete_notification(user_id, notification_id)
    
    async def get_unread_count(self, user_id: str) -> int:
        """Get unread notification count"""
        return await self.store.get_unread_count(user_id)
    
    async def update_preferences(self, preferences: NotificationPreferences) -> bool:
        """Update user notification preferences"""
        try:
            await self.store.store_preferences(preferences)
            logger.info(f"Preferences updated for user {preferences.user_id}")
            return True
        except Exception as e:
            logger.error(f"Error updating preferences: {str(e)}")
            return False
    
    async def get_preferences(self, user_id: str) -> NotificationPreferences:
        """Get user notification preferences"""
        return await self.store.get_preferences(user_id)
    
    async def send_digest_email(self, user_id: str) -> bool:
        """Send digest email with recent notifications"""
        try:
            preferences = await self.store.get_preferences(user_id)
            
            if not preferences.digest_emails:
                return False
            
            # Get recent notifications
            notifications = await self.store.get_notifications(user_id, limit=20)
            
            if not notifications:
                return False
            
            # Compile digest data
            digest_data = {
                "count": len(notifications),
                "notifications": [
                    {
                        "title": n.title,
                        "message": n.message,
                        "created_at": n.created_at.isoformat()
                    }
                    for n in notifications
                ],
                "frequency": preferences.digest_frequency
            }
            
            # Send digest email
            user_email = f"{user_id}@example.com"
            await self.email_service.send_email(
                user_email,
                "digest",
                digest_data,
                user_id
            )
            
            logger.info(f"Digest email sent to {user_id}")
            return True
        except Exception as e:
            logger.error(f"Error sending digest email: {str(e)}")
            return False
    
    async def get_queue_stats(self) -> Dict[str, Any]:
        """Get queue statistics"""
        return {
            "queue_size": await self.queue.get_queue_size(),
            "processed_count": len(self.queue.processed),
            "total_emails_sent": len(self.email_service.sent_emails)
        }


# Global instance
service = NotificationService()
