"""Camera waste scan: scale reading, portions, unknown items dropped, and the endpoint (vision API mocked)."""
import json

import httpx
import pytest

from app import waste_vision as wv
from tests.conftest import register
from tests.test_core import make_location

JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 100 + b"\xff\xd9"
DISHES = {1: {"id": 1, "name": "Dal Makhani", "serving_size": 250}, 2: {"id": 2, "name": "Naan", "serving_size": 3}}
INGS = {9: {"id": 9, "name": "Rice", "unit": "kg"}}


def test_scale_reading_wins_and_is_split():
    raw = {"scale": {"value": 2.0, "unit": "kg"}, "items": [
        {"kind": "dish", "id": 1, "portions": 4, "weight": 1.0, "weight_unit": "kg", "confidence": 0.9, "reason": "overproduction"},
        {"kind": "ingredient", "id": 9, "weight": 1.0, "weight_unit": "kg", "confidence": 0.6, "reason": "nonsense"},
        {"kind": "dish", "id": 77, "portions": 1, "confidence": 0.99},          # not on this store's menu
    ]}
    out = wv.interpret(raw, DISHES, INGS)
    assert out["scale_read"] and out["scale_lbs"] == pytest.approx(4.409, abs=0.01)
    assert [(i["name"], i["method"]) for i in out["items"]] == [("Dal Makhani", "scale"), ("Rice", "scale")]
    assert out["items"][0]["lbs"] == pytest.approx(2.205, abs=0.01)             # half each (1 kg + 1 kg guesses)
    assert out["items"][0]["reason"] == "overproduction" and out["items"][1]["reason"] is None


def test_without_scale_portions_then_guess():
    raw = {"scale": {"value": None, "unit": None}, "items": [
        {"kind": "dish", "id": 1, "portions": 2, "confidence": 0.8},                 # 2 x 250 g
        {"kind": "dish", "id": 2, "portions": 3, "confidence": 0.7},                 # 3 x 3 oz
        {"kind": "ingredient", "id": 9, "weight": 500, "weight_unit": "g", "confidence": 0.7},
        {"kind": "ingredient", "id": 9, "weight": 9, "weight_unit": "kg"},          # duplicate: ignored
    ]}
    out = wv.interpret(raw, DISHES, INGS)
    by = {i["name"]: i for i in out["items"]}
    assert by["Dal Makhani"]["method"] == "portions" and by["Dal Makhani"]["lbs"] == pytest.approx(500 / 453.592, abs=0.01)
    assert by["Naan"]["lbs"] == pytest.approx(9 / 16, abs=0.01)
    assert by["Rice"]["method"] == "estimate" and by["Rice"]["lbs"] == pytest.approx(1.102, abs=0.01)
    assert len(out["items"]) == 3
    # An unreadable or silly scale number is ignored
    assert wv.interpret({"scale": {"value": 5000, "unit": "kg"}, "items": []}, DISHES, INGS)["scale_read"] is False
    assert wv.to_lbs("abc", "kg") is None and wv.to_lbs(1, "stone") is None


