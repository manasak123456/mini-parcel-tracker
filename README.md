# Mini Parcel & Status Tracker

เว็บแอปพลิเคชันสำหรับบันทึกและติดตามสถานะพัสดุ พัฒนาตามโจทย์ทดสอบตำแหน่ง Full Stack Developer

## Tech Stack

- **Frontend:** React + TypeScript (Vite)
- **Backend:** Python (FastAPI) + SQLAlchemy + Pydantic
- **Database:** PostgreSQL 16
- **Cache:** Redis 7
- **Infrastructure:** Docker & Docker Compose

---

## โครงสร้างโปรเจกต์

```text
mini-parcel-tracker/
├── backend/
│   ├── app/
│   │   ├── main.py           # FastAPI endpoints, CORS และ Redis Cache
│   │   ├── status_rules.py   # เงื่อนไขการเปลี่ยนสถานะ (State Transition Rules)
│   │   ├── models.py         # SQLAlchemy Database Model
│   │   ├── schemas.py        # Pydantic Request/Response Validation
│   │   └── database.py       # การเชื่อมต่อ PostgreSQL และ Redis
│   ├── tests/
│   │   └── test_parcels.py   # Backend Unit Tests (8 test cases)
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── App.tsx           # หน้าจัดการพัสดุ (Create, List, Filter, Pagination, Status, Detail)
│   │   ├── api.ts            # API Client
│   │   └── types.ts          # TypeScript Interfaces & Status Types
│   └── Dockerfile
├── docker-compose.yml
├── .env.example
└── README.md
```

---

## วิธีรันโปรเจกต์ (Quick Start)

### สิ่งที่ต้องมีในเครื่อง
- Docker และ Docker Compose

### ขั้นตอนการรัน

1. Clone โปรเจกต์ลงเครื่อง:
   ```bash
   git clone [https://github.com/manasak123456/mini-parcel-tracker.git](https://github.com/manasak123456/mini-parcel-tracker.git)
   cd mini-parcel-tracker
   ```

2. (ทางเลือก) สร้างไฟล์ `.env` จากไฟล์ตัวอย่าง (ระบบมีค่า Default ใน `docker-compose.yml` ให้สามารถรันได้ทันทีแม้ไม่สร้าง `.env`):
   ```bash
   cp .env.example .env
   ```

3. สั่ง Build และรันระบบทั้งหมด (PostgreSQL, Redis, Backend, Frontend) ด้วยคำสั่งเดียว:
   ```bash
   docker compose up --build
   ```
   *(หรือรันแบบ Background ด้วย `docker compose up -d --build`)*

### URL สำหรับใช้งานและทดสอบ

| บริการ | URL |
| :--- | :--- |
| **Frontend UI** | http://localhost:5173 |
| **Backend API** | http://localhost:8000 |
| **Swagger / OpenAPI Docs** | http://localhost:8000/docs |

---

## วิธีรัน Unit Tests (Backend)

ขณะที่ Container กำลังทำงานอยู่ สามารถรัน Unit Tests ทั้ง 8 เคสได้ด้วยคำสั่ง:

```bash
docker compose exec backend python -m pytest -v
```

**รายการ Test Cases ที่ครอบคลุม:**
1. สร้างพัสดุใหม่ต้องมีสถานะเริ่มต้นเป็น `PENDING` และปฏิเสธ `tracking_number` ที่ซ้ำกัน (HTTP 409)
2. ปฏิเสธข้อมูลที่เป็นค่าว่างหรือช่องว่างล้วน (HTTP 422)
3. การเปลี่ยนสถานะตามลำดับที่ถูกต้อง (`PENDING -> PACKED -> SHIPPED -> DELIVERED`)
4. ปฏิเสธการข้ามขั้น (`PENDING -> SHIPPED`) และการย้อนกลับ (`PACKED -> PENDING`) (HTTP 400)
5. อนุญาตให้ยกเลิก (`CANCELLED`) เมื่อสถานะเป็น `PENDING` หรือ `PACKED`
6. ปฏิเสธการยกเลิกเมื่อสถานะเป็น `SHIPPED` แล้ว (HTTP 400)
7. สถานะสุดท้าย (`DELIVERED`, `CANCELLED`) ไม่สามารถแก้ไขได้อีก (HTTP 400)
8. การทำงานของ Redis Cache (`MISS -> HIT -> Cache Invalidation เมื่อ PATCH -> MISS`) รวมถึง Pagination และ Filter

---

## รายละเอียด API และหมายเหตุเพิ่มเติม

### Endpoints หลัก
- `POST /parcels` — สร้างรายการพัสดุใหม่ (สถานะเริ่มต้นเป็น `PENDING` เสมอ)
- `GET /parcels?page=1&page_size=10&status=PENDING` — ดึงรายการพัสดุพร้อม Pagination และ Filter ตามสถานะ
- `GET /parcels/{id}` — ดึงรายละเอียดพัสดุรายตัว (รองรับ Redis Cache)
- `PATCH /parcels/{id}/status` — อัปเดตสถานะพัสดุตามกฎที่กำหนด

### กฎการเปลี่ยนสถานะ (Status Transition Rules)
- `PENDING` ➔ `PACKED`, `CANCELLED`
- `PACKED` ➔ `SHIPPED`, `CANCELLED`
- `SHIPPED` ➔ `DELIVERED`
- `DELIVERED` และ `CANCELLED` ➔ สถานะสุดท้าย (ไม่อนุญาตให้เปลี่ยนต่อ)

### การใช้งาน Redis Cache
- ใช้รูปแบบ **Cache-Aside** สำหรับ `GET /parcels/{id}` ด้วย Key `parcel:{id}` และตั้งค่า TTL ไว้ที่ 60 วินาที
- ส่ง Response Header `X-Cache: MISS` หรือ `X-Cache: HIT` กลับไปเพื่อให้ตรวจสอบการทำงานของ Cache ได้ทั้งจาก Swagger UI และหน้า Frontend
- ทำ **Cache Invalidation** (ลบ Key ออกจาก Redis) ทันทีทุกครั้งที่มีการอัปเดตสถานะผ่าน `PATCH /parcels/{id}/status` เพื่อป้องกันข้อมูลเก่าค้างใน Cache
- มีระบบ Fallback หาก Redis ขัดข้อง API จะยังดึงข้อมูลจาก PostgreSQL ได้ตามปกติ

### การหยุดการทำงานของระบบ
```bash
docker compose down
```
*(หากต้องการลบข้อมูลใน Database ออกทั้งหมดให้เพิ่ม `-v`: `docker compose down -v`)*