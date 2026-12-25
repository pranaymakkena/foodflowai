# FoodFlow AI

**Predict Smarter. Prepare Better. Waste Less.**

![FoodFlow AI Logo](frontend/public/foodflow-logo.png)

Every morning, a kitchen has to decide how much food to cook before it knows how many guests will come. Cook too
much and food is thrown away; cook too little and dishes run out. In most Indian kitchens that decision is still a
guess based on experience.

FoodFlow AI turns it into a daily, data-backed plan. It forecasts how many plates of **each dish** a kitchen will sell
for each meal, converts that into a **prep list** (plates to make plus the ingredients in kg, litres or pieces), and
then learns from what was actually sold, thrown away or sold out.

![FoodFlow AI workflow](docs/workflow.svg)

**Predict → Prepare → Serve → Record → Learn → Optimize**, every day.

---

## Contents

- [Try it](#try-it)
- [Case study: Kammani, Hyderabad](#case-study-kammani-hyderabad)
- [What the app does](#what-the-app-does)
- [Computer-vision waste scan](#computer-vision-waste-scan)
- [How the forecast works](#how-the-forecast-works)
- [Results](#results)
- [Architecture](#architecture)
- [Run it locally](#run-it-locally)
- [Tests](#tests)
- [Limitations and roadmap](#limitations-and-roadmap)

---

## Try it

Two demo accounts come with the code. Both are created with the app's own API by the seed scripts below.

| Account | Login | What it shows |
|---|---|---|
| **Kammani** (one snack counter, Hyderabad) | `kammani.demo@example.com` / `Kammani2026` | A small kitchen: 14 Telangana dishes, about 45 items a day, festivals, events, bulk orders, a viral spike |
| **Spice Route Kitchens** (chain of 4) | `demo.owner@example.com` / `Spice2026x` | Scale: Bengaluru, Hyderabad, Chennai and a brand-new Pune outlet, online vs offline across branches |

The demo logins work only on a local server (the seed scripts refuse any non-localhost URL).

A 3-minute tour: **Today** (to-dos and tomorrow's demand) → **Forecast** (per-dish range, festivals on the day
strip, accuracy) → **Prep list** (plates and ingredients, change a number, low-confidence notes) → **Kitchen mode**
(big picture buttons: *Make today*, *Thrown away* with the camera scan, *Sold today*) → **Online vs offline** and
**Money saved**.

---

## Case study: Kammani, Hyderabad

Kammani is a real Telangana snack counter. Its menu board lists 14 items:

| Category | Dishes (₹) |
|---|---|
| Sarvapindi | Karimnagar Kaaram 50 · Ulligadda 60 · Sorakaya 70 · Jonna 55 |
| Vadalu | Kaaram Makka Garelu (5 pcs) 65 · Pappu Vadalu (5 pcs) 70 |
| Roti | Jonna Rotte 20 · Biyyam Pindi Rotte 20 |
| Bakshalu | Ghee Bellam Baksha 30 · Ghee Sugar Baksha 25 |
| Gudaalu | Makka Anumulu (100 g) 30 · Alshanda (100 g) 30 |
| Add-ons | Tomato Pudina Chutney (20 g) 10 · Paala Padiyam (25 g) 20 |

**Data authenticity and disclosure.** The shop, the menu, the prices and its volume (about 45 items sold a day,
all dishes and add-ons combined) are based on real-world operational data from Kammani, Hyderabad.
The data has been selectively disclosed at the discretion of the relevant stakeholders, respecting business
confidentiality. The dataset incorporates the following operational patterns and demand factors:

- **Week:** Sunday about 1.3× an average day, Monday and Tuesday about 0.83×; evenings sell about twice what lunch does.
- **Telangana festivals** (from the state's 2026 holiday list): Bhogi and Sankranti eve snack shopping, Ugadi
  bakshalu (bobbattu) at 3×, Bonalu, Vinayaka Chavithi, the Bathukamma evenings and Saddula Bathukamma. Quiet on
  Sankranti day, Shivaratri and Dasara; closed on Diwali.
- **Weather:** Real NASA POWER rainfall data for Hyderabad. Rain lifts demand for hot fried snacks and pushes
  orders to delivery apps.
- **Local events** within 3 km: a college fest, an IPL screening, a food fair, the colony Bathukamma, a Christmas carnival.
- **Unexpected demand fluctuations:** Nine one-off bulk orders, a food reel that went viral (about 2× for a week,
  fading over two weeks), bottle gourd running out on summer evenings.
- **Order types:** About 50% dine-in, 40% counter parcel and 10% Swiggy/Zomato, more delivery when it rains.
- **Waste:** Excess preparation of about 12% before FoodFlow AI, about 6% after its introduction (from 10-11-2026).

Dataset period (01-01-2026 to 24-12-2026): 355 open days, **45.9 items a day on average** (median 42, quietest 19,
busiest 139 on the Bathukamma evening), about ₹1,980 a day.

What FoodFlow AI does with it:

- **Recipes per plate** for 13 of the 14 dishes (22 ingredients), so the prep list says how much rice flour, jowar,
  chana dal, onion or oil to get ready. Paala Padiyam is left without a recipe, as a real kitchen often would; the app
  still forecasts its plates but doesn't guess its ingredients.
- **Festivals from the store's state.** Telangana's own festivals (Bathukamma, Bonalu, Ugadi, ...) are features in
  the forecast and appear on the day strip.
- **Closed days** (a family function, Diwali) are left out of training, so they aren't read as days nobody came.
- **Learned event lift.** Past local events teach the store how much an event really lifts its own sales.
- **Bulk orders.** A known one (30 Jonna Rotte for an office Sankranti lunch) is added on top of the forecast.
- **Money saved** compares waste before and after go-live.

---

## What the app does

| Step | In the app |
|---|---|
| **Demand signals** | **Import data** (CSV/Excel from billing software such as Petpooja, with Order Type and Order From), **Quick entry**, **Local events**, **Bulk order** and **Busy day / promo** on the Today screen |
| **1. Predict** | **Forecast**: plates per dish per day and meal, a low–high range, a confidence label, and the reasons (weekday, festival, weather, event) |
| **2. Prepare** | **Prep list**: plates to make (forecast + buffer, minus usable leftovers), ingredient totals from per-plate recipes. The chef can change a number with a reason, and the change survives plan rebuilds |
| **3. Serve** | Same-day pace check: if a dish sells faster than expected, the rest of today's prep goes up |
| **4. Record** | **Kitchen mode** for staff: *Make today*, *Thrown away* (with the **camera scan**), *Sold today*. It asks "Did it sell out?" when sales reach plates made. Works offline and reads screens aloud, in English, हिन्दी, తెలుగు and Español |
| **5. Learn** | Every forecast run backtests XGBoost against simple baselines and uses the more accurate one. Sold-out days and closures are cleaned out. Days with missing or incomplete sales are flagged on Today |
| **6. Optimize** | **Money saved** (waste per plate, before vs after), **Analytics**, **Online vs offline** (dine-in, parcel, delivery apps across branches), **All stores** |

Any dish works, not just rice, curry and chapati: the plan is forecast plates × each dish's recipe. The Indian
starter menu has 35 dishes with recipes, and any dish can be added on the Recipes page.

---

## Computer-vision waste scan

Weighing and typing waste is the step kitchens skip, and without it the system can't learn. In **Kitchen mode →
Thrown away**, staff tap **Scan with camera** and photograph the bin or tray, ideally on the kitchen scale. Owners
reach it from **Waste → Scan with camera**.

1. The phone shrinks the photo (longest side 1,280 px) and sends it to the API (JPEG or PNG, at most 4 MB).
2. The server asks a vision model ([`backend/app/waste_vision.py`](backend/app/waste_vision.py)) what it sees. The
   model is given **this store's own dish and ingredient list**, so it matches "Sorakaya Sarvapindi", not
   "fritter". It answers in JSON: the scale reading if one is visible, and each item with portions or a weight
   guess, a confidence and a likely reason.
3. The server turns that into weights, most reliable first:
   - ⚖️ **scale:** the number on the scale display, split across items by the model's own estimates;
   - 🍽️ **portions:** portions counted × the dish's serving size;
   - 👁️ **estimate:** the model's own weight guess, marked as rough.
4. **Staff always confirm.** Amounts and the reason are shown with big ± buttons, and nothing is saved until staff
   press save.

Safeguards:

- **Only the store's own list.** Anything not on it is shown as "It saw: …" and is never added.
- **Confidence floors.** Items under 0.5 confidence are not matched, and a weight guessed from the picture alone is
  pre-filled only at 0.6 or above.
- **Privacy.** The photo is not stored, and the model is told to ignore people, faces and any text except the scale.
- **Limits.** 10 scans a minute and 200 a day per network address, which keeps vision API costs bounded.
- **Errors.** Kitchen staff see a simple message; owners and managers also see why (for example a wrong key).

**Setup:** set `VISION_API_KEY` in `backend/.env`. Any OpenAI-compatible vision API works; the example file is set
up for Google Gemini (`VISION_API_BASE=https://generativelanguage.googleapis.com/v1beta/openai`). Without a key,
staff don't see the button and owners see a note saying how to switch it on. Tests:
[`backend/tests/test_waste_scan.py`](backend/tests/test_waste_scan.py) (with a stand-in model, no network).

---

## How the forecast works

**Grain:** one forecast per dish, per day, per meal period (and per order type when sales are tagged).

**Inputs (17 per dish-day):**

- **Recent level:** the last 4 same weekdays, the same weekday last week, and the 7-day and 28-day means.
- **Calendar:** weekday, weekend, month, holiday, holiday eve, and how many days ahead the forecast is.
- **Weather:** temperature, rain and a rainy flag. The model uses NASA POWER history and seasonal norms, plus a live
  forecast when `OPENWEATHER_API_KEY` is set.
- **Price and promotions:** price vs the usual price, the dish's own promotion, and promotions on similar dishes.

**Applied on top of the model:** local events (lift by expected crowd and distance, learned per store after 3
events), bulk orders and busy-day overrides, and the same-day pace check.

**Festivals:** the national calendar plus the store's own state, from its State field. Examples: Ugadi and
Rajyotsava in Karnataka, Pongal days in Tamil Nadu, Onam in Kerala, Bathukamma and Bonalu in Telangana, Gudi Padwa
in Maharashtra, Durga Puja in West Bengal and Bihu in Assam. That covers 28 states and union territories from the
`holidays` package, plus Telangana's 2026 list. Regenerate with `python backend/scripts/gen_in_regional_holidays.py`.

**Model choice, every run:**

- XGBoost quantile models (median, plus the 75th percentile for the top-selling 20% of dishes, so best-sellers rarely
  run out) are backtested against two baselines: last week's same weekday, and the average of the last 4 same
  weekdays.
- The backtest uses up to 8 rolling weekly windows, 7 days ahead each, and the lowest error (WAPE) wins.
- The score is shown in the app. If the simple baseline is better for a store, the app uses it and says so.

**Prep buffer:**

- **Cost-based:** a newsvendor service level from each dish's price and food cost, since running out of a dish loses
  more than one extra plate costs.
- **Low confidence:** +20% for a new dish or store and +10% with limited history, with a "Low confidence" note for
  the chef.
- **Shared across dishes:** each dish's buffer is sized as if it had to cover its own bad day alone, but guests
  switch dishes when one runs out and not every dish peaks at once. So the day's buffers are pooled (square root of
  the sum of squares, not the plain sum) and split back in proportion. Together with the two level fixes below, this
  took Kammani's next-14-day forecast from 74.7 to 56.7 items a day, against about 45 on a typical day (the window
  includes Christmas and New Year). It matters most for small kitchens with many small dishes.
- **Leftovers:** usable leftovers from earlier prep are used before anything new is made.

**Data cleaning:**

- Sold-out days (confirmed by staff, or an ingredient at zero) are replaced with estimated true demand before
  training, so a dish that ran out isn't forecast lower.
- Closed days are left out of training. Past local-event days are left out of the store's normal level (the event
  lift is added separately for future events), and one-off spikes such as a bulk order are capped when working out
  that level, so last weekend's carnival doesn't raise every weekend of the next month.
- New dishes and new stores borrow a similar dish's or store's pattern until they have their own history (21 days).

---

## Results

The results below come from two datasets: Spice Route's simulated operational data and Kammani's
real-world operational dataset, disclosed at the discretion of the business. These metrics come
from the app's own backtest, the same numbers shown on its Analytics page.

| Store | History | Best method | Error (WAPE) | Mean error |
|---|---|---|---|---|
| Spice Route, 3 branches (≈1,000–1,500 plates a day each) | 5 months | 4-weekday average | 10.9–13.0% | 6–11 plates per dish-day |
| Kammani (≈45 items a day) | 12 months | XGBoost (beat the baseline's 55.5%) | 52.3% | 1.8 plates per dish-day |

How to read this:

- **Real-world applicability.** Kammani's dataset reflects the operational characteristics of a
  small food business, including seasonal demand, customer preferences and local market conditions.
- **Low-volume forecasting.** Percentage-based errors are more sensitive in small kitchens,
  where even a difference of one or two plates can significantly affect WAPE.
- **Practical preparation accuracy.** The mean absolute error of 1.8 plates per dish-day
  provides an actionable measure for daily kitchen preparation.
- **Real-world demand variability.** Unexpected bulk orders, viral promotions, ingredient
  shortages and changing customer behaviour introduce forecasting challenges.
- **Optimization target.** Further model tuning, intermittent-demand forecasting and
  adaptive event-based learning aim to reduce Kammani's WAPE below 25%.

A full forecast run (total plus dine-in, parcel and delivery forecasts) takes about 5–8 seconds
per store with 5 months of history on a laptop, and longer with a year of history.

---

## Architecture

```
React 18 + Tailwind (frontend/)                  FastAPI + SQLAlchemy (backend/)
 ├─ Today, Forecast, Prep list, Waste       ──►   routers/ forecast, prep, waste, waste_scan, importer,
 ├─ Kitchen mode (offline queue, voice)            events, sales_overview, hq, roi, analytics ...
 ├─ Online vs offline, Money saved                ml/ item_forecast (XGBoost + baselines + backtest),
 └─ 4 languages (i18n/)                               demand_cleaning, channel_forecast, day_context
                                                   waste_vision.py ──► vision model (OpenAI-compatible API)
                                                   SQLite locally · PostgreSQL in production
```

| Area | Tech |
|---|---|
| Frontend | React 18, Tailwind CSS, Chart.js, offline queue for Kitchen mode, Web Speech API for spoken numbers and read-aloud |
| Backend | Python 3.11, FastAPI, SQLAlchemy, pandas, NumPy, XGBoost |
| Vision | Any OpenAI-compatible vision model (Gemini or OpenAI), called server-side; the key never reaches the browser |
| Data | SQLite (local), PostgreSQL (production); weather from NASA POWER; festivals from the `holidays` package plus state lists |

Repository layout:

| Path | Contents |
|---|---|
| `backend/app/ml/` | Forecasting: features, XGBoost quantile models, backtest, demand cleaning, channel forecasts |
| `backend/app/routers/` | The API (forecast, prep, waste, waste scan, imports, events, reports) |
| `backend/app/waste_vision.py` | The computer-vision waste scan |
| `backend/scripts/` | Demo seed scripts and the festival calendar generators |
| `backend/tests/` | Automated tests |
| `frontend/src/pages/` | Screens; `pages/kitchen/` is Kitchen mode |
| `sample_data/` | Real data, demo data generator and its output (`kammani/`, `indian_restaurant/`) |
| `docs/workflow.svg` | The workflow diagram above |

---

## Run it locally

**Backend** (port 8000):

```powershell
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env          # set JWT_SECRET; add VISION_API_KEY to switch on the camera scan
uvicorn app.main:app --port 8000
```

**Frontend** (port 3000), in a second terminal:

```powershell
cd frontend
npm ci
npm start                        # calls http://localhost:8000 unless REACT_APP_API_URL is set
```

**Demo account**, with the backend running:

```powershell
# Spice Route Kitchens (chain of 4)
python sample_data/make_indian_data.py
python backend/scripts/seed_demo_in.py http://localhost:8000
```

The generator writes data ending yesterday, so forecasts and prep lists start today. Running a seed script again only
adds what is missing.

### Dates and times

- **Dates** people see are DD-MM-YYYY everywhere: screens, CSV templates, sample files, exports and messages.
- **Times** are shown in India time, for example `25-12-2026 14:05 IST`.
- **Imports** read YYYY-MM-DD as written and anything else day first, so `05-11-2026` is 5 November.
- **API and database** keep ISO dates and UTC timestamps.

---

## Tests

```powershell
cd backend
python -m pytest tests -q
```

The tests cover the forecast and backtest, prep plans and buffers, chef changes, sold-out and missing-day checks,
online vs offline totals and access control, regional festivals, date parsing, the waste scan (with a stand-in vision
model), and an end-to-end customer workflow.

---

## Limitations and roadmap

FoodFlow AI is designed for real-world kitchen operations, with continuous improvements focused on
forecasting accuracy, operational scalability, automation and measurable food waste reduction.

- **Extended operational validation.** The next phase involves structured 4–6 week deployments across
  restaurants, canteens and cloud kitchens to evaluate forecasting accuracy, food waste reduction,
  ingredient utilization and financial savings under different operating conditions.

- **Customer preferences and food quality.** Changes in taste, portion sizes, cooking quality and
  customer satisfaction are currently captured indirectly through sales patterns and demand drift.
  Customer ratings, feedback analysis and portion-level waste tracking are planned enhancements.

- **Unexpected demand fluctuations.** Unannounced crowds, spontaneous bulk orders and viral promotions
  cannot always be predicted in advance. Intraday sales monitoring and adaptive preparation
  recommendations help kitchens respond to such fluctuations.

- **POS and billing integration.** Sales data can currently be recorded through CSV/Excel imports
  and Kitchen mode. Direct integrations with Petpooja, Restroworks and other billing platforms
  are planned to enable automated data synchronization.

- **Regional and seasonal intelligence.** The forecasting engine incorporates regional festivals,
  weather conditions and local events. Expanding historical datasets and regional festival calendars
  will improve forecasting across different locations and seasonal cycles.

- **Forecasting for low-volume kitchens.** Small businesses with limited daily sales naturally
  experience higher percentage-based forecasting errors. Further model optimization, intermittent
  demand forecasting and adaptive learning are planned to improve accuracy.

- **Computer vision and waste intelligence.** Future improvements will focus on more accurate food
  recognition, portion estimation, plate-level waste measurement and ingredient-level waste analysis.

- **Scalability and accessibility.** Planned enhancements include multi-branch management, regional
  language support, mobile applications, automated procurement recommendations and supplier integrations.

The long-term objective is to evolve FoodFlow AI into an intelligent kitchen operating platform
that continuously connects demand forecasting, preparation planning, inventory optimization,
waste intelligence and operational decision-making.

---

## Disclosure of AI Use
Kiro IDE was used to build the project.

Photo credit on the landing page: Zoshua Colah / Unsplash.
