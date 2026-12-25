import logging
from datetime import datetime, timedelta
from sqlalchemy import inspect, text
from app.database import engine, Base, SessionLocal
import app.models.db_models as models
from app.auth import hash_password

logger = logging.getLogger("uvicorn.error")


def run_migrations():
    """
    Ensure the database schema is up-to-date with current models.
    Handles:
      1. Creating all tables if missing
      2. Renaming legacy column names (_kg -> _lbs)
      3. Adding missing columns if they do not exist
      4. Seeding default subscription plans if empty
      5. Seeding demo user if database is completely empty
    """
    try:
        logger.info("[Migration] Creating tables if not exist...")
        Base.metadata.create_all(bind=engine)

        insp = inspect(engine)
        existing_tables = set(insp.get_table_names())
        logger.info(f"[Migration] Existing tables: {existing_tables}")

        # Sales overview and accuracy read one organization's sales for a date range, branch by branch
        try:
            with engine.begin() as conn:
                conn.execute(text("CREATE INDEX IF NOT EXISTS ix_item_sales_org_date_loc "
                                  "ON item_sales (organization_id, sale_date, location_id)"))
        except Exception as e:
            logger.warning(f"[Migration] item_sales index not created: {e}")

        # 1. Column renames (legacy South-Asian / metric names -> US categories)
        column_renames = [
            # very old metric columns -> US names
            ("meal_logs", "rice_prepared_kg", "main_prepared_lbs"),
            ("meal_logs", "curry_prepared_kg", "side_prepared_lbs"),
            ("meal_logs", "rice_wasted_kg", "main_wasted_lbs"),
            ("meal_logs", "curry_wasted_kg", "side_wasted_lbs"),
            ("meal_logs", "total_waste_kg", "total_waste_lbs"),
            ("predictions", "rice_kg", "main_lbs"),
            ("predictions", "curry_kg", "side_lbs"),
            ("waste_records", "waste_kg", "waste_lbs"),
            # South-Asian _lbs / count columns -> US category names
            ("meal_logs", "rice_prepared_lbs", "main_prepared_lbs"),
            ("meal_logs", "curry_prepared_lbs", "side_prepared_lbs"),
            ("meal_logs", "chapati_count", "starch_prepared_lbs"),
            ("meal_logs", "rice_wasted_lbs", "main_wasted_lbs"),
            ("meal_logs", "curry_wasted_lbs", "side_wasted_lbs"),
            ("meal_logs", "chapati_wasted", "starch_wasted_lbs"),
            ("predictions", "rice_lbs", "main_lbs"),
            ("predictions", "curry_lbs", "side_lbs"),
            ("predictions", "chapati_count", "starch_lbs"),
        ]

        for table, old_col, new_col in column_renames:
            if table not in existing_tables:
                continue
            try:
                cols = {c["name"] for c in insp.get_columns(table)}
                if old_col in cols and new_col not in cols:
                    logger.info(f"[Migration] Renaming {table}.{old_col} -> {new_col}")
                    with engine.begin() as conn:
                        conn.execute(text(f'ALTER TABLE "{table}" RENAME COLUMN "{old_col}" TO "{new_col}"'))
            except Exception as e:
                logger.warning(f"[Migration] Column rename {table}.{old_col} failed or not needed: {e}")

        # 2. Add missing columns with safe defaults
        column_additions = [
            ("meal_logs", "main_prepared_lbs", "FLOAT DEFAULT 0"),
            ("meal_logs", "side_prepared_lbs", "FLOAT DEFAULT 0"),
            ("meal_logs", "starch_prepared_lbs", "FLOAT DEFAULT 0"),
            ("meal_logs", "main_wasted_lbs", "FLOAT DEFAULT 0"),
            ("meal_logs", "side_wasted_lbs", "FLOAT DEFAULT 0"),
            ("meal_logs", "starch_wasted_lbs", "FLOAT DEFAULT 0"),
            ("meal_logs", "total_waste_lbs", "FLOAT DEFAULT 0"),
            ("meal_logs", "menu_item", "VARCHAR"),
            ("meal_logs", "temperature", "FLOAT"),
            ("meal_logs", "event_type", "VARCHAR"),
            ("meal_logs", "is_holiday", "BOOLEAN DEFAULT FALSE"),
            ("meal_logs", "has_event", "BOOLEAN DEFAULT FALSE"),
            ("meal_logs", "weather", "VARCHAR DEFAULT 'clear'"),
            ("meal_logs", "predicted_count", "INTEGER"),
            ("meal_logs", "actual_count", "INTEGER"),
            ("predictions", "main_lbs", "FLOAT DEFAULT 0"),
            ("predictions", "side_lbs", "FLOAT DEFAULT 0"),
            ("predictions", "starch_lbs", "FLOAT DEFAULT 0"),
            ("predictions", "confidence_score", "FLOAT"),
            ("waste_records", "waste_lbs", "FLOAT DEFAULT 0"),
            ("waste_records", "waste_percentage", "FLOAT DEFAULT 0"),
            ("waste_records", "waste_cost", "FLOAT DEFAULT 0"),
            ("waste_records", "reason", "VARCHAR"),
            ("users", "email_verified", "BOOLEAN DEFAULT FALSE"),
            ("users", "is_active", "BOOLEAN DEFAULT TRUE"),
            ("users", "last_login", "TIMESTAMP WITH TIME ZONE"),
        ]

        # Re-inspect to get current column state
        insp = inspect(engine)
        for table, col, col_type in column_additions:
            if table not in existing_tables:
                continue
            try:
                cols = {c["name"] for c in insp.get_columns(table)}
                if col not in cols:
                    logger.info(f"[Migration] Adding missing column {table}.{col}")
                    with engine.begin() as conn:
                        conn.execute(text(f'ALTER TABLE "{table}" ADD COLUMN "{col}" {col_type}'))
            except Exception as e:
                logger.warning(f"[Migration] Add column {table}.{col} skipped: {e}")

        # 3. Ensure POS connections table exists (created automatically by SQLAlchemy)
        if "pos_connections" not in existing_tables:
            logger.info("[Migration] POS connections table will be created by SQLAlchemy...")

        # Ensure payments table exists (created automatically by SQLAlchemy)
        if "payments" not in existing_tables:
            logger.info("[Migration] Payments table will be created by SQLAlchemy...")

        # Sprint 1 — new columns on existing tables
        sprint1_columns = [
            # Organization — US market fields
            ("organizations", "business_type_detail", "VARCHAR"),
            ("organizations", "address", "VARCHAR"),
            ("organizations", "city", "VARCHAR"),
            ("organizations", "state", "VARCHAR DEFAULT ''"),
            ("organizations", "zip_code", "VARCHAR"),
            ("organizations", "country", "VARCHAR DEFAULT 'US'"),
            ("organizations", "website", "VARCHAR"),
            ("organizations", "logo_url", "VARCHAR"),
            ("organizations", "stated_location_count", "INTEGER DEFAULT 1"),
            # Location — US market fields
            ("locations", "city", "VARCHAR"),
            ("locations", "state", "VARCHAR"),
            ("locations", "zip_code", "VARCHAR"),
            ("locations", "phone", "VARCHAR"),
            ("locations", "timezone", "VARCHAR DEFAULT 'America/New_York'"),
            ("locations", "operating_hours", "TEXT"),
            ("locations", "is_active", "BOOLEAN DEFAULT TRUE"),
            ("locations", "region_id", "INTEGER"),
            # Prediction — was missing starch_lbs and model_source
            ("predictions", "starch_lbs", "FLOAT DEFAULT 0"),
            ("predictions", "model_source", "VARCHAR DEFAULT 'synthetic'"),
            # Feedback — tenant isolation
            ("feedback", "organization_id", "INTEGER"),
            # WasteRecord — new structure
            ("waste_records", "location_id", "INTEGER"),
            ("waste_records", "item_name", "VARCHAR"),
            ("waste_records", "item_type", "VARCHAR DEFAULT 'ingredient'"),
            ("waste_records", "notes", "TEXT"),
            ("waste_records", "waste_date", "DATE"),
            ("waste_records", "recorded_by_user_id", "INTEGER"),
            # Payment — gateway-agnostic fields
            ("payments", "gateway", "VARCHAR DEFAULT 'paypal'"),
            ("payments", "amount_cents", "INTEGER DEFAULT 0"),
            ("payments", "currency", "VARCHAR DEFAULT 'USD'"),
            # Sprint 2 — recipes, purchasing constraints
            ("recipes", "ingredient_id", "INTEGER"),
            ("recipes", "yield_pct", "FLOAT DEFAULT 100"),
            ("recipes", "waste_allowance_pct", "FLOAT DEFAULT 0"),
            ("ingredients", "sku", "VARCHAR"),
            ("ingredients", "pack_size", "FLOAT"),
            ("ingredients", "min_order_qty", "FLOAT"),
            ("ingredients", "lead_time_days", "INTEGER"),
            ("ingredients", "shelf_life_days", "INTEGER"),
            ("ingredients", "storage", "VARCHAR"),
            ("inventory", "safety_stock", "FLOAT"),
            # Sprint 3 — sessions, billing, POS
            ("users", "token_version", "INTEGER DEFAULT 0"),
            ("subscriptions", "plan_code", "VARCHAR"),
            ("subscriptions", "billing_interval", "VARCHAR"),
            ("subscriptions", "quantity", "INTEGER DEFAULT 1"),
            ("subscriptions", "stripe_customer_id", "VARCHAR"),
            ("subscriptions", "stripe_subscription_id", "VARCHAR"),
            ("subscriptions", "current_period_end", "TIMESTAMP WITH TIME ZONE"),
            ("subscriptions", "cancel_at_period_end", "BOOLEAN DEFAULT FALSE"),
            ("organizations", "data_retention_days", "INTEGER"),
            ("payment_requests", "method", "VARCHAR DEFAULT 'paypal'"),
            ("pos_connections", "status", "VARCHAR DEFAULT 'connected'"),
            ("pos_connections", "last_error", "TEXT"),
            ("pos_connections", "synced_through", "TIMESTAMP WITH TIME ZONE"),
            ("pos_connections", "token_expires_at", "TIMESTAMP WITH TIME ZONE"),
            ("pos_connections", "refresh_token_enc", "TEXT"),
            ("pos_connections", "environment", "VARCHAR DEFAULT 'production'"),
            # 3.x — substitution groups, discount-only promo overrides
            ("menu_items", "substitution_group", "VARCHAR"),
            ("demand_overrides", "discount_pct", "FLOAT"),
            # Part 2: analogs (weather rows live in the new location_weather_daily table)
            ("locations", "latitude", "FLOAT"),
            ("locations", "longitude", "FLOAT"),
            ("locations", "analog_location_id", "INTEGER"),
            ("locations", "analog_scale_factor", "FLOAT DEFAULT 1.0"),
            ("menu_items", "analog_menu_item_id", "INTEGER"),
            ("menu_items", "analog_item_scale_factor", "FLOAT DEFAULT 1.0"),
            # Part 3: batch rules, labor, vendor schedules
            ("menu_items", "batch_size", "FLOAT DEFAULT 1.0"),
            ("menu_items", "min_batch", "FLOAT DEFAULT 1.0"),
            ("menu_items", "shelf_life_hours", "FLOAT DEFAULT 24.0"),
            ("menu_items", "prep_minutes_per_unit", "FLOAT DEFAULT 0.0"),
            ("ingredients", "order_cutoff_hours", "FLOAT DEFAULT 24.0"),
            ("ingredients", "delivery_days", "VARCHAR"),
            # Taxes on payment requests
            ("payment_requests", "subtotal_cents", "INTEGER"),
            ("payment_requests", "tax_cents", "INTEGER DEFAULT 0"),
            ("payment_requests", "tax_detail", "TEXT"),
            ("payment_requests", "gateway_order_id", "VARCHAR"),
            # Online checkout and refunds
            ("payments", "payment_request_id", "INTEGER"),
            ("payments", "refunded_cents", "INTEGER DEFAULT 0"),
            ("payments", "refund_id", "VARCHAR"),
            ("payments", "refunded_at", "TIMESTAMP WITH TIME ZONE"),
            ("payments", "refund_note", "TEXT"),
            # Part 4: channel mix, packaging
            ("item_sales", "channel", "VARCHAR DEFAULT 'ALL'"),
            ("item_forecasts", "channel", "VARCHAR DEFAULT 'ALL'"),
            ("ingredients", "is_packaging", "BOOLEAN DEFAULT FALSE"),
            ("ingredients", "delivery_hour", "INTEGER DEFAULT 8"),
            ("prep_tasks", "need_qty", "FLOAT"),
            ("prep_tasks", "carry_over_qty", "FLOAT"),
            ("prep_tasks", "carry_over_note", "TEXT"),
            ("prep_tasks", "batch_size", "FLOAT"),
            ("prep_tasks", "batches", "FLOAT"),
            ("prep_tasks", "prep_minutes", "FLOAT"),
            ("prep_tasks", "labor_by_daypart", "TEXT"),
            # Low-confidence buffer, chef changes, sold-out confirmation
            ("prep_tasks", "data_sufficiency", "VARCHAR"),
            ("prep_tasks", "buffer_pct", "FLOAT"),
            ("prep_tasks", "adjusted_from_qty", "FLOAT"),
            ("prep_tasks", "adjust_reason", "TEXT"),
            ("prep_tasks", "sold_out", "BOOLEAN DEFAULT FALSE"),
            # App language per user (en | hi | te | es)
            ("users", "language", "VARCHAR"),
            # Profit intelligence rates (JSON, see app.profit)
            ("organizations", "profit_settings", "TEXT"),
            # Staffing productivity and overtime rules per store (JSON, see app.staffing)
            ("locations", "staffing_settings", "TEXT"),
            # Guest feedback QR form
            ("locations", "feedback_token", "VARCHAR"),
            ("guest_feedback", "source", "VARCHAR"),
            # Dish photos (Kitchen mode and guest QR tiles)
            ("menu_items", "photo", "BYTEA" if engine.dialect.name == "postgresql" else "BLOB"),
            ("menu_items", "photo_type", "VARCHAR"),
            ("menu_items", "photo_token", "VARCHAR"),
            # Automatic renewal at the payment gateway
            ("subscriptions", "auto_gateway", "VARCHAR"),
            ("subscriptions", "auto_subscription_id", "VARCHAR"),
            ("subscriptions", "auto_status", "VARCHAR"),
            ("subscriptions", "auto_amount_cents", "INTEGER"),
            ("payment_requests", "recurring", "BOOLEAN DEFAULT FALSE"),
            # Two-step login
            ("users", "totp_secret_enc", "TEXT"),
            ("users", "totp_enabled", "BOOLEAN DEFAULT FALSE"),
            ("users", "totp_last_step", "INTEGER DEFAULT 0"),
            ("users", "recovery_codes", "TEXT"),
            ("users", "mfa_failed_count", "INTEGER DEFAULT 0"),
            ("users", "mfa_locked_until", "TIMESTAMP"),
        ]

        insp = inspect(engine)
        for table, col, col_type in sprint1_columns:
            if table not in existing_tables:
                continue
            try:
                cols = {c["name"] for c in insp.get_columns(table)}
                if col not in cols:
                    logger.info(f"[Migration] Adding Sprint1 column {table}.{col}")
                    with engine.begin() as conn:
                        conn.execute(text(f'ALTER TABLE "{table}" ADD COLUMN "{col}" {col_type}'))
            except Exception as e:
                logger.warning(f"[Migration] Sprint1 add column {table}.{col} skipped: {e}")

        # Standalone waste entries have no meal log: relax the legacy NOT NULL (PostgreSQL only)
        if "waste_records" in existing_tables and engine.dialect.name == "postgresql":
            try:
                with engine.begin() as conn:
                    conn.execute(text('ALTER TABLE "waste_records" ALTER COLUMN "meal_log_id" DROP NOT NULL'))
            except Exception as e:
                logger.warning(f"[Migration] waste_records.meal_log_id nullable change skipped: {e}")

        # Ensure new tables exist
        for table_name in [
            "password_reset_tokens", "email_verification_tokens",
            "import_jobs", "regions",
        ]:
            if table_name not in existing_tables:
                logger.info(f"[Migration] New table '{table_name}' will be created by SQLAlchemy.")

        # 4. Seed current plans (idempotent). Legacy Core/Intelligence/Command rows are left
        #    untouched so existing subscribers keep working; app.access maps them to new codes.
        db = SessionLocal()
        try:
            import json as _json
            from app.access import PLANS
            for code, plan in PLANS.items():
                existing = db.query(models.SubscriptionPlan).filter(
                    models.SubscriptionPlan.name == plan["name"]).first()
                values = dict(
                    description=plan["description"],
                    monthly_price=float(plan["price_month_cents"] or 0),   # cents, per location
                    annual_price=float(plan["price_year_cents"] or 0),     # cents, per location
                    max_locations=10_000, max_users=10_000,
                    features=_json.dumps({"code": code, "per_location": True,
                                          "custom_pricing": plan["price_month_cents"] is None,
                                          "features": sorted(plan["features"])}),
                )
                if existing:
                    for k, v in values.items():
                        setattr(existing, k, v)
                else:
                    db.add(models.SubscriptionPlan(name=plan["name"], **values))
            db.commit()

            # 4. Check if demo user exists; create if no users exist
            user_count = db.query(models.User).count()
            if user_count == 0:
                logger.info("[Migration] Creating default demo account (demo@foodsavo.com)...")
                org = models.Organization(
                    name="Demo Kitchen",
                    business_type="restaurant",
                    email="demo@foodsavo.com",
                )
                db.add(org)
                db.flush()

                db.add(models.Subscription(
                    organization_id=org.id,
                    plan_code="growth",
                    status=models.SubscriptionStatus.TRIAL,
                    trial_end_date=datetime.utcnow() + timedelta(days=14),
                ))

                loc = models.Location(
                    organization_id=org.id,
                    name="Main Kitchen",
                    address="123 Food Street",
                )
                db.add(loc)
                db.flush()

                demo_user = models.User(
                    organization_id=org.id,
                    email="demo@foodsavo.com",
                    password_hash=hash_password("Demo@123456"),
                    full_name="Demo User",
                    role=models.UserRole.OWNER,
                    is_active=True,
                    email_verified=True,
                )
                db.add(demo_user)
                db.commit()
                logger.info("[Migration] Demo account created successfully.")

        except Exception as seed_err:
            db.rollback()
            logger.warning(f"[Migration] Seeding skipped/failed: {seed_err}")
        finally:
            db.close()

        logger.info("[Migration] Database migration check completed successfully.")
    except Exception as e:
        logger.error(f"[Migration] Migration error: {e}")
