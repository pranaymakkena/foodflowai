"""Bugs found in production."""
from datetime import datetime, timedelta, timezone

from tests.conftest import register


def test_location_with_null_columns_still_lists(client):
    """A location inserted by SQL with NULL meal_periods/timezone used to make GET /locations return 500."""
    from app.database import SessionLocal
    from app.models.db_models import Location
    org = register(client, "Null Columns Co")
    db = SessionLocal()
    try:
        db.add(Location(organization_id=org["org_id"], name="Inserted by SQL", meal_periods=None,
                        timezone=None, operating_days=None, is_active=None))
        db.commit()
    finally:
        db.close()
    res = client.get(f"/organizations/{org['org_id']}/locations", headers=org["headers"])
    assert res.status_code == 200, res.text
    assert res.json()[0]["name"] == "Inserted by SQL"
    loc_id = res.json()[0]["id"]
    assert client.get(f"/hq/store/{loc_id}", headers=org["headers"]).status_code == 200


