from datetime import date

from app.markets import holiday_flags, holiday_name, state_code, use_market, use_region


def test_state_festivals_are_added_for_the_stores_state_only():
    ugadi, pongal = date(2026, 3, 19), date(2026, 1, 15)
    assert holiday_name(ugadi, "IN") is None                      # not a national holiday
    assert holiday_name(ugadi, "IN", region="KA") == "Ugadi"
    assert holiday_name(ugadi, "IN", region="TN") is None
    assert holiday_name(pongal, "IN", region="TN") == "Pongal"
    with use_market("IN"), use_region("Karnataka"):
        assert holiday_name(ugadi) == "Ugadi"
        assert holiday_flags(date(2026, 3, 18))["is_holiday_eve"] is True      # the eve counts too
    with use_market("IN"):
        assert holiday_name(ugadi) is None                         # no store region outside the block
    # National days are unchanged; a state's own name for the same day wins
    assert holiday_name(date(2026, 1, 26), "IN", region="KA") == "Republic Day"
    assert "Tamil New Year" in holiday_name(date(2026, 4, 14), "IN", region="TN")
    # US stores never use the Indian state calendar
    assert holiday_name(ugadi, "US", region="KA") is None


def test_telangana_festivals_from_the_state_list():
    # Not in the `holidays` package; added from Telangana's 2026 holiday list (scripts/gen_in_regional_holidays.py)
    assert holiday_name(date(2026, 10, 18), "IN", region="TS") == "Saddula Bathukamma"
    assert holiday_name(date(2026, 8, 10), "IN", region="TS") == "Bonalu"
    with use_market("IN"), use_region("Telangana"):              # the store's State field, as the forecast passes it
        assert holiday_name(date(2026, 3, 19)) == "Ugadi"
    assert holiday_name(date(2026, 10, 18), "IN", region="KA") is None


def test_state_names_map_to_codes():
    assert state_code("Karnataka") == "KA" and state_code(" tamil nadu ") == "TN"
    assert state_code("Telangana") == "TS" and state_code("TG") == "TS" and state_code("KA") == "KA"
    assert state_code("Atlantis") is None and state_code(None) is None and state_code("") is None


def test_day_strip_shows_the_regional_festival():
    from app.ml.day_context import DayContext
    with use_market("IN"), use_region("Kerala"):
        dc = DayContext({})
        dc.mark_targets([date(2026, 8, 25)])
        info = dc.info(date(2026, 8, 25))
    assert info["is_holiday"] and "Onam" in info["holiday_name"]
