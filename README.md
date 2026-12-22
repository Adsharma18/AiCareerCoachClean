# CareerDebateCoach

**An AI-powered career guidance tool that debates your career goal and generates a personalised 6–12 month roadmap — with full user authentication and automated backend testing.**

---

## What is CareerDebateCoach?

CareerDebateCoach is a full-stack web application that helps users think critically about their career choices:

1. User registers / logs in
2. User enters their dream career goal
3. AI debates pros, cons, risks, alternatives
4. User can reply and continue the conversation
5. When ready, type **"finalize"** or **"make plan"**
6. AI generates a realistic step-by-step roadmap
7. User can download the roadmap as a **PDF**

Supports **English + Hindi** (AI detects language automatically).

---

## Tech Stack

| Layer       | Technology                          | Purpose                              |
|-------------|-------------------------------------|--------------------------------------|
| Frontend    | React 19 + Vite                     | Fast development & build             |
| Styling     | Tailwind CSS v4                     | Utility-first CSS                    |
| State       | Zustand (with persistence)          | Global state + localStorage          |
| Data Fetch  | TanStack Query (React Query)        | API mutations & caching              |
| Routing     | React Router DOM v7                 | Page navigation + auth guards        |
| Backend     | FastAPI (Python 3.12)               | Lightweight async API                |
| Auth        | JWT (python-jose) + bcrypt          | Secure token-based auth              |
| Database    | SQLite + SQLAlchemy (async)         | Persistent storage                   |
| AI          | Groq API — Llama-3.1-8B-Instant     | Fast LLM inference                   |
| PDF         | ReportLab                           | Server-side PDF generation           |
| Testing     | Pytest + pytest-asyncio + httpx     | Comprehensive backend test suite     |

---

## Authentication Architecture

```
Client                          FastAPI Backend
  │                                    │
  ├─ POST /api/auth/register ──────────► Validate Pydantic schema
  │   {name, email, password}          ► Check duplicate email (409 if exists)
  │                                    ► Hash password with bcrypt
  │                                    ► Save User to SQLite
  │   {access_token, user_name, ...} ◄─ Sign JWT (HS256, exp=60min)
  │
  ├─ POST /api/auth/login ─────────────► Lookup user by email
  │   {email, password}               ► Verify bcrypt hash
  │                                    ► 401 if invalid (no enumeration leak)
  │   {access_token, user_name, ...} ◄─ Sign new JWT
  │
  ├─ GET  /api/auth/me ────────────────► Decode Bearer token
  │   Authorization: Bearer <token>   ► Fetch User from DB
  │   {id, name, email, created_at} ◄─
  │
  └─ GET  /api/history ────────────────► Requires valid Bearer token
     GET  /api/history/{session_id}    ► Returns only the user's own sessions
```

**Token storage**: JWT is stored in `localStorage` via Zustand persist middleware.  
**Route protection**: `GuestRoute` in `App.jsx` redirects authenticated users away from `/login` and `/register`.

---

## API Endpoints

### Auth

| Method | Path                    | Auth required | Description                          |
|--------|-------------------------|---------------|--------------------------------------|
| POST   | `/api/auth/register`    | No            | Create account; returns JWT          |
| POST   | `/api/auth/login`       | No            | Login; returns JWT                   |
| GET    | `/api/auth/me`          | Yes (Bearer)  | Get own profile                      |

### Chat

| Method | Path                    | Auth required | Description                          |
|--------|-------------------------|---------------|--------------------------------------|
| POST   | `/api/chat`             | Optional      | DB-persisted chat; links to user     |
| POST   | `/api/chat/stateless`   | No            | Stateless inline chat (no DB)        |

### History

| Method | Path                        | Auth required | Description                      |
|--------|-----------------------------|---------------|----------------------------------|
| GET    | `/api/history`              | Yes (Bearer)  | List all user's sessions         |
| GET    | `/api/history/{session_id}` | Yes (Bearer)  | Full transcript for one session  |

### PDF & Misc

| Method | Path                | Auth required | Description                   |
|--------|---------------------|---------------|-------------------------------|
| POST   | `/api/export-pdf`   | No            | Generate PDF from text        |
| GET    | `/health`           | No            | Health check                  |
| GET    | `/`                 | No            | Root / status                 |

---

## Environment Variables

Create `backend/.env` (copy from `backend/.env.example`):

```
GROQ_API_KEY=your_groq_api_key_here
DATABASE_URL=sqlite+aiosqlite:///./career.db
SECRET_KEY=change-this-secret-key
JWT_SECRET_KEY=change-this-jwt-secret-in-production
JWT_ACCESS_TOKEN_EXPIRE_MINUTES=60
```

| Variable                          | Required | Default                              | Description                        |
|-----------------------------------|----------|--------------------------------------|------------------------------------|
| `GROQ_API_KEY`                    | **Yes**  | —                                    | From https://console.groq.com/keys |
| `DATABASE_URL`                    | No       | `sqlite+aiosqlite:///./career.db`    | SQLite file path                   |
| `SECRET_KEY`                      | No       | insecure default                     | App secret key                     |
| `JWT_SECRET_KEY`                  | No       | insecure default                     | Signs JWT tokens — change in prod  |
| `JWT_ACCESS_TOKEN_EXPIRE_MINUTES` | No       | `60`                                 | Token lifetime in minutes          |

---

## Installation

### Backend

