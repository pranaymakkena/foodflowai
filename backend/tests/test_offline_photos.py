"""Offline resend safety (Idempotency-Key) and dish photos."""
from datetime import date

from tests.conftest import register
from tests.test_core import make_location

JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 200 + b"\xff\xd9"


def _waste(client, h, loc, key=None, **kw):
    body = {"location_id": loc["id"], "item_name": "Rice", "item_type": "ingredient", "waste_lbs": 1.5,
            "reason": "spoilage", "waste_date": date.today().isoformat(), **kw}
    headers = dict(h, **({"Idempotency-Key": key} if key else {}))
    return client.post("/waste/", json=body, headers=headers)


def test_resend_with_same_key_saves_once(client, org_b):
    org = register(client, "Offline Co")
    loc = make_location(client, org)
    h = org["headers"]
    first = _waste(client, h, loc, key="kitchen-0001-abcdef")
    again = _waste(client, h, loc, key="kitchen-0001-abcdef")
    assert first.status_code == 200 and again.status_code == 200
    assert again.json()["id"] == first.json()["id"] and again.headers.get("Idempotent-Replay") == "true"
    assert len(client.get(f"/waste/?location_id={loc['id']}", headers=h).json()) == 1
    # A new key is a new entry; no key behaves as before
    assert _waste(client, h, loc, key="kitchen-0002-abcdef").json()["id"] != first.json()["id"]
    _waste(client, h, loc)
    assert len(client.get(f"/waste/?location_id={loc['id']}", headers=h).json()) == 3
    # Same key on another path is refused; a bad key is refused
    r = client.post("/guest-feedback", json={"location_id": loc["id"], "rating": 4, "taste": "great",
                                             "quality": "excellent"}, headers=dict(h, **{"Idempotency-Key": "kitchen-0001-abcdef"}))
    assert r.status_code == 422
    assert _waste(client, h, loc, key="bad key!").status_code == 400
    # A failed try is not remembered, so the fixed request goes through with the same key
    assert _waste(client, h, loc, key="kitchen-0003-abcdef", waste_lbs="lots").status_code == 422
    assert _waste(client, h, loc, key="kitchen-0003-abcdef").status_code == 200
    # Keys belong to one user: another organization using the same key saves its own entry
    loc_b = make_location(client, org_b, "Other")
    rb = _waste(client, org_b["headers"], loc_b, key="kitchen-0001-abcdef")
    assert rb.status_code == 200 and rb.json()["id"] != first.json()["id"]


def test_dish_photos(client, org_b):
    org = register(client, "Photo Co")
    loc = make_location(client, org)
    h = org["headers"]
    assert client.post("/menu/", json={"name": "Main", "location_id": loc["id"], "items": [
        {"dish_name": "Dal", "serving_size": 8, "selling_price": 5, "cost_per_serving": 1}]}, headers=h).status_code == 200
    dal = client.get(f"/menu/location/{loc['id']}/items", headers=h).json()[0]
    assert dal["photo_url"] is None
    up = client.put(f"/menu/items/{dal['id']}/photo", files={"file": ("dal.jpg", JPEG, "image/jpeg")}, headers=h)
    assert up.status_code == 200, up.text
    url = up.json()["photo_url"]
    assert client.get(f"/menu/location/{loc['id']}/items", headers=h).json()[0]["photo_url"] == url
    pic = client.get(url)                                   # no login needed for <img>
    assert pic.status_code == 200 and pic.content == JPEG and pic.headers["content-type"] == "image/jpeg"
    assert "immutable" in pic.headers["cache-control"]
    # Wrong kind, too big, other organization
    assert client.put(f"/menu/items/{dal['id']}/photo", files={"file": ("x.jpg", b"<svg onload=alert(1)>", "image/jpeg")},
                      headers=h).status_code == 415
    assert client.put(f"/menu/items/{dal['id']}/photo", files={"file": ("x.jpg", JPEG + b"0" * 310_000, "image/jpeg")},
                      headers=h).status_code == 413
    assert client.put(f"/menu/items/{dal['id']}/photo", files={"file": ("x.jpg", JPEG, "image/jpeg")},
                      headers=org_b["headers"]).status_code == 404
    # A new photo gets a new address; removing it stops the old one
    url2 = client.put(f"/menu/items/{dal['id']}/photo", files={"file": ("dal.jpg", JPEG, "image/jpeg")},
                      headers=h).json()["photo_url"]
    assert url2 != url and client.get(url).status_code == 404
    assert client.delete(f"/menu/items/{dal['id']}/photo", headers=h).json()["photo_url"] is None
    assert client.get(url2).status_code == 404
