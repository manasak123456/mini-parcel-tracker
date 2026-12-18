from enum import Enum


class ParcelStatus(str, Enum):
    PENDING = "PENDING"
    PACKED = "PACKED"
    SHIPPED = "SHIPPED"
    DELIVERED = "DELIVERED"
    CANCELLED = "CANCELLED"


# กำหนดว่าแต่ละสถานะสามารถเปลี่ยนไปเป็นสถานะใดได้บ้าง
ALLOWED_TRANSITIONS: dict[ParcelStatus, set[ParcelStatus]] = {
    ParcelStatus.PENDING: {ParcelStatus.PACKED, ParcelStatus.CANCELLED},
    ParcelStatus.PACKED: {ParcelStatus.SHIPPED, ParcelStatus.CANCELLED},
    ParcelStatus.SHIPPED: {ParcelStatus.DELIVERED},
    ParcelStatus.DELIVERED: set(),  # สถานะสุดท้าย แก้ไขไม่ได้อีก
    ParcelStatus.CANCELLED: set(),  # สถานะสุดท้าย แก้ไขไม่ได้อีก
}


def can_transition(current_status: ParcelStatus, new_status: ParcelStatus) -> bool:
    """ตรวจสอบว่าอนุญาตให้เปลี่ยนจาก current_status ไป new_status หรือไม่"""
    return new_status in ALLOWED_TRANSITIONS.get(current_status, set())