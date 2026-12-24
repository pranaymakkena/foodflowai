# Spice Route Kitchens: Indian test data (simulated)

Three South Indian locations, 150 days ending yesterday. All numbers are simulated (weekday, festival, monsoon and
meal-period patterns plus noise). Do not present them as real results. Regenerate with
`python sample_data/make_indian_data.py` (needs the backend Python packages).

## Fastest: load everything automatically (local only)
```
python sample_data/make_indian_data.py
cd backend
python scripts/seed_demo_in.py http://localhost:8000
```
Sign in as `demo.owner@example.com` / `Spice2026x`. The script refuses to run against anything except localhost.

## By hand in the app
1. Sign up from `foodsavo.com/in` (India is preselected), then add 3 locations:
   Bengaluru - Indiranagar, Hyderabad - Gachibowli, Chennai - T. Nagar.
2. Recipes → **Add Indian dishes** → tick the 16 dishes in `menu.csv` (adds each dish with its recipe).
   Do this for each location. (You can also import `menu.csv` as a Menu, but then dishes have no recipes.)
3. Import Wizard, for each location:

| File | Import type |
|---|---|
| `inventory_<city>.csv` | Inventory (kg, litres, pieces; ₹ prices) |
| `item_sales_<city>.csv` | Item sales |
| `meal_logs_<city>.csv` | Sales (meal logs). Feeds the classic Dashboard and Analytics. Weights are in kg |

4. Forecast → **Update forecast** for each location.
5. Waste: type rows from `manual_entry/waste_log_<city>.csv` on the Waste page (no waste CSV import).

## What each store tests
- Bengaluru: busiest store. Paneer and Basmati Rice start below reorder level.
- Hyderabad: biryani sells ~45% more. Item sales use billing-software headers
  (Bill Date, Item Name, Meal Period, Quantity, Net Amount) to test column mapping.
- Chennai: smallest store. Dosa Batter and Milk start low.
- Diwali and Holi (quieter), Diwali eve, Eid (biryani up), New Year's Eve, national holidays and Sunday breakfast
  rushes, when they fall in the date range. Monsoon months have more rainy days.
- Waste falls over the 150 days, so the ROI page has a baseline to compare against.
