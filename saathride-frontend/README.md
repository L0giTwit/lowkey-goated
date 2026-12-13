# SaathRide Web Frontend

Frontend UI for the **SaathRide** university shared ride coordination platform, hosted separately (e.g. on **Vercel**) and connected to the FastAPI backend API (e.g. on **Render**).

## Vercel Deployment (Connected to Render Backend)

`vercel.json` proxies `/api/*` and `/health` to `https://saathride-api.onrender.com` on the same origin so there are zero CORS issues.

In Vercel Project Settings:
- **Framework Preset:** `Other`
- **Root Directory:** `saathride-frontend`
- **Build Command:** *(empty)*
- **Output Directory:** `.`

## Running Locally

1. Start the API backend in `saathride-backend/`:
   ```bash
   uvicorn app.main:app --reload --port 8080
   ```
2. Serve `saathride-frontend/` on port `3000`:
   ```bash
   cd saathride-frontend
   python -m http.server 3000
   ```
3. Open **http://localhost:3000** (it connects automatically to `http://localhost:8080`).
