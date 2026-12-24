"""
Waste scan: a photo of the bin or tray (ideally on a kitchen scale) is turned into suggested waste entries.

A vision model (any OpenAI-compatible chat completions API: VISION_API_BASE, VISION_API_KEY, VISION_MODEL) is
shown the photo plus this store's dish and ingredient lists. It answers in JSON: the scale display reading if one
is visible, and which listed dishes or ingredients it sees, with portions or a weight guess, a confidence and a
likely reason. The server keeps only items from the store's own lists and works out the weight:
  1. scale: the number on the scale display. With several items, it is split in proportion to the model's
     own weight (or portion) estimates, else equally.
  2. portions: portions seen x the dish's serving size (grams when above 30, else ounces).
  3. estimate: the model's own weight guess (marked as rough).
Staff check the amounts and the reason before saving; nothing is saved by the scan itself. The photo is not stored.
"""
import base64
import json
import logging
import re
from typing import Dict, List, Optional

import httpx

from app.config import settings

REASONS = ("overproduction", "spoilage", "expiration", "prep_error", "customer_return", "storage", "other")
TO_LBS = {"kg": 2.20462, "g": 0.00220462, "lb": 1.0, "lbs": 1.0, "oz": 0.0625}
MAX_LBS = 200.0
MIN_CONFIDENCE = 0.5          # below this the model is guessing: the food is reported as 'seen', not matched
ESTIMATE_MIN_CONFIDENCE = 0.6   # a weight guessed from the picture alone is pre-filled only above this
MAX_IMAGE_BYTES = 4 * 1024 * 1024
MAGIC = ((b"\xff\xd8\xff", "image/jpeg"), (b"\x89PNG\r\n\x1a\n", "image/png"))


logger = logging.getLogger("uvicorn.error")


class VisionError(Exception):
    pass


def _provider_message(r) -> str:
    """The provider's own error text (never contains our key), shortened, so the owner can see what to fix."""
    try:
        j = r.json()
        j = j[0] if isinstance(j, list) and j else j
        msg = (j.get("error") or {}).get("message") if isinstance(j, dict) else None
    except ValueError:
        msg = None
    return re.sub(r"\s+", " ", str(msg or r.text or ""))[:240]


def enabled() -> bool:
    return bool(settings.VISION_API_KEY)


def sniff(data: bytes) -> Optional[str]:
    for prefix, ctype in MAGIC:
        if data.startswith(prefix):
            return ctype
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return None


def serving_lbs(serving_size: Optional[float]) -> Optional[float]:
    """Same rule as Kitchen mode: serving sizes above 30 are grams, otherwise ounces."""
    if not serving_size or serving_size <= 0:
        return None
    return serving_size / 453.592 if serving_size > 30 else serving_size / 16.0


def to_lbs(value, unit) -> Optional[float]:
    try:
        v = float(value)
    except (TypeError, ValueError):
        return None
    f = TO_LBS.get((unit or "").strip().lower())
    if f is None or v <= 0:
        return None
    return v * f


def build_prompt(dishes: List[dict], ingredients: List[dict]) -> str:
    d = "\n".join(f"- dish {x['id']}: {x['name']}" + (f" (one serving {x['serving_size']:g}{'g' if x['serving_size'] > 30 else 'oz'})" if x.get("serving_size") else "") for x in dishes)
    i = "\n".join(f"- ingredient {x['id']}: {x['name']} (unit {x.get('unit') or '?'})" for x in ingredients)
    return (
        "This photo shows food a restaurant kitchen is throwing away, often in a bin or tray on a kitchen scale.\n"
        "1. If a scale display is visible, read the number and unit exactly as shown (kg, g, lb or oz). If you can't "
        "read it clearly, use null.\n"
        "2. Name every food you can see, in plain words (for example \"noodles\", \"rice\", \"chicken curry\").\n"
        "3. For each food, decide whether it is clearly the same food as one entry in the lists below. Only then add it to "
        "\"items\" with that entry's id (a plain number) and exact name. A different food is NOT a match, even if it is "
        "similar or from the same cuisine: noodles are not beef, rice is not beans. Never pick the closest entry. If no "
        "entry is clearly the same food, put its plain name in \"unmatched\" and leave it out of \"items\". It is fine and "
        "expected for \"items\" to be empty. For a dish, count portions if you can; also give your own weight guess.\n"
        "4. Guess the likely reason from: " + ", ".join(REASONS) + " (or null).\n"
        "Ignore people, faces and text other than the scale. Reply with JSON only:\n"
        '{"scale": {"value": number|null, "unit": "kg"|"g"|"lb"|"oz"|null}, "items": [{"kind": "dish"|"ingredient", '
        '"id": number, "name": string, "portions": number|null, "weight": number|null, "weight_unit": "kg"|"g"|"lb"|"oz"|null, '
        '"confidence": number between 0 and 1, "reason": string|null}], "unmatched": [string], "note": short string}\n\n'
        f"Dishes:\n{d or '- none'}\n\nIngredients:\n{i or '- none'}"
    )