```bash
cd backend

# Create and activate virtual environment (recommended)
python -m venv venv
venv\Scripts\activate          # Windows
# source venv/bin/activate     # macOS / Linux

# Install dependencies
pip install -r requirements.txt

# Configure environment
copy .env.example .env
# Edit .env and add your GROQ_API_KEY

# Start the server
python run.py
# Backend runs at: http://localhost:8000
# Interactive docs at: http://localhost:8000/docs
```

### Frontend

```bash
cd frontend

npm install

# Optional: set backend URL (defaults to http://localhost:8000)
# echo VITE_API_URL=http://localhost:8000 > .env.local

npm run dev
# Frontend runs at: http://localhost:5173
```

---

## How to Run Tests

```bash
cd backend

# Run all tests with verbose output
python -m pytest tests/ -v

# Run a specific test file
python -m pytest tests/test_auth.py -v
python -m pytest tests/test_api.py -v
python -m pytest tests/test_database.py -v

# Run with short traceback
python -m pytest tests/ -v --tb=short
```

Tests use an **in-memory SQLite database** — they never touch `career.db`.

### Test Coverage

| Test File           | Tests | Coverage area                                           |
|---------------------|-------|---------------------------------------------------------|
| `test_auth.py`      | 20    | Registration, login, JWT encode/decode, password hashing, protected routes |
| `test_api.py`       | 11    | Chat endpoints, history API, PDF export, health check   |
| `test_database.py`  | 7     | ORM models, relationships, constraints, isolation       |
| **Total**           | **38**| All pass ✅                                             |

---

## Example API Requests

### Register

```bash
curl -X POST http://localhost:8000/api/auth/register \
  -H "Content-Type: application/json" \
  -d '{"name": "Alice", "email": "alice@example.com", "password": "StrongPass1"}'
```

Response:
```json
{
  "access_token": "eyJhbGc...",
  "token_type": "bearer",
  "user_name": "Alice",
  "user_email": "alice@example.com"
}
```

### Login

```bash
curl -X POST http://localhost:8000/api/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email": "alice@example.com", "password": "StrongPass1"}'
```

### Get My Profile

```bash
curl http://localhost:8000/api/auth/me \
  -H "Authorization: Bearer <your_token_here>"
```

### Chat (authenticated, DB-persisted)

```bash
curl -X POST http://localhost:8000/api/chat \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer <your_token_here>" \
  -d '{"session_id": "my-session-1", "message": "I want to become a data scientist"}'
```

### Get History

```bash
curl http://localhost:8000/api/history \
  -H "Authorization: Bearer <your_token_here>"
```

### Export PDF

```bash
curl -X POST http://localhost:8000/api/export-pdf \
  -H "Content-Type: application/json" \
  -d '{"content": "Month 1: Learn Python...", "title": "My Roadmap", "filename": "roadmap.pdf"}' \
  --output roadmap.pdf
```

---

## Password Requirements

Passwords must be:
- At least **8 characters**
- Contain at least **one uppercase letter**
- Contain at least **one digit**

---

## Project Structure

```
AiCareerCoachClean-main/
├── backend/
│   ├── app/
│   │   ├── config.py          # Settings (env vars, JWT config)
│   │   ├── database.py        # Async SQLAlchemy engine + session
│   │   ├── dependencies.py    # get_db(), get_current_user()
│   │   ├── main.py            # FastAPI app + router mounting
│   │   ├── models.py          # User & ChatHistory ORM + Pydantic schemas
│   │   ├── routers/
│   │   │   ├── auth.py        # /api/auth/* endpoints
│   │   │   ├── chat.py        # /api/chat with optional auth
│   │   │   ├── history.py     # /api/history/* (auth required)
│   │   │   └── pdf.py         # DB-based PDF export (session history)
│   │   └── services/
│   │       ├── auth_service.py  # hash_password, verify_password, JWT utils
│   │       ├── llm_service.py   # Groq API wrapper
│   │       └── pdf_services.py  # ReportLab PDF generation
│   ├── tests/
│   │   ├── conftest.py        # Test fixtures (in-memory DB, AsyncClient)
│   │   ├── test_auth.py       # Authentication tests (20 tests)
│   │   ├── test_api.py        # API endpoint tests (11 tests)
│   │   └── test_database.py   # ORM / DB constraint tests (7 tests)
│   ├── .env.example
│   ├── pytest.ini
│   ├── requirements.txt
│   └── run.py
└── frontend/
    └── src/
        ├── App.jsx            # Routes + GuestRoute auth guard
        ├── pages/
        │   ├── LoginPage.jsx
        │   ├── RegisterPage.jsx
        │   ├── ChatPage.jsx
        │   ├── Home.jsx
        │   ├── FeaturesPage.jsx
        │   └── AboutPage.jsx
        ├── store/
        │   ├── authStore.js   # Zustand auth state (token, user, persisted)
        │   └── chatStore.js   # Zustand chat state
        ├── services/
        │   └── api.js         # All API calls (chat, PDF, auth, history)
        └── components/
            └── Navbar.jsx     # Auth-aware nav (login/logout/username)
```

---

## Features

- Real-time career debate with Groq LLM (Llama 3.1 8B)
- Secure user registration and login (JWT + bcrypt)
- Personal debate history — each user sees only their own sessions
- Anonymous access still works for quick debates (no account required)
- Hindi language support (AI auto-detects and responds in kind)
- PDF roadmap export
- Responsive design (mobile + desktop)
- 38 automated backend tests covering auth, API, and database layers

---

## License

MIT License — free to use, modify, and share.

Made with ❤️ by ADITI
