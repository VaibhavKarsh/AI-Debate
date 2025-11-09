"""Phase 4 Component 4: Search Tests"""
import pytest
from datetime import datetime, timedelta
from backend.services.search_service import (
    SearchService, SearchFilter, SearchType, FacetedSearch, SearchAnalytics
)


class TestSearchService:
    """Test search service"""
    
    @pytest.fixture
    def service(self):
        return SearchService()
    
    @pytest.mark.asyncio
    async def test_index_document(self, service):
        success = await service.index_document(
            doc_id=1,
            title="Test Debate",
            content="This is a test debate about AI",
            doc_type=SearchType.DEBATE,
            author_id=1,
            created_at=datetime.now(),
            url="/debates/1"
        )
        assert success
    
    @pytest.mark.asyncio
    async def test_search_basic(self, service):
        await service.index_document(
            doc_id=1,
            title="AI Ethics",
            content="Debate about artificial intelligence ethics",
            doc_type=SearchType.DEBATE,
            author_id=1,
            created_at=datetime.now(),
            url="/debates/1"
        )
        
        results = await service.search("AI")
        assert len(results) == 1
        assert results[0].title == "AI Ethics"
    
    @pytest.mark.asyncio
    async def test_search_no_results(self, service):
        results = await service.search("nonexistent")
        assert len(results) == 0
    
    @pytest.mark.asyncio
    async def test_search_with_filters(self, service):
        now = datetime.now()
        
        await service.index_document(
            doc_id=1,
            title="Recent Debate",
            content="A recent debate",
            doc_type=SearchType.DEBATE,
            author_id=1,
            created_at=now,
            url="/debates/1"
        )
        
        await service.index_document(
            doc_id=2,
            title="User Message",
            content="A message from user",
            doc_type=SearchType.MESSAGE,
            author_id=2,
            created_at=now - timedelta(days=1),
            url="/messages/2"
        )
        
        # Filter by type
        results = await service.search(
            "a",
            SearchFilter(type=SearchType.DEBATE)
        )
        assert all(r.type == SearchType.DEBATE for r in results)
    
    @pytest.mark.asyncio
    async def test_delete_document(self, service):
        await service.index_document(
            doc_id=1,
            title="Test",
            content="Test content",
            doc_type=SearchType.DEBATE,
            author_id=1,
            created_at=datetime.now(),
            url="/debates/1"
        )
        
        success = await service.delete_document(1)
        assert success
        
        results = await service.search("test")
        assert len(results) == 0
    
    @pytest.mark.asyncio
    async def test_popular_queries(self, service):
        await service.search("AI")
        await service.search("AI")
        await service.search("ethics")
        
        popular = await service.get_popular_queries(limit=1)
        assert popular[0] == "AI"
    
    @pytest.mark.asyncio
    async def test_stats(self, service):
        await service.search("test")
        await service.search("test")
        
        stats = await service.get_stats()
        assert stats.total_searches == 2


class TestFacetedSearch:
    """Test faceted search"""
    
    @pytest.fixture
    def service(self):
        return SearchService()
    
    @pytest.fixture
    def faceted(self, service):
        return FacetedSearch(service)
    
    @pytest.mark.asyncio
    async def test_get_facets(self, service, faceted):
        now = datetime.now()
        
        await service.index_document(
            doc_id=1,
            title="Debate 1",
            content="debate",
            doc_type=SearchType.DEBATE,
            author_id=1,
            created_at=now,
            url="/debates/1"
        )
        
        await service.index_document(
            doc_id=2,
            title="Debate 2",
            content="debate",
            doc_type=SearchType.DEBATE,
            author_id=2,
            created_at=now,
            url="/debates/2"
        )
        
        facets = await faceted.get_facets("debate")
        assert "debate" in facets["types"]
        assert "1" in facets["authors"]
        assert "2" in facets["authors"]


class TestSearchAnalytics:
    """Test search analytics"""
    
    @pytest.fixture
    def service(self):
        return SearchService()
    
    @pytest.fixture
    def analytics(self, service):
        return SearchAnalytics(service)
    
    @pytest.mark.asyncio
    async def test_track_clicks(self, analytics):
        await analytics.track_click(1)
        await analytics.track_click(1)
        await analytics.track_click(2)
        
        popular = await analytics.get_popular_results(limit=1)
        assert popular[1] == 2
    
    @pytest.mark.asyncio
    async def test_popular_results(self, analytics):
        for i in range(5):
            await analytics.track_click(1)
        
        for i in range(3):
            await analytics.track_click(2)
        
        popular = await analytics.get_popular_results()
        results_list = list(popular.items())
        assert results_list[0][0] == 1
        assert results_list[0][1] == 5


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