def reasoning_effort() -> str:
    v = (settings.VISION_REASONING_EFFORT or "").strip().lower()
    if v == "off":
        return ""
    if v:
        return v
    return "low" if "generativelanguage.googleapis.com" in (settings.VISION_API_BASE or "") else ""


def _body(image: bytes, ctype: str, prompt: str, strict: bool, tokens: int = 4096) -> dict:
    """strict=True uses every optional setting; strict=False is the plainest request, for providers that reject some."""
    img = {"url": f"data:{ctype};base64,{base64.b64encode(image).decode()}"}
    body = {"model": settings.VISION_MODEL,
            "messages": [{"role": "user", "content": [{"type": "text", "text": prompt},
                                                      {"type": "image_url", "image_url": img}]}],
            # Models that think before answering count that thinking inside this limit, so it must be generous
            "max_tokens": tokens}
    if strict:
        body["response_format"] = {"type": "json_object"}
        body["temperature"] = 0
        img["detail"] = "high"
        if reasoning_effort():
            body["reasoning_effort"] = reasoning_effort()
    return body


def _reply_text(j: dict) -> str:
    """The text of the first answer, whether the provider sends a string or a list of parts."""
    msg = ((j.get("choices") or [{}])[0].get("message")) or {}
    content = msg.get("content")
    if isinstance(content, list):
        content = "".join(p.get("text", "") for p in content if isinstance(p, dict))
    return content if isinstance(content, str) else ""


def parse_json_reply(text: str) -> Optional[dict]:
    """The first JSON object in the text, ignoring code fences and any words before or after it."""
    dec = json.JSONDecoder()
    i = text.find("{")
    while i != -1:
        try:
            obj, _ = dec.raw_decode(text[i:])
            if isinstance(obj, dict):
                return obj
        except ValueError:
            pass
        i = text.find("{", i + 1)
    return None


def call_model(image: bytes, ctype: str, prompt: str, transport=None) -> dict:
    url = settings.VISION_API_BASE.rstrip("/") + "/chat/completions"
    headers = {"Authorization": f"Bearer {settings.VISION_API_KEY}"}
    plans = [(True, 4096), (False, 4096), (False, 8192)]          # careful request, then plain, then plain with more room
    last_text, finish = "", None
    try:
        with httpx.Client(timeout=90, transport=transport) as c:
            for n, (strict, tokens) in enumerate(plans):
                r = c.post(url, json=_body(image, ctype, prompt, strict, tokens), headers=headers)
                if r.status_code == 400 and n == 0:                 # the provider disliked an option: go plainer
                    logger.warning("[WasteScan] provider rejected the request (400): %s", _provider_message(r))
                    continue
                if r.status_code != 200:
                    break
                try:
                    j = r.json()
                except ValueError:
                    j = {}
                last_text, finish = _reply_text(j), ((j.get("choices") or [{}])[0].get("finish_reason"))
                obj = parse_json_reply(last_text)
                if obj is not None:
                    return obj
                logger.warning("[WasteScan] attempt %s gave no usable JSON (finish_reason=%s, %s characters): %s", n + 1,
                               finish, len(last_text), last_text[:200].replace("\n", " "))
    except httpx.HTTPError as exc:
        raise VisionError(f"The photo service could not be reached ({type(exc).__name__}).")
    if r.status_code != 200:
        msg = _provider_message(r)
        logger.error("[WasteScan] provider answered %s: %s", r.status_code, msg)
        hint = {401: " Check VISION_API_KEY.", 403: " The key isn't allowed to use this model or API.",
                404: " Check VISION_MODEL and VISION_API_BASE.",
                429: " The free plan's limit was reached; wait a minute or use a paid key."}.get(r.status_code, "")
        raise VisionError(f"The photo service answered {r.status_code}.{hint}" + (f" ({msg})" if msg else ""))
    seen = re.sub(r"\s+", " ", last_text)[:160]
    raise VisionError("The photo service answered, but with no usable result "
                      f"(finish reason: {finish or 'unknown'}; it said: {seen or 'nothing'}). "
                      "Try again, or choose a different VISION_MODEL.")


def _norm(s) -> str:
    return re.sub(r"[^a-z0-9\u0900-\u0dff]+", " ", str(s or "").lower()).strip()


def names_agree(a, b) -> bool:
    """Same food by name: equal, one inside the other, or sharing a word of 4+ letters ('chicken biryani' / 'biryani')."""
    na, nb = _norm(a), _norm(b)
    if not na or not nb:
        return False
    if na == nb or (min(len(na), len(nb)) >= 3 and (na in nb or nb in na)):
        return True
    return bool({w for w in na.split() if len(w) >= 4} & {w for w in nb.split() if len(w) >= 4})


