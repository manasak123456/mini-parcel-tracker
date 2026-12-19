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