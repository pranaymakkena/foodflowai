import ssl
import logging
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker, declarative_base
from app.config import settings

logger = logging.getLogger("uvicorn.error")

try:
    import psycopg2
    HAS_PSYCOPG2 = True
except ImportError:
    HAS_PSYCOPG2 = False


def _build_url(url: str) -> str:
    """
    Normalise database URL:
    1. Pass SQLite through unchanged.
    2. Convert postgres:// to postgresql:// (required by SQLAlchemy 1.4+).
    3. If psycopg2 is available, use standard postgresql:// (recommended for Render).
    4. If only pg8000 is available, strip ?sslmode and inject +pg8000.
    """
    if url.startswith("sqlite://"):
        return url

    # Render supplies postgres:// which SQLAlchemy 1.4+ rejects
    if url.startswith("postgres://"):
        url = "postgresql://" + url[len("postgres://"):]

    if HAS_PSYCOPG2:
        # psycopg2 natively handles postgresql:// and query parameters like ?sslmode=require
        return url

    # Fallback to pg8000 if psycopg2 is missing
    for param in (
        "?sslmode=require", "&sslmode=require",
        "?sslmode=verify-full", "&sslmode=verify-full",
        "?sslmode=disable", "&sslmode=disable",
    ):
        url = url.replace(param, "")

    if not url.startswith("postgresql+pg8000://"):
        url = url.replace("postgresql://", "postgresql+pg8000://", 1)

    return url


def _connect_args() -> dict:
    """Connect args with strict timeouts so connections never hang indefinitely."""
    raw = settings.DATABASE_URL
    if raw.startswith("sqlite://"):
        return {}

    args = {}

    if HAS_PSYCOPG2:
        # Prevent hanging forever during initial TCP / TLS handshake
        args["connect_timeout"] = 10

        # If sslmode is not explicitly specified in the connection string,
        # set sensible defaults for cloud-hosted databases.
        if "sslmode" not in raw:
            is_cloud = any(host in raw for host in (
                "render.com", "aivencloud.com",
                "amazonaws.com", "supabase.co", "neon.tech",
                "azure.com", "postgres.database.azure.com",
            ))
            if is_cloud:
                args["sslmode"] = "require"
            elif "dpg-" in raw:
                # Render internal host: prefer SSL, falls back if internal private network doesn't support it
                args["sslmode"] = "prefer"
        return args

    # pg8000 fallback
    args["timeout"] = 10
    needs_ssl = any(h in raw for h in (
        "aivencloud.com", "render.com", "postgres.render.com",
        "sslmode=require", "sslmode=verify-full", "dpg-", "oregon-postgres"
    ))
    if needs_ssl:
        ctx = ssl.create_default_context()
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        args["ssl_context"] = ctx

    return args


# Build engine with connection pooling and timeouts
engine_kwargs = {
    "pool_pre_ping": True,
    "pool_recycle": 300,
}
if not settings.DATABASE_URL.startswith("sqlite://"):
    engine_kwargs["connect_args"] = _connect_args()

engine = create_engine(
    _build_url(settings.DATABASE_URL),
    **engine_kwargs,
)

# Enable foreign keys for SQLite
if settings.DATABASE_URL.startswith("sqlite://"):
    @event.listens_for(engine, "connect")
    def set_sqlite_pragma(dbapi_conn, connection_record):
        cursor = dbapi_conn.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
