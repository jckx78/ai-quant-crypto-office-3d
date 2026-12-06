# AI QUANT CRYPTO OFFICE 3D

Automated quantitative cryptocurrency market analysis platform powered by live Binance public market data, 10 deterministic analytical AI agents, strict mathematical risk management, paper trading, persistent SQLite/PostgreSQL storage, and an interactive 3D AI command center.

## Quick Start (Local)

### 1. Run Backend (FastAPI on port 8000)
```powershell
cd backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8000
```

### 2. Run Frontend (Next.js on port 3000)
```powershell
cd frontend
npm run start
```
*(Or run `.\start-app.ps1` from the project root to launch both in separate windows, then open `http://localhost:3000`.)*

### 3. Access from Phone on Same Wi-Fi
Because `frontend/src/lib/api.ts` automatically falls back to the active browser hostname on port `8000`:
- Add your laptop's LAN origin to `CORS_ORIGINS` (for example `CORS_ORIGINS="http://localhost:3000,http://192.168.1.10:3000"`).
- Open `http://<YOUR_LAPTOP_IP>:3000` on your phone.

### 4. Cloud Deployment (24/7 Always-On)
1. **Database (PostgreSQL):** Create a free PostgreSQL database on Neon or Supabase and copy its connection URL (`DATABASE_URL`). The backend automatically normalizes `postgres://` / `postgresql://` to `postgresql+asyncpg://`.
2. **Backend (`backend/`):** Deploy the `backend/` directory using `backend/Dockerfile` (`backend/railway.toml` and root `render.yaml` are included) on an always-on host (Railway, Fly.io, or VPS). Set:
   - `DATABASE_URL=<your-postgresql-url>`
   - `CORS_ORIGINS=https://<your-frontend-domain>`
   - `BINANCE_REST_BASE_URL=https://data-api.binance.vision`
   - `BINANCE_WS_BASE_URL=wss://data-stream.binance.vision`
3. **Frontend (`frontend/`):** Deploy the `frontend/` directory to Vercel or Netlify and set:
   - `NEXT_PUBLIC_API_BASE_URL=https://<your-backend-domain>`
   - `NEXT_PUBLIC_WS_BASE_URL=wss://<your-backend-domain>`

### 5. Run Tests
```powershell
cd backend
.\.venv\Scripts\pytest.exe -v
```
