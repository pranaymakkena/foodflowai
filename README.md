# FoodFlow AI

**Predict Smarter. Prepare Better. Waste Less.**

FoodFlow AI forecasts how much of each dish a kitchen will sell and turns that forecast into a preparation plan: plates per dish and kilograms, litres or pieces of each ingredient. Kitchens then record what was actually sold and thrown away, and the next forecast learns from it.

Core workflow: **Predict → Prepare → Serve → Record → Learn → Optimize.**

This repository is the hackathon edition. It contains only the features in the FoodFlow AI abstract. (FoodFlow AI is a FoodSavo product; the legal pages name the business, FoodSavo.)

## What is in the app

| Abstract | Where in the app |
|---|---|
| Demand signals: history | **Import data** (CSV/Excel item sales, meal logs) and **Quick entry** |
| Demand signals: day, meal, festivals, weather | Built into the forecast model (weekday, meal period, national and state festivals, weather) |
| Demand signals: events, expected guests | **Local events**, and **Busy day / promo** on the Today screen |
| Menu information | **Recipes**: 35 Indian starter dishes with recipes, plus any dish you add |
| AI forecast: expected demand, range, confidence | **Forecast**: per dish and day, with a low–high range and data-quality label |
| Preparation plan: quantities, safety buffer | **Prep list**: plates per dish (forecast plus buffer) and the ingredient totals |
| Feedback: actual, waste | **Kitchen mode** (Make today, Thrown away, Sold today), **Waste**, optional photo scan |
| Learning | Backtests on every run; XGBoost is used only when it beats the baseline. Accuracy and drift are shown on Forecast |
| Impact | **Money saved** (waste cost before and after) and **Reports** |
| Scalability | Multiple stores, **All stores** overview, staff logins per store |

Kitchen mode uses big picture buttons in English, Hindi, Telugu and Spanish, works offline and can read screens aloud.

### Any Indian dish

The prep plan does not hard-code rice, curry or chapatis. Each dish has a recipe per plate (for example Chicken Biryani: basmati rice, chicken, curd, biryani masala…). The plan multiplies forecast plates by the recipe, so it works for biryani, dosa, idli, thali, naan, chai or any dish you add on the Recipes page.

Example from the demo store (simulated data): Chicken Biryani forecast 111.6 plates → plan 120 plates; the day's totals include 32.7 kg basmati rice, 24 kg chicken and 14 l cooking oil.

## How the forecast works

- Per dish, per day, per meal period, from the store's own sales.
- Features: weekday, recent lags and rolling averages, festivals, weather, local events, promotions, trend.
- Festivals: the national calendar plus the store's own state (Ugadi and Rajyotsava in Karnataka, Pongal days in Tamil Nadu, Onam in Kerala, Gudi Padwa in Maharashtra, Durga Puja in West Bengal, Bihu in Assam, ...), from the store's State field. 28 states and union territories have extra days; Telangana and Andhra Pradesh have none in the source data yet. Regenerate with `python backend/scripts/gen_in_regional_holidays.py`.
- Each run backtests XGBoost against simple baselines (same weekday last week, average of the last 4 same weekdays) on up to 8 rolling weekly windows, and uses whichever is more accurate. The score (WAPE, bias) is shown to the user.
- A full forecast run (total plus dine-in, pickup and delivery) takes about 5 seconds per store: the backtest's model fits run in parallel and the per-channel forecasts reuse the method the total's backtest chose.
- New dishes and new stores borrow a similar dish's or store's pattern until they have enough history.
- Stock-outs and closed days are cleaned so they don't drag the forecast down.

## Dates and times

- Every date people see is DD-MM-YYYY: screens, CSV templates, sample files, exports and messages. Times are shown in India time (UTC+5:30), for example `25-12-2026 14:05 IST`.
- Imports read YYYY-MM-DD as written and anything else day first (DD-MM-YYYY, DD/MM/YYYY, DD.MM.YYYY), so `05-11-2026` is 5 November.
- The API and database keep ISO dates (YYYY-MM-DD) and UTC timestamps, which sort and parse safely; only what people see changes.

## Tech

- Frontend: React 18, Tailwind CSS (`frontend/`)
- Backend: Python 3.11, FastAPI, SQLAlchemy, XGBoost, pandas (`backend/`)
- Database: SQLite locally, PostgreSQL in production

## Run it locally

Backend (port 8000):

```powershell
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env        # then set JWT_SECRET (32+ characters); leave payment/POS keys empty
$env:DATABASE_URL="sqlite:///./foodflow_demo.db"
$env:ENVIRONMENT="development"
uvicorn app.main:app --port 8000
```

Frontend (port 3000), in a second terminal:

```powershell
cd frontend
npm ci
npm start
```

The frontend calls `http://localhost:8000` unless `REACT_APP_API_URL` is set.

### Demo data (India, simulated)

With the backend running:

```powershell
python sample_data/make_indian_data.py                   # writes CSVs ending yesterday
python backend/scripts/seed_demo_in.py http://localhost:8000
```

This creates a demo chain (Bengaluru, Hyderabad, Chennai, plus a new Pune outlet) with about 5 months of sales, meal logs, waste records, forecasts and a prep plan. Login: `demo.owner@example.com` / `Spice2026x` (local only; the script refuses non-localhost URLs).

All demo numbers are simulated. They are not real-world accuracy results.

### Optional: waste photo scan

Set `VISION_API_KEY`, `VISION_API_BASE` and `VISION_MODEL` in `backend/.env` (any OpenAI-compatible vision model, for example Gemini's OpenAI endpoint). Without them the scan button is hidden.

## Tests

```powershell
cd backend
python -m pytest tests -q
```
