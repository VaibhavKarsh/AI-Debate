"""Phase 4 Component 6: Security Service"""
from typing import Dict, List, Optional
from datetime import datetime, timedelta
from pydantic import BaseModel, ConfigDict, field_serializer
import asyncio
from collections import defaultdict


class RateLimitConfig(BaseModel):
    """Rate limit configuration"""
    model_config = ConfigDict()
    
    max_requests: int = 100
    window_seconds: int = 60
    enabled: bool = True


class SecurityEvent(BaseModel):
    """Security event"""
    model_config = ConfigDict()
    
    event_type: str
    user_id: Optional[int]
    ip_address: str
    timestamp: datetime
    details: str
    
    @field_serializer('timestamp', when_used='json')
    def serialize_datetime(self, value: datetime) -> str:
        return value.isoformat()


class RateLimiter:
    """Rate limiting service"""
    
    def __init__(self, config: RateLimitConfig):
        self.config = config
        self.requests: Dict[str, List[datetime]] = defaultdict(list)
        self.lock = asyncio.Lock()
    
    async def check_rate_limit(self, user_id: str) -> bool:
        """Check if user exceeds rate limit"""
        if not self.config.enabled:
            return True
        
        async with self.lock:
            now = datetime.now()
            window_start = now - timedelta(seconds=self.config.window_seconds)
            
            # Clean old requests
            self.requests[user_id] = [
                t for t in self.requests[user_id]
                if t > window_start
            ]
            
            # Check limit
            if len(self.requests[user_id]) >= self.config.max_requests:
                return False
            
            self.requests[user_id].append(now)
            return True
    
    async def get_limit_stats(self, user_id: str) -> Dict:
        """Get rate limit stats"""
        async with self.lock:
            now = datetime.now()
            window_start = now - timedelta(seconds=self.config.window_seconds)
            
            recent = [
                t for t in self.requests[user_id]
                if t > window_start
            ]
            
            return {
                "requests": len(recent),
                "limit": self.config.max_requests,
                "remaining": max(0, self.config.max_requests - len(recent))
            }


class SecurityAudit:
    """Security audit logging"""
    
    def __init__(self):
        self.events: List[SecurityEvent] = []
        self.lock = asyncio.Lock()
    
    async def log_event(
        self,
        event_type: str,
        user_id: Optional[int],
        ip_address: str,
        details: str
    ) -> None:
        """Log security event"""
        async with self.lock:
            event = SecurityEvent(
                event_type=event_type,
                user_id=user_id,
                ip_address=ip_address,
                timestamp=datetime.now(),
                details=details
            )
            self.events.append(event)
    
    async def get_audit_log(
        self,
        user_id: Optional[int] = None,
        limit: int = 100
    ) -> List[SecurityEvent]:
        """Get audit log"""
        async with self.lock:
            events = self.events
            if user_id:
                events = [e for e in events if e.user_id == user_id]
            return events[-limit:]


class DDoSProtection:
    """DDoS protection service"""
    
    def __init__(self):
        self.ip_requests: Dict[str, List[datetime]] = defaultdict(list)
        self.blocked_ips: Dict[str, datetime] = {}
        self.threshold = 1000  # Requests per minute
        self.block_duration = 3600  # 1 hour
        self.lock = asyncio.Lock()
    
    async def check_ip(self, ip_address: str) -> bool:
        """Check if IP is blocked"""
        async with self.lock:
            if ip_address in self.blocked_ips:
                if datetime.now() < self.blocked_ips[ip_address]:
                    return False
                else:
                    del self.blocked_ips[ip_address]
            
            now = datetime.now()
            window_start = now - timedelta(minutes=1)
            
            self.ip_requests[ip_address] = [
                t for t in self.ip_requests[ip_address]
                if t > window_start
            ]
            
            if len(self.ip_requests[ip_address]) >= self.threshold:
                self.blocked_ips[ip_address] = now + timedelta(seconds=self.block_duration)
                return False
            
            self.ip_requests[ip_address].append(now)
            return True
    
    async def is_ip_blocked(self, ip_address: str) -> bool:
        """Check if IP is blocked"""
        async with self.lock:
            if ip_address not in self.blocked_ips:
                return False
            if datetime.now() >= self.blocked_ips[ip_address]:
                del self.blocked_ips[ip_address]
                return False
            return True


class SecurityService:
    """Main security service"""
    
    def __init__(self):
        self.rate_limiter = RateLimiter(RateLimitConfig())
        self.audit = SecurityAudit()
        self.ddos_protection = DDoSProtection()
    
    async def check_security(
        self,
        user_id: Optional[int],
        ip_address: str,
        action: str
    ) -> tuple[bool, Optional[str]]:
        """Check all security measures"""
        # Check IP reputation
        if await self.ddos_protection.is_ip_blocked(ip_address):
            await self.audit.log_event("blocked_ip", user_id, ip_address, "IP blocked")
            return False, "IP blocked due to DDoS"
        
        # Check rate limit
        if user_id:
            if not await self.rate_limiter.check_rate_limit(str(user_id)):
                await self.audit.log_event("rate_limit", user_id, ip_address, "Rate limit exceeded")
                return False, "Rate limit exceeded"
        
        # Check DDoS
        if not await self.ddos_protection.check_ip(ip_address):
            await self.audit.log_event("ddos_suspected", user_id, ip_address, "DDoS detected")
            return False, "Suspicious activity detected"
        
        return True, None
    
    async def get_security_report(self) -> Dict:
        """Get security report"""
        return {
            "total_events": len(self.audit.events),
            "blocked_ips": len(self.ddos_protection.blocked_ips),
            "recent_events": len([e for e in self.audit.events if e.timestamp > datetime.now() - timedelta(hours=1)])
        }
