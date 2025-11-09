"""Phase 4 Component 7: Export Tests"""
import pytest
import asyncio
from backend.services.export_service import (
    ExportService, ExportFormat, ExportStatus,
    BatchExporter, ReportGenerator
)


class TestExportService:
    """Test export service"""
    
    @pytest.fixture
    def service(self):
        return ExportService()
    
    @pytest.mark.asyncio
    async def test_create_export_job(self, service):
        job = await service.create_export_job(
            user_id=1,
            format=ExportFormat.JSON,
            content={"test": "data"}
        )
        assert job.id == 1
        assert job.status in [ExportStatus.PENDING, ExportStatus.PROCESSING]
    
    @pytest.mark.asyncio
    async def test_get_job(self, service):
        job = await service.create_export_job(
            user_id=1,
            format=ExportFormat.JSON,
            content={"test": "data"}
        )
        
        await asyncio.sleep(0.3)
        retrieved = await service.get_job(job.id)
        assert retrieved is not None
        assert retrieved.id == job.id
    
    @pytest.mark.asyncio
    async def test_get_user_jobs(self, service):
        await service.create_export_job(1, ExportFormat.JSON, {})
        await service.create_export_job(1, ExportFormat.CSV, {})
        await service.create_export_job(2, ExportFormat.JSON, {})
        
        jobs = await service.get_user_jobs(1)
        assert len(jobs) == 2
        assert all(j.user_id == 1 for j in jobs)
    
    @pytest.mark.asyncio
    async def test_export_json(self, service):
        job = await service.create_export_job(
            1,
            ExportFormat.JSON,
            {"key": "value"}
        )
        
        await asyncio.sleep(0.3)
        job = await service.get_job(job.id)
        assert job.status == ExportStatus.COMPLETED
        assert job.file_url is not None
    
    @pytest.mark.asyncio
    async def test_delete_job(self, service):
        job = await service.create_export_job(
            1,
            ExportFormat.JSON,
            {}
        )
        
        success = await service.delete_job(job.id)
        assert success
        
        job = await service.get_job(job.id)
        assert job is None


class TestBatchExporter:
    """Test batch exporter"""
    
    @pytest.fixture
    def service(self):
        return ExportService()
    
    @pytest.fixture
    def exporter(self, service):
        return BatchExporter(service)
    
    @pytest.mark.asyncio
    async def test_export_multiple(self, exporter):
        items = [{"id": 1, "name": "Item 1"}, {"id": 2, "name": "Item 2"}]
        job = await exporter.export_multiple(1, items, ExportFormat.CSV)
        
        assert job.id == 1
        assert job.format == ExportFormat.CSV


class TestReportGenerator:
    """Test report generator"""
    
    @pytest.fixture
    def service(self):
        return ExportService()
    
    @pytest.fixture
    def generator(self, service):
        return ReportGenerator(service)
    
    @pytest.mark.asyncio
    async def test_generate_analytics_report(self, generator):
        analytics = {"views": 100, "clicks": 50}
        job = await generator.generate_analytics_report(1, analytics)
        
        assert job.format == ExportFormat.PDF
        assert job.user_id == 1
    
    @pytest.mark.asyncio
    async def test_generate_user_report(self, generator):
        user_data = {"username": "test", "email": "test@test.com"}
        job = await generator.generate_user_report(1, user_data)
        
        assert job.format == ExportFormat.JSON
        assert job.user_id == 1


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
