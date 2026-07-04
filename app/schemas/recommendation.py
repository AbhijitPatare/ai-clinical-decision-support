import uuid
from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel


class SourceCitation(BaseModel):
    chunk_text: str
    source: str
    score: float


class RecommendationOut(BaseModel):
    id: uuid.UUID
    report_id: uuid.UUID
    query: str
    recommendation_text: str
    explanation: Optional[str] = None
    source_citations: List[SourceCitation] = []
    confidence_score: Optional[float] = None
    model_used: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True
