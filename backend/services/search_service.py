"""Phase 4 Component 4: Search Service"""
from datetime import datetime
from enum import Enum
from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field, ConfigDict, field_serializer
import asyncio
from dataclasses import dataclass
import re


class SearchType(str, Enum):
    """Search types"""
    DEBATE = "debate"
    USER = "user"
    MESSAGE = "message"
    TOPIC = "topic"


class SearchFilter(BaseModel):
    """Search filter"""
    model_config = ConfigDict()
    
    type: Optional[SearchType] = None
    date_from: Optional[datetime] = None
    date_to: Optional[datetime] = None
    user_id: Optional[int] = None
    category: Optional[str] = None
    sort_by: str = "relevance"
    limit: int = 20
    offset: int = 0
    
    @field_serializer('date_from', 'date_to', when_used='json')
    def serialize_datetime(self, value: Optional[datetime]) -> Optional[str]:
        return value.isoformat() if value else None


class SearchResult(BaseModel):
    """Search result"""
    model_config = ConfigDict()
    
    id: int
    type: SearchType
    title: str
    snippet: str
    score: float
    created_at: datetime
    author_id: Optional[int] = None
    url: str
    
    @field_serializer('created_at', when_used='json')
    def serialize_datetime(self, value: datetime) -> str:
        return value.isoformat()


class SearchStats(BaseModel):
    """Search statistics"""
    total_searches: int = 0
    total_results: int = 0
    avg_response_time: float = 0.0
    popular_queries: List[str] = Field(default_factory=list)


@dataclass
class SearchIndex:
    """In-memory search index"""
    docs: Dict[int, Dict[str, Any]]
    query_history: List[str]
    
    def __init__(self):
        self.docs = {}
        self.query_history = []


class SearchService:
    """Full-text search service"""
    
    def __init__(self):
        self.index = SearchIndex()
        self.stats = SearchStats()
        self.lock = asyncio.Lock()
    
    async def index_document(
        self,
        doc_id: int,
        title: str,
        content: str,
        doc_type: SearchType,
        author_id: int,
        created_at: datetime,
        url: str
    ) -> bool:
        """Index a document"""
        async with self.lock:
            self.index.docs[doc_id] = {
                "title": title,
                "content": content,
                "type": doc_type,
                "author_id": author_id,
                "created_at": created_at,
                "url": url,
                "tokens": self._tokenize(f"{title} {content}")
            }
        return True
    
    async def search(
        self,
        query: str,
        filters: Optional[SearchFilter] = None
    ) -> List[SearchResult]:
        """Search documents"""
        async with self.lock:
            self.index.query_history.append(query)
            self.stats.total_searches += 1
            
            if not filters:
                filters = SearchFilter()
            
            tokens = self._tokenize(query)
            results = []
            
            for doc_id, doc in self.index.docs.items():
                # Type filter
                if filters.type and doc["type"] != filters.type:
                    continue
                
                # User filter
                if filters.user_id and doc["author_id"] != filters.user_id:
                    continue
                
                # Category filter
                if filters.category and filters.category not in doc.get("category", ""):
                    continue
                
                # Date filter
                if filters.date_from and doc["created_at"] < filters.date_from:
                    continue
                if filters.date_to and doc["created_at"] > filters.date_to:
                    continue
                
                # Score relevance
                score = self._calculate_score(tokens, doc["tokens"])
                if score > 0:
                    snippet = self._generate_snippet(doc["content"], query)
                    results.append(SearchResult(
                        id=doc_id,
                        type=doc["type"],
                        title=doc["title"],
                        snippet=snippet,
                        score=score,
                        created_at=doc["created_at"],
                        author_id=doc["author_id"],
                        url=doc["url"]
                    ))
            
            # Sort by score
            if filters.sort_by == "relevance":
                results.sort(key=lambda r: r.score, reverse=True)
            elif filters.sort_by == "recent":
                results.sort(key=lambda r: r.created_at, reverse=True)
            
            # Paginate
            results = results[filters.offset:filters.offset + filters.limit]
            self.stats.total_results += len(results)
            
            return results
    
    async def delete_document(self, doc_id: int) -> bool:
        """Delete document from index"""
        async with self.lock:
            if doc_id in self.index.docs:
                del self.index.docs[doc_id]
                return True
        return False
    
    async def clear_index(self) -> bool:
        """Clear entire index"""
        async with self.lock:
            self.index.docs.clear()
            self.index.query_history.clear()
        return True
    
    async def get_popular_queries(self, limit: int = 10) -> List[str]:
        """Get popular queries"""
        async with self.lock:
            from collections import Counter
            counter = Counter(self.index.query_history)
            return [q for q, _ in counter.most_common(limit)]
    
    async def get_stats(self) -> SearchStats:
        """Get search statistics"""
        async with self.lock:
            self.stats.popular_queries = await self.get_popular_queries()
            if self.stats.total_searches > 0:
                self.stats.avg_response_time = 0.01  # Mock
        return self.stats
    
    def _tokenize(self, text: str) -> List[str]:
        """Tokenize text"""
        text = text.lower()
        tokens = re.findall(r'\w+', text)
        return tokens
    
    def _calculate_score(self, query_tokens: List[str], doc_tokens: List[str]) -> float:
        """Calculate relevance score"""
        matches = sum(1 for t in query_tokens if t in doc_tokens)
        if not query_tokens:
            return 0.0
        return matches / len(query_tokens)
    
    def _generate_snippet(self, content: str, query: str) -> str:
        """Generate search snippet"""
        words = content.split()
        snippet = " ".join(words[:20])
        if len(content.split()) > 20:
            snippet += "..."
        return snippet


class FacetedSearch:
    """Faceted search support"""
    
    def __init__(self, service: SearchService):
        self.service = service
    
    async def get_facets(self, query: str) -> Dict[str, List[str]]:
        """Get search facets"""
        results = await self.service.search(query)
        
        facets = {
            "types": list(set(r.type.value for r in results)),
            "authors": list(set(str(r.author_id) for r in results if r.author_id)),
        }
        
        return facets


class SearchAnalytics:
    """Search analytics"""
    
    def __init__(self, service: SearchService):
        self.service = service
        self.click_tracking = {}
    
    async def track_click(self, result_id: int) -> None:
        """Track result click"""
        self.click_tracking[result_id] = self.click_tracking.get(result_id, 0) + 1
    
    async def get_popular_results(self, limit: int = 10) -> Dict[int, int]:
        """Get popular results"""
        return dict(sorted(
            self.click_tracking.items(),
            key=lambda x: x[1],
            reverse=True
        )[:limit])
