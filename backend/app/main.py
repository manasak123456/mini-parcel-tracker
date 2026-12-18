from contextlib import asynccontextmanager
import logging
import math
from typing import Optional

from fastapi import Depends, FastAPI, HTTPException, Query, Response, status as http_status
from fastapi.middleware.cors import CORSMiddleware
from redis.exceptions import RedisError
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import Base, engine, get_db, get_redis
from app.models import Parcel
from app.schemas import (
    ParcelCreate,
    ParcelListResponse,
    ParcelResponse,
    ParcelStatusUpdate,
)
from app.status_rules import ALLOWED_TRANSITIONS, ParcelStatus, can_transition

logger = logging.getLogger(__name__)
CACHE_TTL_SECONDS = 60


def get_cache_key(parcel_id: int) -> str:
    return f"parcel:{parcel_id}"


@asynccontextmanager
async def lifespan(app: FastAPI):
    # สร้างตารางใน PostgreSQL อัตโนมัติเมื่อระบบเริ่มทำงาน
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title="Mini Parcel & Status Tracker API",
    description="API สำหรับบันทึกและติดตามสถานะพัสดุ พร้อม PostgreSQL และ Redis Cache",
    version="1.0.0",
    lifespan=lifespan,
)

# เปิด CORS ให้ Frontend (React) เรียกใช้งาน API ได้
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Cache"],
)


@app.get("/health", tags=["System"])
def health_check():
    return {"status": "ok"}


@app.post(
    "/parcels",
    response_model=ParcelResponse,
    status_code=http_status.HTTP_201_CREATED,
    tags=["Parcels"],
)
def create_parcel(payload: ParcelCreate, db: Session = Depends(get_db)):
    existing = (
        db.query(Parcel)
        .filter(Parcel.tracking_number == payload.tracking_number)
        .first()
    )
    if existing:
        raise HTTPException(
            status_code=http_status.HTTP_409_CONFLICT,
            detail=f"เลขพัสดุ '{payload.tracking_number}' มีอยู่ในระบบแล้ว",
        )

    parcel = Parcel(
        tracking_number=payload.tracking_number,
        sender_name=payload.sender_name,
        receiver_name=payload.receiver_name,
        destination=payload.destination,
        status=ParcelStatus.PENDING,  # บังคับเริ่มต้นเป็น PENDING เสมอ
    )
    db.add(parcel)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=http_status.HTTP_409_CONFLICT,
            detail=f"เลขพัสดุ '{payload.tracking_number}' มีอยู่ในระบบแล้ว",
        )
    db.refresh(parcel)
    return parcel


@app.get("/parcels", response_model=ParcelListResponse, tags=["Parcels"])
def list_parcels(
    page: int = Query(1, ge=1, description="หมายเลขหน้า"),
    page_size: int = Query(10, ge=1, le=100, description="จำนวนรายการต่อหน้า"),
    status: Optional[ParcelStatus] = Query(None, description="กรองตามสถานะพัสดุ"),
    db: Session = Depends(get_db),
):
    query = db.query(Parcel)
    if status is not None:
        query = query.filter(Parcel.status == status)

    total = query.count()
    total_pages = math.ceil(total / page_size) if total > 0 else 1
    items = (
        query.order_by(Parcel.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )

    return ParcelListResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


@app.get("/parcels/{parcel_id}", response_model=ParcelResponse, tags=["Parcels"])
def get_parcel(
    parcel_id: int,
    response: Response,
    db: Session = Depends(get_db),
    redis_client=Depends(get_redis),
):
    cache_key = get_cache_key(parcel_id)

    # 1. เช็กใน Redis Cache ก่อน
    try:
        cached = redis_client.get(cache_key)
        if cached:
            response.headers["X-Cache"] = "HIT"
            return ParcelResponse.model_validate_json(cached)
    except RedisError as exc:
        logger.warning("Redis read failed for %s: %s", cache_key, exc)

    # 2. ถ้าไม่เจอ (Cache MISS) ค่อยไปดึงจาก PostgreSQL
    parcel = db.query(Parcel).filter(Parcel.id == parcel_id).first()
    if not parcel:
        raise HTTPException(
            status_code=http_status.HTTP_404_NOT_FOUND,
            detail=f"ไม่พบพัสดุ ID {parcel_id}",
        )

    result = ParcelResponse.model_validate(parcel)

    # 3. บันทึกลง Redis พร้อมตั้งเวลาหมดอายุ (TTL)
    try:
        redis_client.set(cache_key, result.model_dump_json(), ex=CACHE_TTL_SECONDS)
    except RedisError as exc:
        logger.warning("Redis write failed for %s: %s", cache_key, exc)

    response.headers["X-Cache"] = "MISS"
    return result


@app.patch(
    "/parcels/{parcel_id}/status",
    response_model=ParcelResponse,
    tags=["Parcels"],
)
def update_parcel_status(
    parcel_id: int,
    payload: ParcelStatusUpdate,
    db: Session = Depends(get_db),
    redis_client=Depends(get_redis),
):
    parcel = db.query(Parcel).filter(Parcel.id == parcel_id).first()
    if not parcel:
        raise HTTPException(
            status_code=http_status.HTTP_404_NOT_FOUND,
            detail=f"ไม่พบพัสดุ ID {parcel_id}",
        )

    current_status = parcel.status
    new_status = payload.status

    if not can_transition(current_status, new_status):
        allowed = ALLOWED_TRANSITIONS.get(current_status, set())
        if not allowed:
            detail = (
                f"ไม่สามารถเปลี่ยนสถานะได้ เนื่องจากพัสดุอยู่ในสถานะสุดท้าย "
                f"({current_status.value}) แล้ว"
            )
        else:
            allowed_text = ", ".join(sorted(s.value for s in allowed))
            detail = (
                f"ไม่สามารถเปลี่ยนสถานะจาก {current_status.value} "
                f"เป็น {new_status.value} ได้ (สถานะที่อนุญาต: {allowed_text})"
            )
        raise HTTPException(
            status_code=http_status.HTTP_400_BAD_REQUEST,
            detail=detail,
        )

    parcel.status = new_status
    db.commit()
    db.refresh(parcel)

    # 4. ลบ Cache เก่าใน Redis เพื่อไม่ให้ข้อมูลไม่อัปเดต (Cache Invalidation)
    cache_key = get_cache_key(parcel_id)
    try:
        redis_client.delete(cache_key)
    except RedisError as exc:
        logger.warning("Redis delete failed for %s: %s", cache_key, exc)

    return parcel