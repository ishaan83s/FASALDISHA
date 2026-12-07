# Local Setup & Verification Guide

## Prerequisites
- Python 3.11+
- Node.js 18+ / npm

---

## 1. Backend Setup

```bash
cd backend

# 1. Create and activate Python virtual environment
python3 -m venv .venv
source .venv/bin/activate   # Windows PowerShell: .\.venv\Scripts\Activate.ps1

# 2. Configure environment variables (optional: set DATA_GOV_API_KEY for live AGMARKNET ingestion)
cp .env.example .env

# 3. Install dependencies
pip install -r requirements.txt

# 4. Run automated test suite
PYTHONPATH=. pytest tests -v

# 5. (Optional) Refresh live AGMARKNET Pune Onion & Tomato spot quotes
python -m scripts.refresh_mandi_prices --commodities onion tomato

# 6. Start Backend FastAPI Server
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

Backend will be accessible at: `http://localhost:8000`
API Docs (Swagger): `http://localhost:8000/docs`
Health check: `http://localhost:8000/health`
Live weather check: `http://localhost:8000/weather/live?latitude=18.52&longitude=73.85&stateId=maharashtra&districtId=pune`

---

## 2. Frontend Setup

```bash
cd frontend

# 1. Install dependencies
npm install

# 2. Configure VITE_API_URL in frontend/.env for local backend
# VITE_API_URL=http://127.0.0.1:8000

# 3. Run lint, UI regression tests, and build
npm run lint
npm test
npm run build

# 4. Start development server
npm run dev
```

Frontend will be accessible at: `http://localhost:5173`
