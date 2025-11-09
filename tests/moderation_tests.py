"""Phase 4 Component 5: Moderation Tests"""
import pytest
from backend.services.moderation_service import (
    ModerationService, ViolationType, FlagStatus, 
    ApprovalWorkflow, UserBanManager
)


class TestModerationService:
    """Test moderation service"""
    
    @pytest.fixture
    def service(self):
        return ModerationService()
    
    @pytest.mark.asyncio
    async def test_flag_content(self, service):
        flag = await service.flag_content(
            content_id=1,
            content_type="message",
            violation_type=ViolationType.HATE_SPEECH,
            reporter_id=1,
            reason="Contains hate speech"
        )
        assert flag.id == 1
        assert flag.status == FlagStatus.PENDING
    
    @pytest.mark.asyncio
    async def test_auto_detect_violation(self, service):
        violation = await service.auto_detect_violations("This is hate content")
        assert violation == ViolationType.HATE_SPEECH
    
    @pytest.mark.asyncio
    async def test_auto_detect_no_violation(self, service):
        violation = await service.auto_detect_violations("This is normal content")
        assert violation is None
    
    @pytest.mark.asyncio
    async def test_flag_if_violation(self, service):
        flag = await service.flag_if_violation(
            content_id=1,
            content_type="message",
            text="This is spam content",
            reporter_id=1
        )
        assert flag is not None
        assert flag.violation_type == ViolationType.SPAM
    
    @pytest.mark.asyncio
    async def test_review_flag(self, service):
        flag = await service.flag_content(
            content_id=1,
            content_type="message",
            violation_type=ViolationType.HATE_SPEECH,
            reporter_id=1,
            reason="Hate speech"
        )
        
        decision = await service.review_flag(
            flag_id=flag.id,
            decision=FlagStatus.APPROVED,
            reason="Confirmed violation",
            reviewer_id=2
        )
        
        assert decision.decision == FlagStatus.APPROVED
        assert decision.reviewer_id == 2
    
    @pytest.mark.asyncio
    async def test_get_pending_flags(self, service):
        await service.flag_content(1, "message", ViolationType.HATE_SPEECH, 1, "test")
        await service.flag_content(2, "message", ViolationType.SPAM, 1, "test")
        
        pending = await service.get_pending_flags()
        assert len(pending) == 2
    
    @pytest.mark.asyncio
    async def test_get_flag_stats(self, service):
        await service.flag_content(1, "message", ViolationType.HATE_SPEECH, 1, "test")
        flag = await service.flag_content(2, "message", ViolationType.SPAM, 1, "test")
        
        await service.review_flag(
            flag.id,
            FlagStatus.APPROVED,
            "Confirmed",
            2
        )
        
        stats = await service.get_flag_stats()
        assert stats["total_flags"] == 2
        assert stats["pending"] == 1
        assert stats["approved"] == 1


class TestApprovalWorkflow:
    """Test approval workflow"""
    
    @pytest.fixture
    def service(self):
        return ModerationService()
    
    @pytest.fixture
    def workflow(self, service):
        return ApprovalWorkflow(service)
    
    @pytest.mark.asyncio
    async def test_add_approver(self, workflow):
        success = await workflow.add_approver(1)
        assert success
    
    @pytest.mark.asyncio
    async def test_get_approver_stats(self, workflow):
        await workflow.add_approver(1)
        stats = await workflow.get_approver_stats(1)
        assert "approvals" in stats
        assert "pending" in stats


class TestUserBanManager:
    """Test user ban manager"""
    
    @pytest.fixture
    def manager(self):
        return UserBanManager()
    
    @pytest.mark.asyncio
    async def test_ban_user(self, manager):
        success = await manager.ban_user(1, "Violation")
        assert success
        banned = await manager.is_banned(1)
        assert banned
    
    @pytest.mark.asyncio
    async def test_unban_user(self, manager):
        await manager.ban_user(1, "Violation")
        success = await manager.unban_user(1)
        assert success
        banned = await manager.is_banned(1)
        assert not banned


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
