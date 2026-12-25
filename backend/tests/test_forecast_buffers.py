import math
from datetime import date, timedelta

import numpy as np
import pandas as pd

from app.ml.item_forecast import ItemResult, _cap_spikes, origin_stats, share_buffers


def _item(name, preds):
    days = [date(2026, 12, 28) + timedelta(days=i) for i in range(len(preds))]
    return ItemResult(item=name, dates=days, predicted=list(preds), lower=[None] * len(preds), upper=[None] * len(preds),
                      sufficiency="sufficient", history_days=90, explanations=[{} for _ in preds], daypart_share={})


def test_dish_buffers_are_pooled_for_the_day():
    a, b, c = _item("Ulligadda Sarvapindi", [14, 0]), _item("Jonna Rotte", [13, 0]), _item("Chutney", [5, 0])
    m = share_buffers([a, b, c], {"Ulligadda Sarvapindi": [10, 0], "Jonna Rotte": [10, 0], "Chutney": [5, 0]})
    # buffers 4 and 3 -> shared sqrt(16 + 9) = 5, split 4:3; a dish with no buffer and a closed day are unchanged
    assert math.isclose(a.predicted[0], 10 + 4 * 5 / 7, abs_tol=0.01) and math.isclose(b.predicted[0], 10 + 3 * 5 / 7, abs_tol=0.01)
    assert c.predicted == [5, 0] and a.predicted[1] == 0
    assert a.predicted[0] > 10 and a.predicted[0] - 10 > b.predicted[0] - 10      # the bigger buffer stays bigger
    assert m == {"days": 1, "kept_share": round(5 / 7, 3)}
    assert a.explanations[0]["shared_buffer"] == {"own_buffer": 4.0, "after_sharing": round(4 * 5 / 7, 2)}


def test_a_single_buffered_dish_keeps_its_buffer():
    a, b = _item("Biryani", [130]), _item("Raita", [20])
    share_buffers([a, b], {"Biryani": [100], "Raita": [20]})
    assert a.predicted == [130] and b.predicted == [20]


def test_one_off_spikes_do_not_set_the_level():
    hv = np.array([5.0] * 30 + [40.0] + [5.0] * 10)               # a 40-plate bulk order among ~5-plate days
    capped = _cap_spikes(hv)
    assert capped.max() == 8.0 and (capped[hv == 5.0] == 5.0).all()  # cap = max(1.5 x p90, median + 3)
    assert (_cap_spikes(hv[:10]) == hv[:10]).all()                  # too little history: unchanged


def test_past_event_days_are_left_out_of_the_level():
    days = [date(2026, 11, 1) + timedelta(days=i) for i in range(42)]
    s = pd.Series([10.0] * 40 + [30.0, 30.0], index=days)          # last weekend: a carnival nearby
    p = pd.Series([50.0] * 42, index=days)
    event = np.array([d.toordinal() for d in days[-2:]])
    with_event = origin_stats(s, p, days[-1])
    without = origin_stats(s, p, days[-1], event)
    assert without["mean_7"] == 10.0 and with_event["mean_7"] > 10.0
