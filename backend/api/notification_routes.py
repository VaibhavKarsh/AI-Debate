"""
Notification API Routes
Notification management endpoints.
"""

import logging
from fastapi import APIRouter, HTTPException, Query, Depends
from pydantic import BaseModel
from typing import List

from services.notification_service import (
    service, Notification, NotificationType, NotificationPriority, 
    NotificationChannel, NotificationPreferences
)
from api.auth_routes import get_current_user

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/notifications", tags=["Notifications"])


class NotificationCreate(BaseModel):
    """Create notification request"""
    user_id: str
    title: str
    message: str
    notification_type: str
    priority: str = "medium"
    channels: List[str] = None
    debate_id: str = None
    related_user_id: str = None
    data: dict = None


class NotificationResponse(BaseModel):
    """Notification response"""
    id: str
    user_id: str
    title: str
    message: str
    notification_type: str
    priority: str
    read: bool
    created_at: str


@router.post("/create")
async def create_notification(
    request: NotificationCreate,
    current_user = Depends(get_current_user)
):
    """Create a new notification"""
    try:
        notification = await service.create_notification(
            user_id=request.user_id,
            title=request.title,
            message=request.message,
            notification_type=NotificationType(request.notification_type),
            priority=NotificationPriority(request.priority),
            channels=[NotificationChannel(c) for c in request.channels] if request.channels else None,
            debate_id=request.debate_id,
            related_user_id=request.related_user_id,
            data=request.data
        )
        
        return {
            "status": "success",
            "notification_id": notification.id,
            "message": "Notification created"
        }
    except Exception as e:
        logger.error(f"Error creating notification: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/list")
async def get_notifications(
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    unread_only: bool = Query(False),
    current_user = Depends(get_current_user)
):
    """Get user's notifications"""
    try:
        notifications = await service.get_notifications(
            current_user["user_id"],
            limit=limit,
            offset=offset,
            unread_only=unread_only
        )
        
        return {
            "status": "success",
            "notifications": [
                {
                    "id": n.id,
                    "title": n.title,
                    "message": n.message,
                    "type": n.notification_type.value,
                    "read": n.read,
                    "created_at": n.created_at.isoformat(),
                    "priority": n.priority.value
                }
                for n in notifications
            ],
            "count": len(notifications)
        }
    except Exception as e:
        logger.error(f"Error getting notifications: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/{notification_id}/read")
async def mark_as_read(
    notification_id: str,
    current_user = Depends(get_current_user)
):
    """Mark notification as read"""
    try:
        success = await service.mark_as_read(current_user["user_id"], notification_id)
        
        if not success:
            raise HTTPException(status_code=404, detail="Notification not found")
        
        return {"status": "success", "message": "Notification marked as read"}
    except Exception as e:
        logger.error(f"Error marking notification as read: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.delete("/{notification_id}")
async def delete_notification(
    notification_id: str,
    current_user = Depends(get_current_user)
):
    """Delete notification"""
    try:
        success = await service.delete_notification(current_user["user_id"], notification_id)
        
        if not success:
            raise HTTPException(status_code=404, detail="Notification not found")
        
        return {"status": "success", "message": "Notification deleted"}
    except Exception as e:
        logger.error(f"Error deleting notification: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/unread/count")
async def get_unread_count(
    current_user = Depends(get_current_user)
):
    """Get unread notification count"""
    try:
        count = await service.get_unread_count(current_user["user_id"])
        
        return {
            "status": "success",
            "unread_count": count
        }
    except Exception as e:
        logger.error(f"Error getting unread count: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/preferences")
async def get_preferences(
    current_user = Depends(get_current_user)
):
    """Get notification preferences"""
    try:
        preferences = await service.get_preferences(current_user["user_id"])
        
        return {
            "status": "success",
            "preferences": {
                "email_notifications": preferences.email_notifications,
                "in_app_notifications": preferences.in_app_notifications,
                "push_notifications": preferences.push_notifications,
                "digest_emails": preferences.digest_emails,
                "digest_frequency": preferences.digest_frequency,
                "quiet_hours_enabled": preferences.quiet_hours_enabled,
                "quiet_hours_start": preferences.quiet_hours_start,
                "quiet_hours_end": preferences.quiet_hours_end,
                "muted_debates": preferences.muted_debates,
                "muted_users": preferences.muted_users,
            }
        }
    except Exception as e:
        logger.error(f"Error getting preferences: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.put("/preferences")
async def update_preferences(
    preferences: dict,
    current_user = Depends(get_current_user)
):
    """Update notification preferences"""
    try:
        prefs = NotificationPreferences(
            user_id=current_user["user_id"],
            email_notifications=preferences.get("email_notifications", True),
            in_app_notifications=preferences.get("in_app_notifications", True),
            push_notifications=preferences.get("push_notifications", False),
            digest_emails=preferences.get("digest_emails", True),
            digest_frequency=preferences.get("digest_frequency", "daily"),
            quiet_hours_enabled=preferences.get("quiet_hours_enabled", False),
            quiet_hours_start=preferences.get("quiet_hours_start", "22:00"),
            quiet_hours_end=preferences.get("quiet_hours_end", "08:00"),
            muted_debates=preferences.get("muted_debates", []),
            muted_users=preferences.get("muted_users", []),
        )
        
        success = await service.update_preferences(prefs)
        
        if not success:
            raise HTTPException(status_code=500, detail="Failed to update preferences")
        
        return {"status": "success", "message": "Preferences updated"}
    except Exception as e:
        logger.error(f"Error updating preferences: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/digest")
async def send_digest(
    current_user = Depends(get_current_user)
):
    """Send digest email"""
    try:
        success = await service.send_digest_email(current_user["user_id"])
        
        if not success:
            return {"status": "info", "message": "No notifications to digest"}
        
        return {"status": "success", "message": "Digest email sent"}
    except Exception as e:
        logger.error(f"Error sending digest: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/stats")
async def get_stats(
    current_user = Depends(get_current_user)
):
    """Get notification queue statistics"""
    try:
        stats = await service.get_queue_stats()
        
        return {
            "status": "success",
            "stats": stats
        }
    except Exception as e:
        logger.error(f"Error getting stats: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))
