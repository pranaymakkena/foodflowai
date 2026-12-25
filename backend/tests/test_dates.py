from datetime import date, datetime, timezone

import pandas as pd

from app.markets import fmt_day, fmt_ts_ist
from app.routers.importer import TEMPLATES, parse_day


def test_import_dates_are_read_day_first():
    assert parse_day("05-11-2026") == date(2026, 11, 5)          # 5 November, not 11 May
    assert parse_day("05/11/2026") == date(2026, 11, 5)
    assert parse_day("05.11.2026") == date(2026, 11, 5)
    assert parse_day("2026-11-05") == date(2026, 11, 5)          # ISO still works
    assert parse_day("25-12-2026") == date(2026, 12, 25)
    assert parse_day(pd.Timestamp("2026-11-05")) == date(2026, 11, 5)     # Excel cells
    assert parse_day(datetime(2026, 11, 5, 9, 30)) == date(2026, 11, 5)


def test_templates_use_dd_mm_yyyy():
    for name in ("item_sales", "item_sales_in", "sales"):
        first_row = TEMPLATES[name]["content"].splitlines()[1]
        day = first_row.split(",")[0]
        assert len(day) == 10 and day[2] == "-" and day[5] == "-", (name, day)
        assert parse_day(day) == date(2026, 11, 1)


def test_people_see_dd_mm_yyyy_and_india_time():
    assert fmt_day(date(2026, 12, 25)) == "25-12-2026" and fmt_day("2026-12-25") == "25-12-2026" and fmt_day(None) == ""
    assert fmt_ts_ist(datetime(2026, 12, 25, 8, 35)) == "25-12-2026 14:05 IST"                 # naive = UTC
    assert fmt_ts_ist(datetime(2026, 12, 25, 20, 0, tzinfo=timezone.utc)) == "26-12-2026 01:30 IST"


def test_item_sales_csv_with_dd_mm_yyyy_imports_on_the_right_day(client):
    from datetime import timedelta
    from tests.test_india import _import, india, make_in_location
    org = india(client, "Date Kitchen")
    loc = make_in_location(client, org)
    day = date.today() - timedelta(days=3)
    while day.day > 12:                          # pick a day that is ambiguous in month-first files
        day -= timedelta(days=1)
    csv_text = f"date,menu_item,quantity,daypart,revenue\n{day:%d-%m-%Y},Masala Dosa,40,breakfast,4800\n"
    res, _ = _import(client, org["headers"], "csv_item_sales", "sales.csv", csv_text, loc["id"])
    assert res["rows_imported"] == 1
    rows = client.get(f"/sales/items?location_id={loc['id']}&days=60", headers=org["headers"]).json()
    assert [r["sale_date"] for r in rows if r["menu_item_name"] == "Masala Dosa"] == [day.isoformat()]
