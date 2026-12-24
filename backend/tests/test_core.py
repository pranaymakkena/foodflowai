from datetime import date


def make_location(client, org, name="Downtown"):
    res = client.post(
        f"/organizations/{org['org_id']}/locations",
        json={"name": name, "city": "Austin", "state": "TX", "zip_code": "78701",
              "timezone": "America/Chicago"},
        headers=org["headers"],
    )
    assert res.status_code == 200, res.text
    return res.json()


# ---- Auth -------------------------------------------------------------------

def test_signup_login_me(client, org_a):
    res = client.post("/auth/login", json={"email": org_a["email"], "password": "Passw0rdOK"})
    assert res.status_code == 200
    me = client.get("/auth/me", headers=org_a["headers"]).json()
    assert me["organization_id"] == org_a["org_id"]
    assert me["role"] == "owner"


def test_login_wrong_password(client, org_a):
    res = client.post("/auth/login", json={"email": org_a["email"], "password": "WrongPass1"})
    assert res.status_code == 401


def test_password_reset_flow(client, org_a):
    res = client.post("/auth/forgot-password", json={"email": org_a["email"]})
    assert res.status_code == 200
    token = res.json().get("dev_token")
    assert token, "non-production env should expose dev token"

    bad = client.post("/auth/reset-password", json={"token": token, "new_password": "weak"})
    assert bad.status_code == 400

    ok = client.post("/auth/reset-password", json={"token": token, "new_password": "NewPassw0rd"})
    assert ok.status_code == 200
    assert client.post("/auth/login", json={"email": org_a["email"], "password": "NewPassw0rd"}).status_code == 200

    # token is single use
    again = client.post("/auth/reset-password", json={"token": token, "new_password": "Another1Pass"})
    assert again.status_code == 400


def test_forgot_password_unknown_email_does_not_leak(client):
    res = client.post("/auth/forgot-password", json={"email": "nobody@example.com"})
    assert res.status_code == 200
    assert "dev_token" not in res.json()


# ---- Locations / hierarchy --------------------------------------------------

def test_multiple_locations_and_regions(client, org_a):
    region = client.post(f"/organizations/{org_a['org_id']}/regions",
                         json={"name": "Texas"}, headers=org_a["headers"])
    assert region.status_code == 200
    l1 = make_location(client, org_a, "Austin 1")
    l2 = make_location(client, org_a, "Austin 2")
    listing = client.get(f"/organizations/{org_a['org_id']}/locations", headers=org_a["headers"]).json()
    assert {l["id"] for l in listing} >= {l1["id"], l2["id"]}
    overview = client.get(f"/organizations/{org_a['org_id']}/overview", headers=org_a["headers"]).json()
    assert overview["active_location_count"] >= 2
    assert overview["region_count"] == 1


# ---- Tenant isolation -------------------------------------------------------

def test_cannot_access_other_org_locations(client, org_a, org_b):
    loc = make_location(client, org_a)
    # B reads A's org endpoints
    assert client.get(f"/organizations/{org_a['org_id']}/locations", headers=org_b["headers"]).status_code == 403
    assert client.get(f"/organizations/{org_a['org_id']}/locations/{loc['id']}", headers=org_b["headers"]).status_code == 403
    # B creates location in A
    assert client.post(f"/organizations/{org_a['org_id']}/locations", json={"name": "x"},
                       headers=org_b["headers"]).status_code == 403
    # B reads A's regions / overview
    assert client.get(f"/organizations/{org_a['org_id']}/regions", headers=org_b["headers"]).status_code == 403
    assert client.get(f"/organizations/{org_a['org_id']}/overview", headers=org_b["headers"]).status_code == 403


def test_waste_isolation(client, org_a, org_b):
    loc_a = make_location(client, org_a)
    created = client.post("/waste/", json={
        "location_id": loc_a["id"], "item_name": "Chicken", "waste_lbs": 4.0,
        "waste_cost": 14.0, "reason": "spoilage",
    }, headers=org_a["headers"])
    assert created.status_code == 200, created.text
    rec_id = created.json()["id"]

    # B cannot log waste against A's location
    assert client.post("/waste/", json={
        "location_id": loc_a["id"], "item_name": "x", "waste_lbs": 1.0, "reason": "other",
    }, headers=org_b["headers"]).status_code == 404
    # B cannot see or delete A's records
    assert client.get("/waste/", headers=org_b["headers"]).json() == []
    assert client.delete(f"/waste/{rec_id}", headers=org_b["headers"]).status_code == 404
    # A still sees it
    summary = client.get("/waste/summary", headers=org_a["headers"]).json()
    assert summary["total_waste_lbs"] == 4.0
    assert summary["total_waste_cost_usd"] == 14.0


def test_waste_invalid_reason_rejected(client, org_a):
    loc = make_location(client, org_a)
    res = client.post("/waste/", json={"location_id": loc["id"], "item_name": "x",
                                       "waste_lbs": 1, "reason": "bogus"}, headers=org_a["headers"])
    assert res.status_code == 400


def test_inventory_and_purchasing_isolation(client, org_a, org_b):
    loc_a = make_location(client, org_a)
    res = client.get(f"/purchasing/recommendations?location_id={loc_a['id']}", headers=org_b["headers"])
    assert res.status_code == 404


def test_import_jobs_isolated(client, org_a, org_b):
    assert client.get("/imports/", headers=org_b["headers"]).json() == []


# ---- Roles ------------------------------------------------------------------

def test_unauthenticated_rejected(client):
    assert client.get("/waste/").status_code in (401, 403)
    assert client.get("/roi/summary").status_code in (401, 403)


# ---- Importer ---------------------------------------------------------------

def test_templates_download(client):
    for name in ("sales", "inventory", "menu"):
        res = client.get(f"/importer/templates/{name}")
        assert res.status_code == 200
        assert res.headers["content-type"].startswith("text/csv")
    assert client.get("/importer/templates/nope").status_code == 404


def test_column_auto_detection():
    from app.routers.importer import _detect_mapping
    m = _detect_mapping(["sale_date", "daypart", "covers", "item"], "csv_sales")
    assert m["date"] == "sale_date"
    assert m["meal_type"] == "daypart"
    assert m["actual_count"] == "covers"


def test_sales_import_dedup_and_invalid_rows(client, org_a):
    import pandas as pd
    from app.database import SessionLocal
    from app.routers.importer import _import_sales
    loc = make_location(client, org_a)
    df = pd.DataFrame({
        "d": ["2026-11-01", "2026-11-01", "2026-11-02", "2026-11-03"],
        "m": ["lunch", "lunch", "brunchy??", "dinner"],
        "c": [100, 100, 50, "abc"],
    })
    mapping = {"date": "d", "meal_type": "m", "actual_count": "c"}
    db = SessionLocal()
    try:
        imported, skipped, errors = _import_sales(df, mapping, org_a["org_id"], loc["id"], db)
        db.commit()
    finally:
        db.close()
    assert imported == 1          # only the first lunch row
    assert skipped == 3           # duplicate + unrecognized meal + non-numeric count
    assert len(errors) == 2       # unrecognized meal + non-numeric count are reported, not silently dropped


# ---- ROI --------------------------------------------------------------------

def test_roi_empty_state(client, org_a):
    res = client.get("/roi/summary", headers=org_a["headers"]).json()
    assert res["verified_savings_usd"] is None and res["estimated_savings_usd"] is None
    assert res["roi_pct"] is None
    assert any("No waste recorded" in n for n in res["notes"])
