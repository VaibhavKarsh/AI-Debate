"""Phase 4 Component 5: Moderation Service"""
from enum import Enum
from typing import List, Optional, Dict
from pydantic import BaseModel, Field, ConfigDict, field_serializer
from datetime import datetime
import asyncio


class ViolationType(str, Enum):
    """Content violation types"""
    HATE_SPEECH = "hate_speech"
    SPAM = "spam"
    MISINFORMATION = "misinformation"
    HARASSMENT = "harassment"
    ADULT_CONTENT = "adult_content"
    VIOLENCE = "violence"
    PROFANITY = "profanity"


class FlagStatus(str, Enum):
    """Flag status"""
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    ESCALATED = "escalated"


class ContentFlag(BaseModel):
    """Flagged content"""
    model_config = ConfigDict()
    
    id: int
    content_id: int
    content_type: str
    violation_type: ViolationType
    reporter_id: int
    reason: str
    status: FlagStatus = FlagStatus.PENDING
    created_at: datetime = Field(default_factory=datetime.now)
    reviewed_at: Optional[datetime] = None
    reviewer_id: Optional[int] = None
    
    @field_serializer('created_at', 'reviewed_at', when_used='json')
    def serialize_datetime(self, value: Optional[datetime]) -> Optional[str]:
        return value.isoformat() if value else None


class ModerationDecision(BaseModel):
    """Moderation decision"""
    model_config = ConfigDict()
    
    flag_id: int
    decision: FlagStatus
    reason: str
    reviewer_id: int
    created_at: datetime = Field(default_factory=datetime.now)
    
    @field_serializer('created_at', when_used='json')
    def serialize_datetime(self, value: datetime) -> str:
        return value.isoformat()


class WordFilter:
    """Word filter"""
    
    def __init__(self):
        self.banned_words = {
            "hate": ViolationType.HATE_SPEECH,
            "spam": ViolationType.SPAM,
            "violence": ViolationType.VIOLENCE,
        }
    
    def check(self, text: str) -> Optional[ViolationType]:
        """Check if text contains banned words"""
        text_lower = text.lower()
        for word, violation in self.banned_words.items():
            if word in text_lower:
                return violation
        return None


class ModerationService:
    """Content moderation service"""
    
    def __init__(self):
        self.flags: Dict[int, ContentFlag] = {}
        self.decisions: Dict[int, ModerationDecision] = {}
        self.word_filter = WordFilter()
        self.flag_counter = 0
        self.decision_counter = 0
        self.lock = asyncio.Lock()
    
    async def flag_content(
        self,
        content_id: int,
        content_type: str,
        violation_type: ViolationType,
        reporter_id: int,
        reason: str
    ) -> ContentFlag:
        """Flag content for review"""
        async with self.lock:
            self.flag_counter += 1
            flag = ContentFlag(
                id=self.flag_counter,
                content_id=content_id,
                content_type=content_type,
                violation_type=violation_type,
                reporter_id=reporter_id,
                reason=reason
            )
            self.flags[self.flag_counter] = flag
            return flag
    
    async def auto_detect_violations(self, text: str) -> Optional[ViolationType]:
        """Auto-detect content violations"""
        violation = self.word_filter.check(text)
        return violation
    
    async def flag_if_violation(
        self,
        content_id: int,
        content_type: str,
        text: str,
        reporter_id: int
    ) -> Optional[ContentFlag]:
        """Flag content if violation detected"""
        violation = await self.auto_detect_violations(text)
        if violation:
            return await self.flag_content(
                content_id,
                content_type,
                violation,
                reporter_id,
                f"Auto-detected: {violation.value}"
            )
        return None
    
    async def review_flag(
        self,
        flag_id: int,
        decision: FlagStatus,
        reason: str,
        reviewer_id: int
    ) -> ModerationDecision:
        """Review and decide on flagged content"""
        async with self.lock:
            if flag_id not in self.flags:
                raise ValueError(f"Flag {flag_id} not found")
            
            flag = self.flags[flag_id]
            flag.status = decision
            flag.reviewed_at = datetime.now()
            flag.reviewer_id = reviewer_id
            
            self.decision_counter += 1
            decision_obj = ModerationDecision(
                flag_id=flag_id,
                decision=decision,
                reason=reason,
                reviewer_id=reviewer_id
            )
            self.decisions[self.decision_counter] = decision_obj
            
            return decision_obj
    
    async def get_pending_flags(self, limit: int = 20) -> List[ContentFlag]:
        """Get pending flags"""
        async with self.lock:
            pending = [
                f for f in self.flags.values()
                if f.status == FlagStatus.PENDING
            ]
            return pending[:limit]
    
    async def get_flag_stats(self) -> Dict:
        """Get moderation statistics"""
        async with self.lock:
            total = len(self.flags)
            pending = sum(1 for f in self.flags.values() if f.status == FlagStatus.PENDING)
            approved = sum(1 for f in self.flags.values() if f.status == FlagStatus.APPROVED)
            rejected = sum(1 for f in self.flags.values() if f.status == FlagStatus.REJECTED)
            escalated = sum(1 for f in self.flags.values() if f.status == FlagStatus.ESCALATED)
            
            return {
                "total_flags": total,
                "pending": pending,
                "approved": approved,
                "rejected": rejected,
                "escalated": escalated
            }


class ApprovalWorkflow:
    """Content approval workflow"""
    
    def __init__(self, service: ModerationService):
        self.service = service
        self.approvers: Dict[int, int] = {}  # user_id -> approval_count
    
    async def add_approver(self, user_id: int) -> bool:
        """Add content approver"""
        self.approvers[user_id] = 0
        return True
    
    async def get_approver_stats(self, user_id: int) -> Dict:
        """Get approver statistics"""
        return {
            "approvals": self.approvers.get(user_id, 0),
            "pending": len(await self.service.get_pending_flags())
        }


class UserBanManager:
    """User ban management"""
    
    def __init__(self):
        self.banned_users: Dict[int, str] = {}  # user_id -> reason
        self.lock = asyncio.Lock()
    
    async def ban_user(self, user_id: int, reason: str) -> bool:
        """Ban user"""
        async with self.lock:
            self.banned_users[user_id] = reason
        return True
    
    async def unban_user(self, user_id: int) -> bool:
        """Unban user"""
        async with self.lock:
            if user_id in self.banned_users:
                del self.banned_users[user_id]
                return True
        return False
    
    async def is_banned(self, user_id: int) -> bool:
        """Check if user is banned"""
        async with self.lock:
            return user_id in self.banned_users
