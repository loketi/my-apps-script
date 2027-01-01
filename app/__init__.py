import os
from datetime import datetime, timezone
from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager

db = SQLAlchemy()
login_manager = LoginManager()
login_manager.login_view = "auth.login"
login_manager.login_message_category = "warning"


def create_app():
    app = Flask(__name__, instance_relative_config=False)

    data_dir = os.environ.get("DATA_DIR", os.path.join(os.getcwd(), "data"))
    upload_dir = os.environ.get("UPLOAD_DIR", os.path.join(data_dir, "uploads"))
    os.makedirs(data_dir, exist_ok=True)
    os.makedirs(upload_dir, exist_ok=True)

    db_path = os.environ.get("DATABASE_PATH", os.path.join(data_dir, "app.db"))
    database_url = os.environ.get("DATABASE_URL")
    if not database_url:
        database_url = "sqlite:///" + db_path

    app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "dev-change-this-secret")
    app.config["SQLALCHEMY_DATABASE_URI"] = database_url
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
    app.config["DATA_DIR"] = data_dir
    app.config["UPLOAD_DIR"] = upload_dir
    app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024
    app.config["FREE_PLAN_DOC_LIMIT"] = 5

    db.init_app(app)
    login_manager.init_app(app)

    from .models import User  # noqa: F401

    @login_manager.user_loader
    def load_user(user_id):
        from .models import User
        return db.session.get(User, int(user_id))

    @app.context_processor
    def inject_globals():
        from .models import BusinessProfile
        biz = BusinessProfile.query.first()
        return {
            "biz": biz,
            "now": datetime.now(timezone.utc),
            "currency_options": ["KES", "UGX", "TZS", "USD", "GBP", "EUR"],
        }

    from .routes import bp as main_bp
    from .auth import auth_bp
    app.register_blueprint(auth_bp)
    app.register_blueprint(main_bp)

    with app.app_context():
        db.create_all()
        ensure_schema_upgrades()
        from .seed import ensure_seed_data
        ensure_seed_data()

    return app


def ensure_schema_upgrades():
    """Lightweight SQLite schema upgrade for new columns (no migrations framework).
    Safe to run on every startup; only adds missing columns.
    """
    from sqlalchemy import inspect, text
    engine = db.engine
    inspector = inspect(engine)
    tables = set(inspector.get_table_names())

    def add_column(table, col_name, col_type_sql):
        if table not in tables:
            return
        cols = {c["name"] for c in inspector.get_columns(table)}
        if col_name not in cols:
            db.session.execute(text(f"ALTER TABLE {table} ADD COLUMN {col_name} {col_type_sql}"))
            db.session.commit()

    # BusinessProfile bank details / images
    add_column("business_profile", "bank_name", "VARCHAR(255)")
    add_column("business_profile", "bank_account_name", "VARCHAR(255)")
    add_column("business_profile", "bank_account_number", "VARCHAR(100)")
    add_column("business_profile", "bank_swift_code", "VARCHAR(100)")
    add_column("business_profile", "bank_branch", "VARCHAR(255)")
    add_column("business_profile", "bank_code", "VARCHAR(100)")
    add_column("business_profile", "bank_branch_code", "VARCHAR(100)")
    add_column("business_profile", "header_image_path", "VARCHAR(500)")
    add_column("business_profile", "footer_image_path", "VARCHAR(500)")

    # Customer assignment
    add_column("customer", "sales_person_id", "INTEGER")

    # Document extra fields
    add_column("document", "amount_in_words", "TEXT")
    add_column("document", "sales_person", "VARCHAR(255)")
    add_column("document", "sales_person_id", "INTEGER")
    add_column("document", "prepared_by", "VARCHAR(255)")
    add_column("document", "source_quotation_id", "INTEGER")
    add_column("document", "source_invoice_id", "INTEGER")
