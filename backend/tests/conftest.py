"""
Test configuration. Forces an isolated SQLite database BEFORE the app is imported,
so tests can never touch the production database configured in backend/.env.
"""
import os
import tempfile

_db_file = os.path.join(tempfile.mkdtemp(), "test.db")
os.environ["DATABASE_URL"] = f"sqlite:///{_db_file}"
os.environ["ENVIRONMENT"] = "test"
os.environ["JWT_SECRET"] = "test-secret-key-for-tests-only-0123456789abcdef"
# Disable object storage so tests never upload anywhere
os.environ["AWS_ACCESS_KEY_ID"] = ""
os.environ["AWS_ENDPOINT_URL_S3"] = ""
# Never send real email from tests (backend/.env may hold live SMTP credentials)
os.environ["SMTP_HOST"] = ""
# Tests start in billing pilot mode and with no staff accounts, whatever backend/.env says
os.environ["PAYPAL_ME_HANDLE"] = ""
os.environ["PAYPAL_EMAIL"] = ""
os.environ["UPI_VPA"] = ""
# Never reach real payment gateways from tests (backend/.env may hold live PayPal / Razorpay keys)
for _k in ("PAYPAL_CLIENT_ID", "PAYPAL_CLIENT_SECRET", "RAZORPAY_KEY_ID", "RAZORPAY_KEY_SECRET",
           "SQUARE_WEBHOOK_SIGNATURE_KEY", "OPENWEATHER_API_KEY", "FOODSAVO_GSTIN", "US_SALES_TAX_RATES",
           "CLOVER_APP_ID", "CLOVER_APP_SECRET", "VISION_API_KEY", "TICKETMASTER_API_KEY", "PREDICTHQ_API_TOKEN",
           "RAZORPAY_WEBHOOK_SECRET", "PAYPAL_WEBHOOK_ID", "SENTRY_DSN", "MFA_ENCRYPTION_KEY"):
    os.environ[_k] = ""
os.environ["PLATFORM_ADMIN_EMAILS"] = ""

import pytest
from fastapi.testclient import TestClient

from app.database import Base, engine
import app.models.db_models  # noqa: F401
from app.main import app


@pytest.fixture(scope="session", autouse=True)
def _schema():
    assert str(engine.url).startswith("sqlite"), "Tests must run against SQLite"
    Base.metadata.create_all(bind=engine)
    yield


@pytest.fixture(scope="session")
def client():
    # Rate limiting is covered separately; disable it so repeated signups don't trip 10/min.
    from app.main import limiter as main_limiter
    from app.routers.auth import limiter as auth_limiter
    main_limiter.enabled = False
    auth_limiter.enabled = False
    from app.routers.waste_scan import limiter as scan_limiter
    scan_limiter.enabled = False
    # No `with` block: skips lifespan so production-style migrations/seeding do not run.
    return TestClient(app)


_counter = {"n": 0}


def register(client, business="Acme Grill", role_type="franchise_operator", country="US"):
    import uuid
    email = f"owner-{uuid.uuid4().hex[:12]}@example.com"
    res = client.post("/auth/signup", json={
        "email": email,
        "password": "Passw0rdOK",
        "full_name": "Test Owner",
        "business_name": business,
        "business_type": role_type,
        "country": country,
        "location_count": 2,
    })
    assert res.status_code == 200, res.text
    data = res.json()
    return {
        "email": email,
        "org_id": data["organization_id"],
        "headers": {"Authorization": f"Bearer {data['access_token']}"},
    }


@pytest.fixture()
def org_a(client):
    return register(client, "Org A")


@pytest.fixture()
def org_b(client):
    return register(client, "Org B")
