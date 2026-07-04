import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel

from app.models.report import ReportStatus


class ReportOut(BaseModel):
    id: uuid.UUID
    patient_id: uuid.UUID
    uploaded_by_id: uuid.UUID
    original_filename: str
    report_type: Optional[str] = None
    status: ReportStatus
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class ReportDetailOut(ReportOut):
    extracted_text: Optional[str] = None


class RecommendationRequest(BaseModel):
    query: str
    top_k: int = 5
