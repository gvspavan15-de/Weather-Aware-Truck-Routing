# Spotter RouteGuard — Weather-Aware Truck Routing

Full-stack **React (TypeScript + Vite + Leaflet) + Django (DRF)** web application that helps truck drivers choose the safest route based on **weather**, **load weight**, and **travel time**.

## Key Features Implemented

1. **3-Route Corridor Generation**: Uses the public OSRM routing API with automatic perpendicular detour waypoints (and smooth fallback corridor curves if offline) to always deliver 3 distinct route options.
2. **ETA-Synced Checkpoint Weather Sampling**: Samples every **10 / 25 / 50 miles** along each route using the truck's calculated ETA and queries **Open-Meteo** hourly wind, rain, and snowfall forecasts.
3. **Exact Risk & Load Weight Rules**:
   - **Wind**: `<25` Low, `25–34` Moderate, `35–44` High, `45–54` Severe, `≥55` No Travel
   - **Rain**: `<0.10` Low, `0.10–0.25` Moderate, `0.25–0.50` High, `0.50–1.00` Severe, `>1.00` No Travel
   - **Snow**: `<0.5` Low, `0.5–1.0` Moderate, `1.0–2.0` High, `2.0–3.0` Severe, `>3.0` No Travel
   - **Load Rules**:
     - `≥55 mph` → **No Travel** for any load
     - `45–54 mph + >30,000 lb` → **No Travel**
     - `35–44 mph + >40,000 lb` → **Severe**
4. **Route Recommendation Ranking**: Fewest No Travel / Severe miles → Fewest High miles → Lowest average risk → Shortest travel time. Highlights **Safest Recommended** vs **Shortest Distance** side-by-side.
5. **Interactive Map & 0–48h Weather Heatmap**: Leaflet map with clickable risk-colored checkpoint popups, play/pause 0–48 hour forecast slider, and layer switchers (**Risk / Wind / Rain / Snow**).
6. **Proactive Risk Email Alerts**: Automatically emails drivers at their registered email address when upcoming High, Severe, or No Travel risk is detected, recommending safer routes and safety precautions. Works out-of-the-box with in-app HTML preview + console logging, and sends real SMTP email once `EMAIL_HOST_USER` / `EMAIL_HOST_PASSWORD` are set in `backend/.env`.
7. **Authentication & Trip History**: Full Sign In / Register / Profile / Logout backed by Django Token Auth and saved `RouteAnalysis` history.

## Running Locally

### Backend (Django on http://127.0.0.1:8000)
```powershell
cd backend
python manage.py migrate
python manage.py runserver 8000
```

### Frontend (React + Vite on http://localhost:5173)
```powershell
cd frontend
npm install
npm run dev
```

### Run Backend Tests
```powershell
cd backend
python manage.py test routing
```

## Optional SMTP Email Configuration

Copy `backend/.env.example` to `backend/.env` and provide your SMTP credentials (for example, Gmail App Password) to send real outbound emails. Without SMTP credentials, every generated alert email is still logged safely and viewable in the **Email Alerts** tab with zero errors.
