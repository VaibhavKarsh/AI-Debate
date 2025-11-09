"""Phase 4 Component 3: Cache Tests"""
import pytest
import asyncio
from backend.services.cache_service import CacheService, CacheEntry, CacheDecorator, PerformanceMonitor


class TestCacheEntry:
    """Test cache entry"""
    def test_create_entry(self):
        entry = CacheEntry("value", ttl=60)
        assert entry.value == "value"
        assert entry.ttl == 60
        assert not entry.is_expired()
    
    def test_entry_expiration(self):
        import time
        entry = CacheEntry("value", ttl=0.001)
        time.sleep(0.01)
        assert entry.is_expired()


class TestCacheService:
    """Test cache service"""
    
    @pytest.fixture
    def cache(self):
        return CacheService()
    
    @pytest.mark.asyncio
    async def test_set_get(self, cache):
        await cache.set("key1", "value1")
        result = await cache.get("key1")
        assert result == "value1"
    
    @pytest.mark.asyncio
    async def test_miss(self, cache):
        result = await cache.get("nonexistent")
        assert result is None
    
    @pytest.mark.asyncio
    async def test_delete(self, cache):
        await cache.set("key1", "value1")
        success = await cache.delete("key1")
        assert success
        result = await cache.get("key1")
        assert result is None
    
    @pytest.mark.asyncio
    async def test_stats(self, cache):
        await cache.set("key1", "value1")
        await cache.get("key1")
        await cache.get("key1")
        await cache.get("nonexistent")
        
        stats = await cache.get_stats()
        assert stats["hits"] == 2
        assert stats["misses"] == 1
        assert stats["sets"] == 1


class TestCacheDecorator:
    """Test cache decorator"""
    
    @pytest.fixture
    def cache(self):
        return CacheService()
    
    @pytest.mark.asyncio
    async def test_decorated_function(self, cache):
        call_count = 0
        
        @CacheDecorator(cache, ttl=60)
        async def get_value(x):
            nonlocal call_count
            call_count += 1
            return x * 2
        
        result1 = await get_value(5)
        result2 = await get_value(5)
        
        assert result1 == 10
        assert result2 == 10
        assert call_count == 1  # Called only once due to cache


class TestPerformanceMonitor:
    """Test performance monitor"""
    
    def test_record_metric(self):
        monitor = PerformanceMonitor()
        monitor.record("query", 10.5)
        monitor.record("query", 12.3)
        monitor.record("query", 11.2)
        
        stats = monitor.get_stats("query")
        assert stats["count"] == 3
        assert stats["min"] == 10.5
        assert stats["max"] == 12.3


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
