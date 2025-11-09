"""Phase 4 Component 7: Export Service"""
from enum import Enum
from typing import List, Dict, Any, Optional
from pydantic import BaseModel, ConfigDict, field_serializer
from datetime import datetime
import json
import asyncio


class ExportFormat(str, Enum):
    """Export formats"""
    JSON = "json"
    CSV = "csv"
    PDF = "pdf"
    MARKDOWN = "markdown"


class ExportStatus(str, Enum):
    """Export status"""
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


class ExportJob(BaseModel):
    """Export job"""
    model_config = ConfigDict()
    
    id: int
    user_id: int
    format: ExportFormat
    status: ExportStatus
    created_at: datetime
    completed_at: Optional[datetime] = None
    file_url: Optional[str] = None
    error_message: Optional[str] = None
    
    @field_serializer('created_at', 'completed_at', when_used='json')
    def serialize_datetime(self, value: Optional[datetime]) -> Optional[str]:
        return value.isoformat() if value else None


class ExportService:
    """Data export service"""
    
    def __init__(self):
        self.jobs: Dict[int, ExportJob] = {}
        self.job_counter = 0
        self.lock = asyncio.Lock()
    
    async def create_export_job(
        self,
        user_id: int,
        format: ExportFormat,
        content: Any
    ) -> ExportJob:
        """Create export job"""
        async with self.lock:
            self.job_counter += 1
            job = ExportJob(
                id=self.job_counter,
                user_id=user_id,
                format=format,
                status=ExportStatus.PENDING,
                created_at=datetime.now()
            )
            self.jobs[self.job_counter] = job
            
            # Process export
            asyncio.create_task(self._process_export(job, content))
            
            return job
    
    async def _process_export(self, job: ExportJob, content: Any) -> None:
        """Process export job"""
        async with self.lock:
            job.status = ExportStatus.PROCESSING
        
        try:
            if job.format == ExportFormat.JSON:
                exported = await self._export_json(content)
            elif job.format == ExportFormat.CSV:
                exported = await self._export_csv(content)
            elif job.format == ExportFormat.MARKDOWN:
                exported = await self._export_markdown(content)
            elif job.format == ExportFormat.PDF:
                exported = await self._export_pdf(content)
            
            async with self.lock:
                job.status = ExportStatus.COMPLETED
                job.completed_at = datetime.now()
                job.file_url = f"/exports/{job.id}.{job.format.value}"
        
        except Exception as e:
            async with self.lock:
                job.status = ExportStatus.FAILED
                job.error_message = str(e)
    
    async def _export_json(self, content: Any) -> str:
        """Export to JSON"""
        await asyncio.sleep(0.1)
        return json.dumps(content, indent=2)
    
    async def _export_csv(self, content: Any) -> str:
        """Export to CSV"""
        await asyncio.sleep(0.1)
        lines = []
        if isinstance(content, list) and len(content) > 0:
            headers = content[0].keys()
            lines.append(",".join(headers))
            for row in content:
                lines.append(",".join(str(row.get(h, "")) for h in headers))
        return "\n".join(lines)
    
    async def _export_markdown(self, content: Any) -> str:
        """Export to Markdown"""
        await asyncio.sleep(0.1)
        lines = []
        if isinstance(content, dict):
            for key, value in content.items():
                lines.append(f"# {key}\n")
                lines.append(str(value))
        return "\n".join(lines)
    
    async def _export_pdf(self, content: Any) -> str:
        """Export to PDF"""
        await asyncio.sleep(0.1)
        return f"PDF Export: {str(content)[:50]}..."
    
    async def get_job(self, job_id: int) -> Optional[ExportJob]:
        """Get export job"""
        async with self.lock:
            return self.jobs.get(job_id)
    
    async def get_user_jobs(self, user_id: int) -> List[ExportJob]:
        """Get user export jobs"""
        async with self.lock:
            return [j for j in self.jobs.values() if j.user_id == user_id]
    
    async def delete_job(self, job_id: int) -> bool:
        """Delete export job"""
        async with self.lock:
            if job_id in self.jobs:
                del self.jobs[job_id]
                return True
        return False


class BatchExporter:
    """Batch export operations"""
    
    def __init__(self, service: ExportService):
        self.service = service
    
    async def export_multiple(
        self,
        user_id: int,
        items: List[Dict],
        format: ExportFormat
    ) -> ExportJob:
        """Export multiple items"""
        return await self.service.create_export_job(user_id, format, items)


class ReportGenerator:
    """Report generation"""
    
    def __init__(self, service: ExportService):
        self.service = service
    
    async def generate_analytics_report(
        self,
        user_id: int,
        analytics_data: Dict
    ) -> ExportJob:
        """Generate analytics report"""
        report = {
            "title": "Analytics Report",
            "generated_at": datetime.now().isoformat(),
            "data": analytics_data
        }
        return await self.service.create_export_job(user_id, ExportFormat.PDF, report)
    
    async def generate_user_report(
        self,
        user_id: int,
        user_data: Dict
    ) -> ExportJob:
        """Generate user data report"""
        report = {
            "user_id": user_id,
            "exported_at": datetime.now().isoformat(),
            "data": user_data
        }
        return await self.service.create_export_job(user_id, ExportFormat.JSON, report)
