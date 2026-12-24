"""
Taxes on FoodSavo subscription payments. Plan prices everywhere are shown excluding tax; the tax is added only on the
payment request, so the customer pays (and staff confirm) the tax-inclusive total.

India (GST)
  GST is charged only when FOODSAVO_GSTIN is set: a supplier that is not GST-registered may not collect GST.
  Rate GST_RATE_PCT (18% for software services). Place of supply decides the split: a customer in the same state as
  FOODSAVO_GST_STATE pays CGST + SGST (half each), any other state (or an unknown one) pays IGST.

United States (sales tax)
  Whether software subscriptions are taxable, and at what rate, depends on the customer's state. Set
  US_SALES_TAX_RATES to the states where you collect, e.g. "TX:6.25,NY:4,WA:6.5". Other states pay no sales tax.

All amounts are in minor units (cents / paise) and rounded half up per tax line.
"""
from decimal import ROUND_HALF_UP, Decimal
from typing import Dict, List, Optional

from app.config import settings

# Two-letter codes and spellings accepted for Indian states; GST place of supply is compared on these
IN_STATE_ALIASES = {
    "andhra pradesh": "AP", "arunachal pradesh": "AR", "assam": "AS", "bihar": "BR", "chhattisgarh": "CG", "goa": "GA",
    "gujarat": "GJ", "haryana": "HR", "himachal pradesh": "HP", "jharkhand": "JH", "karnataka": "KA", "kerala": "KL",
    "madhya pradesh": "MP", "maharashtra": "MH", "manipur": "MN", "meghalaya": "ML", "mizoram": "MZ", "nagaland": "NL",
    "odisha": "OD", "orissa": "OD", "punjab": "PB", "rajasthan": "RJ", "sikkim": "SK", "tamil nadu": "TN",
    "telangana": "TS", "tripura": "TR", "uttar pradesh": "UP", "uttarakhand": "UK", "west bengal": "WB",
    "delhi": "DL", "new delhi": "DL", "jammu and kashmir": "JK", "ladakh": "LA", "puducherry": "PY", "pondicherry": "PY",
    "chandigarh": "CH", "andaman and nicobar islands": "AN", "lakshadweep": "LD",
    "dadra and nagar haveli and daman and diu": "DN",
}


def _norm_state(value: Optional[str], market: str) -> Optional[str]:
    v = (value or "").strip()
    if not v:
        return None
    if market == "IN":
        return IN_STATE_ALIASES.get(v.lower(), v.upper()[:2] if len(v) <= 3 else None)
    return v.upper()[:2]


def _pct(amount_minor: int, rate_pct: float) -> int:
    return int((Decimal(amount_minor) * Decimal(str(rate_pct)) / Decimal(100)).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def us_rates() -> Dict[str, float]:
    out = {}
    for part in (settings.US_SALES_TAX_RATES or "").replace(";", ",").split(","):
        if ":" in part:
            st, rate = part.split(":", 1)
            try:
                out[st.strip().upper()] = float(rate)
            except ValueError:
                continue
    return out


def compute(subtotal_minor: int, market: str, customer_state: Optional[str]) -> dict:
    """{subtotal, tax, total (minor units), lines: [{label, rate_pct, amount}], note}."""
    lines: List[dict] = []
    note = ""
    state = _norm_state(customer_state, market)
    if market == "IN":
        rate = float(settings.GST_RATE_PCT or 0)
        if settings.FOODSAVO_GSTIN and rate > 0:
            home = _norm_state(settings.FOODSAVO_GST_STATE, "IN")
            if state and home and state == home:
                half = rate / 2
                lines = [{"label": f"CGST {half:g}%", "rate_pct": half, "amount": _pct(subtotal_minor, half)},
                         {"label": f"SGST {half:g}%", "rate_pct": half, "amount": _pct(subtotal_minor, half)}]
            else:
                lines = [{"label": f"IGST {rate:g}%", "rate_pct": rate, "amount": _pct(subtotal_minor, rate)}]
            note = f"GST charged by FoodSavo, GSTIN {settings.FOODSAVO_GSTIN}."
        else:
            note = "GST not charged: FoodSavo is not registered for GST."
    else:
        rate = us_rates().get(state or "", 0.0)
        if rate > 0:
            lines = [{"label": f"Sales tax ({state}) {rate:g}%", "rate_pct": rate, "amount": _pct(subtotal_minor, rate)}]
        else:
            note = "No sales tax collected for your state." if state else "No sales tax collected."
    tax = sum(l["amount"] for l in lines)
    return {"subtotal": subtotal_minor, "tax": tax, "total": subtotal_minor + tax, "lines": lines, "note": note}
