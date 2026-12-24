"""
Generates 365 days of realistic synthetic meal data for seeding the database.
Now using US units (lbs) instead of metric (kg).
"""
import pandas as pd
import numpy as np
from datetime import date, timedelta
import random


def generate_sample_data(days: int = 365) -> pd.DataFrame:
    random.seed(42)
    np.random.seed(42)

    records = []
    start = date.today() - timedelta(days=days)

    base_counts = {"breakfast": 200, "lunch": 420, "dinner": 310}

    # US menu items by cuisine, chosen per meal period for realism
    # Includes classic American, Tex-Mex, Italian-American, Southern, Asian-American, etc.
    dishes_by_meal = {
        "breakfast": [
            # Classic American
            "Pancakes with Maple Syrup", "Classic Omelette", "French Toast", "Belgian Waffles",
            "Eggs Benedict", "Scrambled Eggs & Toast", "Breakfast Burrito", "Hash Browns",
            # Bagels & Breads
            "Bagel with Cream Cheese", "English Muffin with Jam", "Croissant",
            # Healthy Options
            "Avocado Toast", "Granola Bowl with Berries", "Yogurt Parfait",
            "Fruit Smoothie Bowl", "Egg White Omelette", "Turkey Sausage & Eggs",
            # Southern
            "Biscuits & Gravy", "Chicken Fried Steak & Eggs",
        ],
        "lunch": [
            # Classic American Burgers & Sandwiches
            "Classic Cheeseburger", "Bacon Cheeseburger", "Mushroom Swiss Burger",
            "Grilled Chicken Sandwich", "Crispy Fried Chicken Sandwich", "Philly Cheesesteak",
            "Turkey Club Sandwich", "BLT Sandwich", "Tuna Salad Sandwich",
            # Tex-Mex
            "Beef Tacos (3)", "Chicken Burrito", "Cheese Enchiladas", "Carne Asada Tacos",
            "Chicken Quesadilla", "Chile Relleno", "Burrito Bowl", "Fish Tacos (3)",
            # Pizza
            "Pepperoni Pizza", "Margherita Pizza", "Supreme Pizza", "New York Style Slice",
            # Salads
            "Caesar Salad", "Greek Salad", "Cobb Salad", "Garden Salad",
            # Comfort Food
            "Mac and Cheese", "Meatball Sub", "Italian Sub", "Reuben Sandwich",
            # Southern
            "Fried Chicken Sandwich", "Pulled Pork Sandwich", "Chicken Po' Boy",
            # Asian-American Fusion
            "Teriyaki Chicken Bowl", "Lo Mein Noodles", "Fried Rice with Shrimp",
        ],
        "dinner": [
            # Steaks & Grilled Proteins
            "NY Strip Steak", "Ribeye Steak", "Filet Mignon", "Grilled Salmon",
            "Grilled Chicken Breast", "Pork Chops", "Duck Breast",
            # BBQ & Smoked
            "BBQ Ribs", "Brisket", "Pulled Pork Plate", "Smoked Turkey Breast",
            # Seafood
            "Fish and Chips", "Grilled Halibut", "Shrimp Scampi", "Lobster Tail",
            "Pan Seared Scallops", "Crab Cakes",
            # Italian-American
            "Spaghetti Bolognese", "Fettuccine Alfredo", "Lasagna", "Chicken Parmigiana",
            "Veal Marsala", "Eggplant Parmigiana", "Ravioli in Cream Sauce",
            # American Classics
            "Roast Beef", "Meatloaf", "Fried Chicken", "Country Fried Steak",
            "Pot Roast", "Turkey Meatballs",
            # Tex-Mex Dinner
            "Carne Asada with Rice & Beans", "Chile Relleno Dinner", "Tamales (4)",
            "Enchiladas Verdes", "Carnitas Tacos",
            # Comfort & Specials
            "Chicken & Dumplings", "Beef Stroganoff", "Pork Tenderloin",
            "Stuffed Peppers", "Corned Beef & Cabbage",
        ],
    }

    # Per-diner US prep ratios (lbs) — must match count_to_quantities()
    prep_ratios = {
        "breakfast": {"main": 0.35, "side": 0.15, "starch": 0.25},
        "lunch":     {"main": 0.55, "side": 0.26, "starch": 0.15},
        "dinner":    {"main": 0.60, "side": 0.30, "starch": 0.20},
    }

    for i in range(days):
        d = start + timedelta(days=i)
        dow = d.weekday()
        is_holiday = random.random() < 0.05
        has_event = random.random() < 0.08
        weather = random.choices(
            ["clear", "cloudy", "rainy"], weights=[0.60, 0.25, 0.15]
        )[0]

        for meal in ["breakfast", "lunch", "dinner"]:
            base = base_counts[meal]

            if dow >= 5:
                base = int(base * 0.60)      # weekend dip
            if is_holiday:
                base = int(base * 0.30)      # holiday dip
            if has_event:
                base = int(base * 1.20)      # event boost
            if weather == "rainy":
                base = int(base * 0.85)      # rain dip

            noise = int(np.random.normal(0, base * 0.08))
            actual = max(30, base + noise)

            # How much was prepared (always a bit more than actual) — all in lbs
            prep_factor = random.uniform(1.05, 1.20)
            ratios = prep_ratios[meal]

            main_prep  = round(actual * ratios["main"]   * prep_factor, 1)
            side_prep   = round(actual * ratios["side"]   * prep_factor, 1)
            starch_prep = round(actual * ratios["starch"] * prep_factor, 1)

            # Waste proportional to over-preparation
            waste_factor = (prep_factor - 1.0) * random.uniform(0.5, 1.0)
            main_wasted   = round(main_prep   * waste_factor, 1)
            side_wasted    = round(side_prep    * waste_factor, 1)
            starch_wasted  = round(starch_prep  * waste_factor, 1)

            records.append({
                "date": d,
                "meal_type": meal,
                "day_of_week": dow,
                "is_holiday": is_holiday,
                "has_event": has_event,
                "weather": weather,
                "menu_item": random.choice(dishes_by_meal[meal]),
                "actual_count": actual,
                "predicted_count": None,
                "main_prepared_lbs": main_prep,
                "side_prepared_lbs": side_prep,
                "starch_prepared_lbs": starch_prep,
                "main_wasted_lbs": main_wasted,
                "side_wasted_lbs": side_wasted,
                "starch_wasted_lbs": starch_wasted,
                "total_waste_lbs": round(main_wasted + side_wasted + starch_wasted, 1),
            })

    return pd.DataFrame(records)