def test_scan_endpoint(client, monkeypatch):
    from app.config import settings
    from app.routers import waste_scan
    org = register(client, "Scan Co")
    loc = make_location(client, org)
    h = org["headers"]
    assert client.get("/waste-scan/status", headers=h).json()["enabled"] is False
    files = {"file": ("bin.jpg", JPEG, "image/jpeg")}
    assert client.post(f"/waste-scan?location_id={loc['id']}", files=files, headers=h).status_code == 503

    monkeypatch.setattr(settings, "VISION_API_KEY", "sk-test")
    assert client.post(f"/waste-scan?location_id={loc['id']}", files=files, headers=h).status_code == 409   # no menu
    assert client.post("/menu/", json={"name": "Main", "location_id": loc["id"], "items": [
        {"dish_name": "Dal Makhani", "serving_size": 250, "selling_price": 5, "cost_per_serving": 1}]}, headers=h).status_code == 200
    dal = client.get(f"/menu/location/{loc['id']}/items", headers=h).json()[0]
    seen = {}

    def handler(request: httpx.Request):
        seen["body"] = json.loads(request.content)
        seen["auth"] = request.headers["authorization"]
        answer = {"scale": {"value": 1.4, "unit": "kg"},
                  "items": [{"kind": "dish", "id": dal["id"], "portions": 5, "confidence": 0.85, "reason": "overproduction"}],
                  "note": "Dal in a steel tray on the scale"}
        return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps(answer)}}]})

    monkeypatch.setattr(waste_scan, "TRANSPORT", httpx.MockTransport(handler))
    r = client.post(f"/waste-scan?location_id={loc['id']}", files=files, headers=h)
    assert r.status_code == 200, r.text
    out = r.json()
    assert out["items"][0]["name"] == "Dal Makhani" and out["items"][0]["method"] == "scale"
    assert out["items"][0]["lbs"] == pytest.approx(1.4 * 2.20462, abs=0.01)
    content = seen["body"]["messages"][0]["content"]
    assert "Dal Makhani" in content[0]["text"] and content[1]["image_url"]["url"].startswith("data:image/jpeg;base64,")
    assert seen["auth"] == "Bearer sk-test"
    # Nothing was saved by the scan itself
    assert client.get(f"/waste/?location_id={loc['id']}", headers=h).json() == []
    # Not a photo / too big / provider down
    assert client.post(f"/waste-scan?location_id={loc['id']}", files={"file": ("x.jpg", b"<html>", "image/jpeg")},
                       headers=h).status_code == 415
    assert client.post(f"/waste-scan?location_id={loc['id']}", files={"file": ("x.jpg", JPEG + b"0" * (5 * 1024 * 1024), "image/jpeg")},
                       headers=h).status_code == 413
    monkeypatch.setattr(waste_scan, "TRANSPORT", httpx.MockTransport(lambda req: httpx.Response(500)))
    assert client.post(f"/waste-scan?location_id={loc['id']}", files=files, headers=h).status_code == 502


def test_plainer_retry_and_readable_provider_errors(monkeypatch):
    from app.config import settings
    monkeypatch.setattr(settings, "VISION_API_KEY", "sk-test")
    seen = []

    def picky(request: httpx.Request):
        body = json.loads(request.content)
        seen.append(body)
        if "response_format" in body:                      # a provider that rejects the strict options
            return httpx.Response(400, json={"error": {"message": "Unknown field response_format"}})
        answer = {"scale": {"value": None, "unit": None}, "items": [], "note": "ok"}
        return httpx.Response(200, json={"choices": [{"message": {"content": "```json\n" + json.dumps(answer) + "\n```"}}]})

    out = wv.call_model(JPEG, "image/jpeg", "p", transport=httpx.MockTransport(picky))
    assert out["note"] == "ok" and len(seen) == 2
    assert "response_format" in seen[0] and "response_format" not in seen[1] and seen[1]["max_tokens"] >= 4096
    assert "detail" not in seen[1]["messages"][0]["content"][1]["image_url"]

    def limited(request):
        return httpx.Response(429, json={"error": {"message": "Quota exceeded for metric generate_content_free_tier"}})
    with pytest.raises(wv.VisionError) as e:
        wv.call_model(JPEG, "image/jpeg", "p", transport=httpx.MockTransport(limited))
    assert "429" in str(e.value) and "free plan" in str(e.value) and "Quota exceeded" in str(e.value)
    assert "sk-test" not in str(e.value)

    def empty(request):                                    # a thinking model that used up its room: no text came back
        return httpx.Response(200, json={"choices": [{"message": {"content": None}, "finish_reason": "length"}]})
    with pytest.raises(wv.VisionError) as e:
        wv.call_model(JPEG, "image/jpeg", "p", transport=httpx.MockTransport(empty))
    assert "VISION_MODEL" in str(e.value) and "finish reason: length" in str(e.value)


