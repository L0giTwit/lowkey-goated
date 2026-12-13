# SaathRide Web Frontend

Clean, responsive frontend for the **SaathRide** university shared ride coordination platform, visually inspired by `saathi-ride-updated.html` and connected directly to the FastAPI backend (`/api/v1`).

## Running Locally

### Option 1: Served Directly by FastAPI (Recommended — Zero CORS Setup)
Start the backend from `saathride-backend/`:

```bash
uvicorn app.main:app --reload --port 8080
```

Then open **http://localhost:8080/** in your browser (Swagger UI remains at **http://localhost:8080/docs**).

### Option 2: Standalone Static Hosting
Serve `saathride-frontend/` via any static host (e.g., `python -m http.server 3000` or Render Static Site), click **Sign in**, and set the **Backend API Base URL** to your backend URL (e.g., `https://saathride-api.onrender.com`).