def _resolve(it: dict, dishes: Dict[int, dict], ingredients: Dict[int, dict]):
    """(kind, id, ref) for one item from the model, or None. The id may be written 'dish 12' and the group may be
    wrong, but when the model also gives a name, it must agree with the entry's name (so an id slip can't turn
    noodles into beef). Ids repeat between dishes and ingredients, so the other group is tried only with a name."""
    kind = str(it.get("kind") or "").lower()
    kind = "dish" if kind.startswith(("dish", "menu")) else "ingredient" if kind.startswith("ingr") else ""
    groups = {"dish": dishes, "ingredient": ingredients}
    name = str(it.get("name") or "").strip()
    m = re.search(r"\d+", str(it.get("id") if it.get("id") is not None else ""))
    if m:
        iid = int(m.group(0))
        for k in ([kind] if kind else []) + ([k for k in groups if k != kind] if name else []):
            ref = groups[k].get(iid)
            if ref is not None and (not name or names_agree(name, ref["name"])):
                return k, iid, ref
    if name:                                              # no usable id: exact name, then a name that clearly agrees
        for k in ([kind] if kind else []) + [k for k in groups if k != kind]:
            for iid, ref in groups[k].items():
                if _norm(ref["name"]) == _norm(name):
                    return k, iid, ref
        for k in ([kind] if kind else []) + [k for k in groups if k != kind]:
            for iid, ref in groups[k].items():
                if names_agree(name, ref["name"]):
                    return k, iid, ref
    return None


def interpret(raw: dict, dishes: Dict[int, dict], ingredients: Dict[int, dict]) -> dict:
    """Keep only clear matches, work out weights in pounds and say how each weight was found."""
    scale = raw.get("scale") or {}
    scale_lbs = to_lbs(scale.get("value"), scale.get("unit"))
    if scale_lbs is not None and scale_lbs > MAX_LBS:
        scale_lbs = None
    items, seen = [], set()
    unmatched = [str(u)[:60] for u in (raw.get("unmatched") or []) if isinstance(u, (str, int, float)) and str(u).strip()]
    for it in raw.get("items") or []:
        if not isinstance(it, dict):
            continue
        try:
            conf = max(0.0, min(1.0, float(it.get("confidence", 0.5))))
        except (TypeError, ValueError):
            conf = 0.5
        hit = _resolve(it, dishes, ingredients)
        if hit is None or conf < MIN_CONFIDENCE:
            label = str(it.get("name") or "").strip()
            if label:
                unmatched.append(label[:60])
            continue
        kind, iid, ref = hit
        if (kind, iid) in seen:
            continue
        seen.add((kind, iid))
        try:
            portions = float(it["portions"]) if it.get("portions") is not None else None
        except (TypeError, ValueError):
            portions = None
        if portions is not None and not 0 < portions <= 500:
            portions = None
        guess = to_lbs(it.get("weight"), it.get("weight_unit"))
        by_portion = portions * serving_lbs(ref.get("serving_size")) if (kind == "dish" and portions and serving_lbs(ref.get("serving_size"))) else None
        reason = it.get("reason") if it.get("reason") in REASONS else None
        items.append({"kind": kind, "id": iid, "name": ref["name"], "portions": portions, "guess_lbs": guess,
                      "portion_lbs": by_portion, "confidence": round(conf, 2), "reason": reason,
                      "serving_size": ref.get("serving_size")})
    if scale_lbs is not None and items:
        weights = [i["guess_lbs"] or i["portion_lbs"] or 0 for i in items]
        total = sum(weights)
        for i, w in zip(items, weights):
            i["lbs"], i["method"] = scale_lbs * (w / total if total > 0 else 1 / len(items)), "scale"
    else:
        for i in items:
            if i["portion_lbs"]:
                i["lbs"], i["method"] = i["portion_lbs"], "portions"
            elif i["guess_lbs"]:
                # A weight guessed from the picture alone is a rough guess: leave it blank unless the model is fairly sure
                i["lbs"] = i["guess_lbs"] if i["confidence"] >= ESTIMATE_MIN_CONFIDENCE else None
                i["method"] = "estimate"
            else:
                i["lbs"], i["method"] = None, "unknown"
    for i in items:
        if i["lbs"] is not None:
            i["lbs"] = round(min(MAX_LBS, i["lbs"]), 3)
        for k in ("guess_lbs", "portion_lbs"):
            i.pop(k)
    items.sort(key=lambda x: -x["confidence"])
    return {"scale_lbs": round(scale_lbs, 3) if scale_lbs is not None else None,
            "scale_read": scale_lbs is not None, "items": items, "unmatched": list(dict.fromkeys(unmatched))[:8],
            "note": str(raw.get("note") or "")[:300]}
