"""Phase 4 Component 6: Security Tests"""
import pytest
from backend.services.security_service import (
    SecurityService, RateLimiter, RateLimitConfig, 
    SecurityAudit, DDoSProtection
)


class TestRateLimiter:
    """Test rate limiter"""
    
    @pytest.fixture
    def limiter(self):
        config = RateLimitConfig(max_requests=5, window_seconds=60)
        return RateLimiter(config)
    
    @pytest.mark.asyncio
    async def test_within_limit(self, limiter):
        for i in range(5):
            result = await limiter.check_rate_limit("user1")
            assert result
    
    @pytest.mark.asyncio
    async def test_exceed_limit(self, limiter):
        for i in range(5):
            await limiter.check_rate_limit("user1")
        
        result = await limiter.check_rate_limit("user1")
        assert not result
    
    @pytest.mark.asyncio
    async def test_get_limit_stats(self, limiter):
        for i in range(3):
            await limiter.check_rate_limit("user1")
        
        stats = await limiter.get_limit_stats("user1")
        assert stats["requests"] == 3
        assert stats["remaining"] == 2


class TestSecurityAudit:
    """Test security audit"""
    
    @pytest.fixture
    def audit(self):
        return SecurityAudit()
    
    @pytest.mark.asyncio
    async def test_log_event(self, audit):
        await audit.log_event("login", 1, "192.168.1.1", "User login")
        
        log = await audit.get_audit_log()
        assert len(log) == 1
        assert log[0].event_type == "login"
    
    @pytest.mark.asyncio
    async def test_get_audit_log_filtered(self, audit):
        await audit.log_event("login", 1, "192.168.1.1", "User 1 login")
        await audit.log_event("login", 2, "192.168.1.2", "User 2 login")
        
        log = await audit.get_audit_log(user_id=1)
        assert len(log) == 1
        assert log[0].user_id == 1


class TestDDoSProtection:
    """Test DDoS protection"""
    
    @pytest.fixture
    def ddos(self):
        return DDoSProtection()
    
    @pytest.mark.asyncio
    async def test_check_ip(self, ddos):
        result = await ddos.check_ip("192.168.1.1")
        assert result
    
    @pytest.mark.asyncio
    async def test_is_ip_blocked(self, ddos):
        result = await ddos.is_ip_blocked("192.168.1.1")
        assert not result


class TestSecurityService:
    """Test security service"""
    
    @pytest.fixture
    def service(self):
        return SecurityService()
    
    @pytest.mark.asyncio
    async def test_check_security_success(self, service):
        passed, msg = await service.check_security(1, "192.168.1.1", "login")
        assert passed
        assert msg is None
    
    @pytest.mark.asyncio
    async def test_check_security_rate_limit(self, service):
        config = RateLimitConfig(max_requests=2, window_seconds=60)
        service.rate_limiter = RateLimiter(config)
        
        await service.rate_limiter.check_rate_limit("1")
        await service.rate_limiter.check_rate_limit("1")
        
        passed, msg = await service.check_security(1, "192.168.1.1", "login")
        assert not passed
        assert msg == "Rate limit exceeded"
    
    @pytest.mark.asyncio
    async def test_get_security_report(self, service):
        await service.check_security(1, "192.168.1.1", "login")
        
        report = await service.get_security_report()
        assert "total_events" in report
        assert "blocked_ips" in report


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
