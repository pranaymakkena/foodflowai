from datetime import date, timedelta

from tests.conftest import register
from tests.test_india import india, make_in_location


def _sales(client, org, loc_id, rows):
    res = client.post("/sales/items", json={"location_id": loc_id, "rows": rows}, headers=org["headers"])
    assert res.status_code == 200, res.text


def _row(d, dish, qty, channel, daypart="dinner"):
    return {"sale_date": d.isoformat(), "menu_item_name": dish, "quantity": qty, "revenue": qty * 100,
            "channel": channel, "daypart": daypart}


def test_offline_online_split_filters_and_access(client):
    org = india(client, "Split Kitchens")
    blr = make_in_location(client, org, "Bengaluru - Koramangala")
    hyd = make_in_location(client, org, "Hyderabad - Madhapur", city="Hyderabad", state="Telangana", zip_code="500081")
    d1, d2 = date.today() - timedelta(days=1), date.today() - timedelta(days=2)
    _sales(client, org, blr["id"], [
        _row(d1, "Chicken Biryani", 10, "DINE_IN"), _row(d1, "Chicken Biryani", 5, "PICKUP"),
        _row(d1, "Chicken Biryani", 20, "DELIVERY_3PD"), _row(d2, "Masala Dosa", 8, "DINE_IN", "breakfast"),
    ])
    _sales(client, org, hyd["id"], [_row(d1, "Chicken Biryani", 7, "ALL")])
    h = org["headers"]

    r = client.get("/sales-overview?days=7", headers=h)
    assert r.status_code == 200, r.text
    o = r.json()
    t = o["totals"]
    assert t["by_mode"]["offline"]["qty"] == 23 and t["by_mode"]["online"]["qty"] == 20
    assert t["by_mode"]["untagged"]["qty"] == 7 and t["qty"] == 50
    assert t["by_mode"]["online"]["revenue"] == 2000 and t["revenue"] == 5000
    assert abs(t["online_share"] - 20 / 43) < 1e-3 and abs(t["tagged_share"] - 43 / 50) < 1e-3
    assert t["branches_selected"] == 2 and t["branches_with_sales"] == 2
    assert o["currency"] == "INR" and len(o["daily"]) == 7
    day1 = next(x for x in o["daily"] if x["date"] == d1.isoformat())
    assert day1["qty"] == {"offline": 15, "online": 20, "untagged": 7}
    assert [b["name"] for b in o["branches"]] == ["Bengaluru - Koramangala", "Hyderabad - Madhapur"]
    assert o["branches"][1]["online_share"] is None                     # nothing tagged: no share is guessed
    labels = {c["channel"]: (c["label"], c["mode"]) for c in o["by_channel"]}
    assert labels["DELIVERY_3PD"] == ("Delivery apps", "online") and labels["PICKUP"][1] == "offline"
    assert labels["ALL"] == ("Not tagged", "untagged")
    assert o["dishes"][0]["name"] == "Chicken Biryani" and o["dishes"][0]["total_qty"] == 42
    assert [p["daypart"] for p in o["dayparts"]] == ["breakfast", "dinner"]
    assert set(o["filters"]["cities"]) == {"Bengaluru", "Hyderabad"}

    # Filters: one branch, one city
    one = client.get(f"/sales-overview?days=7&location_ids={hyd['id']}", headers=h).json()
    assert one["totals"]["qty"] == 7 and [b["id"] for b in one["branches"]] == [hyd["id"]]
    assert len(one["filters"]["branches"]) == 2                          # the picker still lists every branch
    city = client.get("/sales-overview?days=7&city=bengaluru", headers=h).json()
    assert city["totals"]["qty"] == 43 and city["totals"]["branches_selected"] == 1

    # Another organization sees none of it, even with this org's branch ids
    other = register(client, "Other Chain")
    x = client.get(f"/sales-overview?days=7&location_ids={blr['id']},{hyd['id']}", headers=other["headers"]).json()
    assert x["totals"]["qty"] == 0 and x["branches"] == [] and x["filters"]["branches"] == []

    assert client.get("/sales-overview?location_ids=abc", headers=h).status_code == 400
    assert client.get("/sales-overview?days=400&start=2026-01-01&end=2027-03-01", headers=h).status_code == 400
