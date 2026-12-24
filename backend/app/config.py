from pydantic_settings import BaseSettings
from typing import List
import os

# Resolve DB path relative to this file so it always points to
# backend/food_predictor.db regardless of which directory uvicorn is
# started from.
_BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_DEFAULT_DB_URL = f"sqlite:///{os.path.join(_BACKEND_DIR, 'food_predictor.db')}"


class Settings(BaseSettings):
    # Database
    DATABASE_URL: str = _DEFAULT_DB_URL

    # ML Model
    MODEL_PATH: str = "ml_model.pkl"

    # App
    APP_NAME: str = "FoodSavo"
    ENVIRONMENT: str = "development"

    # JWT — set JWT_SECRET as an env var in production, must be stable across restarts
    JWT_SECRET: str = "dev-secret-key-change-in-production-min-32-chars"
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRY_HOURS: int = 24

    # CORS — comma-separated, no spaces. Production frontend included by default.
    ALLOWED_ORIGINS: str = "http://localhost:3000,http://127.0.0.1:3000,https://foodsavo.com,https://www.foodsavo.com"

    # Azure — set these in App Service → Configuration → App settings
    AZURE_WEBAPP_NAME: str = ""          # e.g. foodsavo-api
    WEBSITE_HOSTNAME: str = ""           # injected automatically by Azure App Service

    # Trial
    TRIAL_DAYS: int = 14

    # Razorpay (payment gateway — for future billing integration)
    RAZORPAY_KEY_ID: str = ""
    RAZORPAY_KEY_SECRET: str = ""

    # Neon Object Storage (S3-compatible)
    AWS_ACCESS_KEY_ID: str = ""
    AWS_SECRET_ACCESS_KEY: str = ""
    AWS_ENDPOINT_URL_S3: str = ""
    AWS_REGION: str = "us-east-2"
    NEON_STORAGE_BUCKET: str = "assets"

    # Neon Realtime
    NEON_REALTIME_URL: str = ""
    NEON_REALTIME_SECRET: str = ""

    # Sessions
    ACCESS_TOKEN_MINUTES: int = 60
    REFRESH_TOKEN_DAYS: int = 30

    # Public URL of the web app (used in emails and OAuth redirects)
    APP_BASE_URL: str = "https://foodsavo.com"
    API_BASE_URL: str = "https://api.foodsavo.com"

    # Email (any SMTP relay: SendGrid, Azure Communication Services, SES…). Empty = email disabled.
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    EMAIL_FROM: str = "FoodSavo <support@foodsavo.com>"   # must be a verified sender at the SMTP provider

    # PayPal with manual confirmation. Set at least one; both empty = pilot mode (nothing to pay).
    PAYPAL_ME_HANDLE: str = ""       # e.g. "foodsavo" → https://paypal.me/foodsavo/297USD
    PAYPAL_EMAIL: str = ""           # shown to customers who pay from the PayPal app/site instead
    # India: customers pay by UPI to this ID and enter the UTR; FoodSavo staff confirm by hand (same flow as PayPal)
    UPI_VPA: str = ""                # e.g. "foodsavo@okhdfcbank". Empty = Indian accounts stay on the free trial.
    UPI_PAYEE_NAME: str = "FoodSavo"
    BILLING_GRACE_DAYS: int = 7      # days after a paid period ends before features lock
    PAYMENT_REQUEST_TTL_DAYS: int = 14  # unpaid payment requests expire after this
    # Online card / wallet checkout. When set, payments are confirmed automatically by the gateway; the manual
    # PayPal.me / UPI flows above remain as the fallback when these are empty.
    PAYPAL_CLIENT_ID: str = ""       # public: sent to the browser for the PayPal buttons
    PAYPAL_CLIENT_SECRET: str = ""   # server only
    PAYPAL_ENVIRONMENT: str = "sandbox"   # sandbox | live
    RAZORPAY_KEY_ID: str = ""        # public: sent to the browser for Razorpay Checkout
    RAZORPAY_KEY_SECRET: str = ""    # server only
    # Automatic renewal (recurring subscriptions). Each needs its webhook set up, because every renewal charge is
    # recorded from the gateway's webhook; without it auto-renew is not offered.
    #   Razorpay: Settings > Webhooks > add {API_BASE_URL}/billing/webhooks/razorpay, events subscription.charged,
    #   subscription.pending, subscription.halted, subscription.cancelled, subscription.completed; paste its secret here.
    #   (Subscriptions must also be enabled on the Razorpay account.)
    #   PayPal: Developer dashboard > the app > Webhooks > add {API_BASE_URL}/billing/webhooks/paypal, events
    #   PAYMENT.SALE.COMPLETED and BILLING.SUBSCRIPTION.{ACTIVATED,CANCELLED,SUSPENDED,EXPIRED,PAYMENT.FAILED}; paste its id.
    RAZORPAY_WEBHOOK_SECRET: str = ""
    PAYPAL_WEBHOOK_ID: str = ""
    # Taxes on payments (plan prices are shown excluding tax; see app/taxes.py)
    FOODSAVO_GSTIN: str = ""         # India: GST is only charged when this is set
    FOODSAVO_GST_STATE: str = ""     # state of the GST registration, e.g. "Telangana" (same state = CGST + SGST)
    GST_RATE_PCT: float = 18.0
    US_SALES_TAX_RATES: str = ""     # e.g. "TX:6.25,NY:4" — states where sales tax is collected

    # POS connectors. Tokens are encrypted with this Fernet key (generate with
    # python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())")
    POS_ENCRYPTION_KEY: str = ""
    SQUARE_APPLICATION_ID: str = ""
    SQUARE_APPLICATION_SECRET: str = ""
    SQUARE_ENVIRONMENT: str = "sandbox"   # sandbox | production
    # Order webhooks (order.created / order.updated). The signature key and the notification URL both come from the
    # webhook subscription in the Square Developer Console; the URL must match it exactly, because Square signs
    # the URL together with the body. Without a key the webhook endpoint refuses every request.
    SQUARE_WEBHOOK_SIGNATURE_KEY: str = ""
    SQUARE_WEBHOOK_URL: str = "https://api.foodsavo.com/pos-integrations/square/webhook"
    # Clover (OAuth v2, app secret). The app's Site URL in the Clover developer dashboard must be
    # {API_BASE_URL}/pos-integrations/clover/callback. CLOVER_REGION (production only): na | eu | la.
    CLOVER_APP_ID: str = ""
    CLOVER_APP_SECRET: str = ""
    CLOVER_ENVIRONMENT: str = "sandbox"   # sandbox | production
    CLOVER_REGION: str = "na"
    # Clover has no order webhook here, so connected Clover stores are synced by the background scheduler this often
    # (hours; 0 = only when someone presses Sync now)
    CLOVER_AUTO_SYNC_HOURS: int = 6
    # Two-step login. MFA_ENCRYPTION_KEY: a Fernet key (python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())");
    # empty = derived from JWT_SECRET. ADMIN_REQUIRE_MFA: FoodSavo staff (PLATFORM_ADMIN_EMAILS) must have it on to use /admin.
    MFA_ENCRYPTION_KEY: str = ""
    ADMIN_REQUIRE_MFA: bool = False
    # Error monitoring (optional). Empty = nothing is sent anywhere.
    SENTRY_DSN: str = ""
    SENTRY_TRACES_SAMPLE_RATE: float = 0.0
    # Optional. Enables the 5-day weather forecast (one call per store per day). Without it the forecast
    # uses NASA POWER history plus seasonal norms. https://openweathermap.org/api
    OPENWEATHER_API_KEY: str = ""
    # Local events import (app.local_events). Both optional; events can always be entered by hand.
    TICKETMASTER_API_KEY: str = ""
    PREDICTHQ_API_TOKEN: str = ""
    # Waste scan with the camera (app.waste_vision): any OpenAI-compatible chat completions API that accepts images.
    # Empty key = the scan button is hidden and waste is entered by hand.
    VISION_API_KEY: str = ""
    VISION_API_BASE: str = "https://api.openai.com/v1"
    VISION_MODEL: str = "gpt-4o-mini"
    # Models that think before answering (Gemini) can use up their reply space thinking. Empty = "low" for Google's
    # endpoint and nothing for others; set minimal | low | medium | high | none to choose, or "off" to never send it.
    VISION_REASONING_EFFORT: str = ""
    # Retrain every store's forecast when its latest run is older than this many hours (0 = off). Drift brings a
    # retrain forward. Runs in a background thread of the API process (app.scheduler).
    AUTO_FORECAST_HOURS: int = 24

    # FoodSavo staff allowed to see platform-wide metrics (comma-separated emails)
    PLATFORM_ADMIN_EMAILS: str = ""

    # Uploads
    MAX_UPLOAD_MB: int = 10
    MAX_UPLOAD_ROWS: int = 100_000

    class Config:
        env_file = ".env"
        extra = "ignore"  # Silently ignore any unrecognised env vars

    @property
    def platform_admin_emails(self) -> set:
        return {e.strip().lower() for e in self.PLATFORM_ADMIN_EMAILS.split(",") if e.strip()}

    @property
    def allowed_origins_list(self) -> List[str]:
        origins = []
        for o in self.ALLOWED_ORIGINS.split(","):
            o = o.strip().rstrip("/")
            if not o:
                continue
            # Normalize: prepend https:// if the user forgot the scheme
            if not o.startswith(("http://", "https://")):
                o = "https://" + o
            origins.append(o)
        # Always guarantee the production frontends are allowed, even if the
        # env var was set incorrectly on the hosting dashboard.
        for guaranteed in ("https://foodsavo.com", "https://www.foodsavo.com"):
            if guaranteed not in origins:
                origins.append(guaranteed)
        return origins


settings = Settings()

DEFAULT_JWT_SECRET = "dev-secret-key-change-in-production-min-32-chars"
if settings.ENVIRONMENT == "production" and (
    settings.JWT_SECRET == DEFAULT_JWT_SECRET or len(settings.JWT_SECRET) < 32
):
    # The default secret is public (it's in this file): anyone could forge a login for any user.
    raise RuntimeError(
        "JWT_SECRET must be set to a random value of at least 32 characters in production. "
        "Generate one with: python -c \"import secrets; print(secrets.token_hex(32))\""
    )
