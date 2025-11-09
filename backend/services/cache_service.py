"""
Phase 4 Component 3: Caching & Performance Service
Redis-compatible in-memory caching with decorators.
"""

import asyncio
import logging
from datetime import datetime, timedelta, timezone
from typing import Any, Callable, Dict, Optional
from functools import wraps
import json

logger = logging.getLogger(__name__)


class CacheEntry:
    """Cache entry with TTL"""
    def __init__(self, value: Any, ttl: Optional[int] = None):
        self.value = value
        self.created_at = datetime.now(timezone.utc)
        self.ttl = ttl
        self.hits = 0
    
    def is_expired(self) -> bool:
        """Check if entry is expired"""
        if self.ttl is None:
            return False
        elapsed = (datetime.now(timezone.utc) - self.created_at).total_seconds()
        return elapsed > self.ttl
    
    def access(self):
        """Record access hit"""
        self.hits += 1


class CacheService:
    """In-memory cache service"""
    
    def __init__(self):
        self.cache: Dict[str, CacheEntry] = {}
        self.lock = asyncio.Lock()
        self.stats = {
            "hits": 0,
            "misses": 0,
            "sets": 0,
            "deletes": 0,
            "expires": 0
        }
    
    async def set(self, key: str, value: Any, ttl: Optional[int] = None):
        """Set cache value"""
        async with self.lock:
            self.cache[key] = CacheEntry(value, ttl)
            self.stats["sets"] += 1
            logger.debug(f"Cache SET: {key} (ttl={ttl}s)")
    
    async def get(self, key: str) -> Optional[Any]:
        """Get cache value"""
        async with self.lock:
            if key not in self.cache:
                self.stats["misses"] += 1
                return None
            
            entry = self.cache[key]
            if entry.is_expired():
                del self.cache[key]
                self.stats["expires"] += 1
                return None
            
            entry.access()
            self.stats["hits"] += 1
            logger.debug(f"Cache HIT: {key}")
            return entry.value
    
    async def delete(self, key: str) -> bool:
        """Delete cache value"""
        async with self.lock:
            if key in self.cache:
                del self.cache[key]
                self.stats["deletes"] += 1
                return True
        return False
    
    async def clear(self):
        """Clear all cache"""
        async with self.lock:
            self.cache.clear()
    
    async def get_stats(self) -> Dict[str, Any]:
        """Get cache statistics"""
        async with self.lock:
            hit_rate = 0
            total = self.stats["hits"] + self.stats["misses"]
            if total > 0:
                hit_rate = (self.stats["hits"] / total) * 100
            
            return {
                **self.stats,
                "cache_size": len(self.cache),
                "hit_rate": f"{hit_rate:.2f}%",
                "total_requests": total
            }
    
    async def get_size(self) -> int:
        """Get cache size"""
        async with self.lock:
            return len(self.cache)


class CacheDecorator:
    """Cache decorator for functions"""
    
    def __init__(self, cache_service: CacheService, ttl: int = 300):
        self.cache_service = cache_service
        self.ttl = ttl
    
    def __call__(self, func: Callable):
        @wraps(func)
        async def wrapper(*args, **kwargs):
            # Generate cache key
            key_parts = [func.__name__]
            key_parts.extend(str(arg) for arg in args)
            key_parts.extend(f"{k}={v}" for k, v in kwargs.items())
            cache_key = ":".join(key_parts)
            
            # Try to get from cache
            cached = await self.cache_service.get(cache_key)
            if cached is not None:
                return cached
            
            # Call function
            result = await func(*args, **kwargs)
            
            # Store in cache
            await self.cache_service.set(cache_key, result, self.ttl)
            
            return result
        
        return wrapper


class QueryOptimizer:
    """Query optimization helper"""
    
    @staticmethod
    def get_efficient_query(
        base_query: str,
        filters: Optional[Dict[str, Any]] = None,
        limit: int = 50,
        offset: int = 0
    ) -> str:
        """Build efficient query with caching hint"""
        query = base_query
        
        if filters:
            where_parts = []
            for key, value in filters.items():
                where_parts.append(f"{key} = '{value}'")
            if where_parts:
                query += " WHERE " + " AND ".join(where_parts)
        
        query += f" LIMIT {limit} OFFSET {offset}"
        return query


# Global cache service instance
cache_service = CacheService()


def cache(ttl: int = 300):
    """Cache decorator"""
    decorator = CacheDecorator(cache_service, ttl)
    return decorator


class PerformanceMonitor:
    """Monitor performance metrics"""
    
    def __init__(self):
        self.metrics: Dict[str, list] = {}
    
    def record(self, name: str, duration_ms: float):
        """Record performance metric"""
        if name not in self.metrics:
            self.metrics[name] = []
        self.metrics[name].append(duration_ms)
    
    def get_stats(self, name: str) -> Dict[str, float]:
        """Get stats for metric"""
        if name not in self.metrics or not self.metrics[name]:
            return {}
        
        values = self.metrics[name]
        return {
            "count": len(values),
            "min": min(values),
            "max": max(values),
            "avg": sum(values) / len(values),
            "total": sum(values)
        }


monitor = PerformanceMonitor()
