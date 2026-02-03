# 🔍 PlagCheck API

[![Python](https://img.shields.io/badge/Python-3.10+-blue.svg)](https://python.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.109+-green.svg)](https://fastapi.tiangolo.com)
[![License](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

**PlagCheck** adalah API backend untuk sistem deteksi plagiarisme dan konten AI yang canggih. Dibangun dengan FastAPI dan menggunakan algoritma MinHash LSH untuk deteksi plagiarisme serta multiple LLM indicators untuk deteksi AI.

---

## ✨ Fitur Utama

| Fitur | Deskripsi |
|-------|-----------|
| 🔎 **Plagiarism Detection** | Deteksi plagiarisme menggunakan MinHash LSH algorithm |
| 🤖 **AI Content Detection** | 14+ indikator statistik + LLM ensemble untuk deteksi AI |
| 📝 **Text Humanization** | Ubah teks AI menjadi lebih natural dengan LLM |
| 💳 **Freemium Model** | Free tier + subscription plans |
| 👤 **User Management** | JWT authentication dengan refresh token |
| 📊 **Admin Dashboard** | Statistik, corpus management, user management |

---

## 🏗️ Arsitektur

```
backend/
├── app/
│   ├── api/                    # API Routes
│   │   ├── public.py           # Public endpoints (check, plans)
│   │   ├── auth.py             # Authentication (login, register)
│   │   ├── premium.py          # User endpoints (profile, history)
│   │   └── admin.py            # Admin endpoints (stats, corpus, users)
│   ├── models/                 # SQLAlchemy Models
│   ├── schemas/                # Pydantic Schemas
│   ├── services/               # Business Logic
│   │   ├── plagiarism_engine.py
│   │   ├── ai_detector.py
│   │   └── text_extractor.py
│   ├── config.py               # Settings management
│   ├── database.py             # Database connection
│   └── main.py                 # FastAPI application
├── migrations/                 # Alembic migrations
├── storage/                    # File storage
├── requirements.txt
└── .env.example
```

---

## 🚀 Quick Start

### Prerequisites

- Python 3.10+
- MySQL 8.0+
- Redis (opsional, untuk queue)
- Ollama (opsional, untuk AI detection LLM)

### Installation

```bash
# Clone repository
git clone https://github.com/muris11/api_plagcheck.git
cd api_plagcheck

# Create virtual environment
python -m venv venv
source venv/bin/activate  # Linux/Mac
venv\Scripts\activate     # Windows

# Install dependencies
pip install -r requirements.txt

# Setup environment
cp .env.example .env
# Edit .env dengan konfigurasi database kamu

# Run server
uvicorn app.main:app --reload
```

### Akses API

- **API Docs**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc
- **Health Check**: http://localhost:8000/health

---

## 📚 API Endpoints

### 🌐 Public Endpoints (`/public`)

| Method | Endpoint | Deskripsi |
|--------|----------|-----------|
| `POST` | `/public/check` | Submit text/file untuk pengecekan |
| `GET` | `/public/check/{check_id}` | Get hasil pengecekan |
| `GET` | `/public/plans` | List subscription plans |
| `POST` | `/public/humanize/{check_id}` | Humanize AI text |
| `POST` | `/public/payment-proof` | Upload bukti pembayaran |

**Rate Limits (Free Tier):**
- Max 1000 words per check
- Max 5 checks per day

### 🔐 Authentication (`/auth`)

| Method | Endpoint | Deskripsi |
|--------|----------|-----------|
| `POST` | `/auth/register` | Register akun baru |
| `POST` | `/auth/login` | Login dan dapatkan token |
| `POST` | `/auth/refresh` | Refresh access token |

### 👤 Premium/User (`/premium`)

| Method | Endpoint | Deskripsi |
|--------|----------|-----------|
| `GET` | `/premium/me` | Get user profile + subscription |
| `POST` | `/premium/check` | Submit check (authenticated) |
| `GET` | `/premium/history` | Get check history |
| `GET` | `/premium/check/{check_id}` | Get check result |
| `DELETE` | `/premium/check/{check_id}` | Delete single check |
| `DELETE` | `/premium/history` | Delete all history |
| `POST` | `/premium/humanize/{check_id}` | Humanize AI text |

### 🛡️ Admin (`/admin`)

| Method | Endpoint | Deskripsi |
|--------|----------|-----------|
| `GET` | `/admin/stats` | Dashboard statistics |
| `GET` | `/admin/activity` | Recent check activity |
| **Corpus** |||
| `GET` | `/admin/corpus` | List corpus documents |
| `POST` | `/admin/corpus` | Upload document to corpus |
| `PATCH` | `/admin/corpus/{id}` | Update corpus document |
| `DELETE` | `/admin/corpus/{id}` | Delete corpus document |
| **Users** |||
| `GET` | `/admin/users` | List all users |
| `POST` | `/admin/users` | Create user |
| `PATCH` | `/admin/users/{id}` | Update user |
| `DELETE` | `/admin/users/{id}` | Delete user |
| `POST` | `/admin/users/{id}/plan` | Assign plan to user |
| **Plans** |||
| `GET` | `/admin/plans` | List all plans |
| `POST` | `/admin/plans` | Create plan |
| `PUT` | `/admin/plans/{id}` | Update plan |
| `DELETE` | `/admin/plans/{id}` | Delete plan |
| **Payments** |||
| `GET` | `/admin/payments` | List pending payments |
| `POST` | `/admin/payments/{id}/review` | Approve/reject payment |
| **Config** |||
| `GET` | `/admin/config` | Get system config |
| `PUT` | `/admin/config` | Update system config |

---

## 🔧 Configuration

### Environment Variables

```env
# Application
APP_NAME=PlagCheck
DEBUG=true
SECRET_KEY=your-secret-key

# Database
DATABASE_URL=mysql://user:pass@localhost:3306/plagcheck

# Redis
REDIS_URL=redis://localhost:6379/0

# JWT
JWT_SECRET_KEY=your-jwt-secret
JWT_ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30
REFRESH_TOKEN_EXPIRE_DAYS=7

# Plagiarism Engine
MINHASH_NUM_PERM=128
LSH_THRESHOLD=0.5
SHINGLE_SIZE=5

# AI Detection
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=llama3:8b
AI_DETECTION_MODE=hybrid
```

---

## 🧪 Testing

```bash
# Run all tests
pytest

# Run with coverage
pytest --cov=app

# Run specific test file
pytest tests/test_auth.py
```

---

## 📦 Deployment

### cPanel
Lihat `DEPLOYMENT_CPANEL.md` untuk panduan lengkap.

### Docker (Coming Soon)
```bash
docker-compose up -d
```

### Manual
```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

---

## 🔒 Security

- JWT-based authentication dengan access + refresh tokens
- Password hashing dengan bcrypt
- Rate limiting untuk free tier
- CORS configured untuk frontend origins
- Input validation dengan Pydantic

---

## 📄 License

MIT License - lihat [LICENSE](LICENSE) untuk detail.

---

## 👨‍💻 Author

**Muris** - [@muris11](https://github.com/muris11)

---

## 🙏 Acknowledgments

- [FastAPI](https://fastapi.tiangolo.com/) - Modern Python web framework
- [SQLAlchemy](https://www.sqlalchemy.org/) - Database ORM
- [Ollama](https://ollama.ai/) - Local LLM runtime
- [datasketch](https://github.com/ekzhu/datasketch) - MinHash LSH implementation