def test_reply_reading_and_thinking_setting(monkeypatch):
    from app.config import settings
    monkeypatch.setattr(settings, "VISION_API_KEY", "k")
    # JSON inside fences, with words around it, as a list of parts, and a stray brace before it
    assert wv.parse_json_reply('Here you go:\n```json\n{"items": [], "note": "a {b}"}\n```\nHope it helps') == {"items": [], "note": "a {b}"}
    assert wv.parse_json_reply('{oops} then {"x": 1}') == {"x": 1}
    assert wv.parse_json_reply("no json here") is None and wv.parse_json_reply("") is None
    assert wv._reply_text({"choices": [{"message": {"content": [{"type": "text", "text": '{"a":'}, {"type": "text", "text": "1}"}]}}]}) == '{"a":1}'
    # Google's endpoint gets a low thinking level by default; others get nothing unless asked
    monkeypatch.setattr(settings, "VISION_REASONING_EFFORT", "")
    monkeypatch.setattr(settings, "VISION_API_BASE", "https://generativelanguage.googleapis.com/v1beta/openai")
    assert wv._body(JPEG, "image/jpeg", "p", True)["reasoning_effort"] == "low"
    assert "reasoning_effort" not in wv._body(JPEG, "image/jpeg", "p", False)
    monkeypatch.setattr(settings, "VISION_API_BASE", "https://api.openai.com/v1")
    assert "reasoning_effort" not in wv._body(JPEG, "image/jpeg", "p", True)
    monkeypatch.setattr(settings, "VISION_REASONING_EFFORT", "off")
    monkeypatch.setattr(settings, "VISION_API_BASE", "https://generativelanguage.googleapis.com/v1beta/openai")
    assert "reasoning_effort" not in wv._body(JPEG, "image/jpeg", "p", True)

    # An answer that is unusable at first is retried plainly with more room, and then accepted
    calls = []

    def flaky(request: httpx.Request):
        body = json.loads(request.content)
        calls.append(body)
        if len(calls) < 3:
            return httpx.Response(200, json={"choices": [{"message": {"content": ""}, "finish_reason": "length"}]})
        return httpx.Response(200, json={"choices": [{"message": {"content": 'ok {"items": [], "note": "third time"}'}}]})

    out = wv.call_model(JPEG, "image/jpeg", "p", transport=httpx.MockTransport(flaky))
    assert out["note"] == "third time" and [c["max_tokens"] for c in calls] == [4096, 4096, 8192]
    assert "response_format" in calls[0] and "response_format" not in calls[1]


def test_noodles_are_not_forced_onto_beef():
    """A new account only has starter items. A different food must be reported as seen, never matched to the nearest one."""
    dishes = {}
    ings = {3: {"id": 3, "name": "Ground Beef", "unit": "lb"}, 4: {"id": 4, "name": "Pork Ribs", "unit": "lb"}}
    # The model slipped: gave the beef id but named the food it actually saw
    raw = {"scale": {"value": None, "unit": None}, "unmatched": ["noodles"], "items": [
        {"kind": "ingredient", "id": 3, "name": "noodles", "weight": 0.1, "weight_unit": "lb", "confidence": 0.9},
        {"kind": "ingredient", "id": 4, "name": "Pork Ribs", "weight": 0.1, "weight_unit": "lb", "confidence": 0.3}]}
    out = wv.interpret(raw, dishes, ings)
    assert out["items"] == [] and out["unmatched"] == ["noodles", "Pork Ribs"]       # low confidence is "seen", not matched
    # ... but a clear match still works, even when the id is written 'ingredient 3' and the group is wrong
    ok = wv.interpret({"items": [{"kind": "dish", "id": "ingredient 3", "name": "ground beef", "weight": 2, "weight_unit": "lb",
                                  "confidence": 0.9}]}, dishes, ings)
    assert [(i["kind"], i["name"], i["lbs"]) for i in ok["items"]] == [("ingredient", "Ground Beef", 2.0)]
    # With no id at all, an exact or clearly agreeing name is enough; a different food is not
    named = wv.interpret({"items": [{"kind": "ingredient", "name": "Pork ribs", "confidence": 0.8},
                                    {"kind": "ingredient", "name": "spaghetti", "confidence": 0.8}]}, dishes, ings)
    assert [i["name"] for i in named["items"]] == ["Pork Ribs"] and named["unmatched"] == ["spaghetti"]
    assert wv.names_agree("Chicken Biryani", "biryani") and not wv.names_agree("noodles", "Ground Beef")
    # A weight guessed from the picture alone is left blank unless the model is fairly sure; a portion count is used
    low = wv.interpret({"items": [{"kind": "ingredient", "id": 3, "name": "Ground Beef", "weight": 3, "weight_unit": "lb",
                                   "confidence": 0.55}]}, dishes, ings)
    assert low["items"][0]["method"] == "estimate" and low["items"][0]["lbs"] is None
    sure = wv.interpret({"items": [{"kind": "ingredient", "id": 3, "name": "Ground Beef", "weight": 3, "weight_unit": "lb",
                                    "confidence": 0.8}]}, dishes, ings)
    assert sure["items"][0]["lbs"] == 3.0
    # The prompt tells the model not to pick the closest item
    prompt = wv.build_prompt([], list(ings.values()))
    assert "Never pick the closest entry" in prompt and "noodles are not beef" in prompt
