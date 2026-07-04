import uuid
from datetime import date, datetime
from typing import Optional

from pydantic import BaseModel, Field


class PatientCreate(BaseModel):
    medical_record_number: str = Field(min_length=1, max_length=64)
    full_name: str = Field(min_length=1, max_length=255)
    date_of_birth: date
    sex: str = Field(min_length=1, max_length=20)
    contact_number: Optional[str] = None
    known_allergies: Optional[str] = None


class PatientUpdate(BaseModel):
    full_name: Optional[str] = None
    contact_number: Optional[str] = None
    known_allergies: Optional[str] = None


class PatientOut(BaseModel):
    id: uuid.UUID
    medical_record_number: str
    full_name: str
    date_of_birth: date
    sex: str
    contact_number: Optional[str] = None
    known_allergies: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True
