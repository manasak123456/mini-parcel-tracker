from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field, field_validator
from app.status_rules import ParcelStatus


class ParcelCreate(BaseModel):
    tracking_number: str = Field(..., max_length=100, examples=["TH-2026-0001"])
    sender_name: str = Field(..., max_length=255, examples=["สมชาย ใจดี"])
    receiver_name: str = Field(..., max_length=255, examples=["สมหญิง รักดี"])
    destination: str = Field(..., max_length=500, examples=["นครราชสีมา"])

    @field_validator("tracking_number", "sender_name", "receiver_name", "destination")
    @classmethod
    def must_not_be_blank(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("ข้อมูลต้องไม่เป็นค่าว่าง")
        return cleaned


class ParcelStatusUpdate(BaseModel):
    status: ParcelStatus


class ParcelResponse(BaseModel):
    id: int
    tracking_number: str
    sender_name: str
    receiver_name: str
    destination: str
    status: ParcelStatus
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ParcelListResponse(BaseModel):
    items: list[ParcelResponse]
    total: int
    page: int
    page_size: int
    total_pages: int