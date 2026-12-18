import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db, get_redis
from app.main import app


class FakeRedis:
    def __init__(self):
        self.store: dict[str, str] = {}

    def get(self, key: str):
        return self.store.get(key)

    def set(self, key: str, value: str, ex: int | None = None):
        self.store[key] = value

    def delete(self, key: str):
        self.store.pop(key, None)


@pytest.fixture()
def client_and_redis():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)
    fake_redis = FakeRedis()

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    def override_get_redis():
        return fake_redis

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_redis] = override_get_redis

    client = TestClient(app)
    yield client, fake_redis

    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=engine)


def create_sample_parcel(client: TestClient, tracking_number: str = "TH-001"):
    return client.post(
        "/parcels",
        json={
            "tracking_number": tracking_number,
            "sender_name": "Alice",
            "receiver_name": "Bob",
            "destination": "Bangkok",
        },
    )


# 1. สร้างพัสดุใหม่ต้องเป็น PENDING เสมอ และห้ามเลขพัสดุซ้ำ
def test_create_parcel_pending_and_reject_duplicate(client_and_redis):
    client, _ = client_and_redis
    res1 = create_sample_parcel(client, "TH-DUP")
    assert res1.status_code == 201
    assert res1.json()["status"] == "PENDING"

    res2 = create_sample_parcel(client, "TH-DUP")
    assert res2.status_code == 409


# 2. ข้อมูลว่างหรือมีแต่ช่องว่างต้องถูกปฏิเสธ
def test_create_parcel_rejects_blank_fields(client_and_redis):
    client, _ = client_and_redis
    res = client.post(
        "/parcels",
        json={
            "tracking_number": "   ",
            "sender_name": "Alice",
            "receiver_name": "Bob",
            "destination": "Bangkok",
        },
    )
    assert res.status_code == 422


# 3. เปลี่ยนสถานะตามลำดับปกติ PENDING -> PACKED -> SHIPPED -> DELIVERED
def test_valid_status_flow(client_and_redis):
    client, _ = client_and_redis
    parcel_id = create_sample_parcel(client, "TH-FLOW").json()["id"]

    for next_status in ["PACKED", "SHIPPED", "DELIVERED"]:
        res = client.patch(f"/parcels/{parcel_id}/status", json={"status": next_status})
        assert res.status_code == 200
        assert res.json()["status"] == next_status


# 4. ห้ามข้ามขั้น (PENDING -> SHIPPED) และห้ามย้อนกลับ (PACKED -> PENDING)
def test_reject_skip_and_reverse_status(client_and_redis):
    client, _ = client_and_redis
    parcel_id = create_sample_parcel(client, "TH-SKIP").json()["id"]

    skip_res = client.patch(f"/parcels/{parcel_id}/status", json={"status": "SHIPPED"})
    assert skip_res.status_code == 400

    assert client.patch(f"/parcels/{parcel_id}/status", json={"status": "PACKED"}).status_code == 200
    reverse_res = client.patch(f"/parcels/{parcel_id}/status", json={"status": "PENDING"})
    assert reverse_res.status_code == 400


# 5. ยกเลิกได้เฉพาะตอน PENDING หรือ PACKED
def test_cancel_allowed_from_pending_and_packed(client_and_redis):
    client, _ = client_and_redis
    id1 = create_sample_parcel(client, "TH-C1").json()["id"]
    assert client.patch(f"/parcels/{id1}/status", json={"status": "CANCELLED"}).status_code == 200

    id2 = create_sample_parcel(client, "TH-C2").json()["id"]
    assert client.patch(f"/parcels/{id2}/status", json={"status": "PACKED"}).status_code == 200
    assert client.patch(f"/parcels/{id2}/status", json={"status": "CANCELLED"}).status_code == 200


# 6. ห้ามยกเลิกเมื่อ SHIPPED แล้ว
def test_cannot_cancel_after_shipped(client_and_redis):
    client, _ = client_and_redis
    parcel_id = create_sample_parcel(client, "TH-NO-CANCEL").json()["id"]
    client.patch(f"/parcels/{parcel_id}/status", json={"status": "PACKED"})
    client.patch(f"/parcels/{parcel_id}/status", json={"status": "SHIPPED"})

    res = client.patch(f"/parcels/{parcel_id}/status", json={"status": "CANCELLED"})
    assert res.status_code == 400


# 7. DELIVERED และ CANCELLED เป็นสถานะสุดท้าย ห้ามแก้ไขต่อ
def test_terminal_states_cannot_change(client_and_redis):
    client, _ = client_and_redis
    id_delivered = create_sample_parcel(client, "TH-DONE").json()["id"]
    for st in ["PACKED", "SHIPPED", "DELIVERED"]:
        client.patch(f"/parcels/{id_delivered}/status", json={"status": st})
    assert client.patch(f"/parcels/{id_delivered}/status", json={"status": "CANCELLED"}).status_code == 400
    assert client.patch(f"/parcels/{id_delivered}/status", json={"status": "SHIPPED"}).status_code == 400

    id_cancelled = create_sample_parcel(client, "TH-STOP").json()["id"]
    client.patch(f"/parcels/{id_cancelled}/status", json={"status": "CANCELLED"})
    assert client.patch(f"/parcels/{id_cancelled}/status", json={"status": "PENDING"}).status_code == 400


# 8. ทดสอบ Redis Cache (MISS -> HIT -> PATCH ล้าง Cache -> MISS) และการแบ่งหน้า/กรองสถานะ
def test_redis_cache_and_list_filter_pagination(client_and_redis):
    client, fake_redis = client_and_redis
    id1 = create_sample_parcel(client, "TH-CACHE-1").json()["id"]
    create_sample_parcel(client, "TH-CACHE-2")

    # ครั้งแรก: Cache MISS
    res_miss = client.get(f"/parcels/{id1}")
    assert res_miss.status_code == 200
    assert res_miss.headers["X-Cache"] == "MISS"
    assert f"parcel:{id1}" in fake_redis.store

    # ครั้งที่สอง: Cache HIT
    res_hit = client.get(f"/parcels/{id1}")
    assert res_hit.status_code == 200
    assert res_hit.headers["X-Cache"] == "HIT"

    # อัปเดตสถานะ -> Cache ต้องถูกลบ
    client.patch(f"/parcels/{id1}/status", json={"status": "PACKED"})
    assert f"parcel:{id1}" not in fake_redis.store

    # เรียกดูใหม่ -> ต้องได้ MISS และสถานะใหม่ PACKED
    res_after = client.get(f"/parcels/{id1}")
    assert res_after.headers["X-Cache"] == "MISS"
    assert res_after.json()["status"] == "PACKED"

    # ทดสอบ Pagination และ Filter
    page1 = client.get("/parcels?page=1&page_size=1").json()
    assert page1["total"] == 2
    assert page1["total_pages"] == 2
    assert len(page1["items"]) == 1

    filtered = client.get("/parcels?status=PACKED").json()
    assert filtered["total"] == 1
    assert filtered["items"][0]["tracking_number"] == "TH-CACHE-1"