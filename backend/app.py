import os
from flask import Flask, jsonify
from flask_cors import CORS
from config import Config
from database import init_mysql_tables_if_needed

# Import Route Blueprints
from routes.contact import contact_bp
from routes.internship import internship_bp
from routes.projects import projects_bp
from routes.events import events_bp
from routes.admin import admin_bp
from routes.upload import upload_bp
from routes.careers import careers_bp
from routes.gallery import gallery_bp
from routes.auth import auth_bp
from routes.student import student_bp
from routes.cert_admin import cert_admin_bp
from routes.public import public_bp
from models import db, User
from flask_migrate import Migrate

migrate = Migrate()

def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    # Enable ProxyFix to respect X-Forwarded-Proto (HTTPS) from AWS ALB / Nginx
    try:
        from werkzeug.middleware.proxy_fix import ProxyFix
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1, x_prefix=1)
    except Exception:
        pass

    # Initialize SQLAlchemy database and Flask-Migrate
    db.init_app(app)
    migrate.init_app(app, db)

    # Ensure uploads and media folders exist
    media_dir = app.config.get("MEDIA_FOLDER", "uploads")
    os.makedirs(media_dir, exist_ok=True)
    os.makedirs(os.path.join(media_dir, "college_ids"), exist_ok=True)
    os.makedirs(os.path.join(media_dir, "selfies"), exist_ok=True)
    os.makedirs(os.path.join(media_dir, "certificates"), exist_ok=True)
    os.makedirs(app.config.get("ASSETS_FOLDER", "assets"), exist_ok=True)

    # Enable CORS for frontend development and production
    raw_origins = app.config.get('CORS_ORIGINS', '*')
    if raw_origins == '*':
        cors_origins = '*'
    else:
        if isinstance(raw_origins, str):
            cors_origins = [o.strip().rstrip('/') for o in raw_origins.split(',') if o.strip()]
        else:
            cors_origins = [str(o).strip().rstrip('/') for o in raw_origins]
        
        # Guarantee both local dev ports and production domains are allowed
        for origin in [
            'http://localhost:5173', 'http://127.0.0.1:5173',
            'http://localhost:3000', 'http://127.0.0.1:3000',
            'https://wingrootechnologies.com', 'https://www.wingrootechnologies.com'
        ]:
            if origin not in cors_origins:
                cors_origins.append(origin)

    CORS(app, resources={
        r"/api/*": {"origins": cors_origins},
        r"/public/*": {"origins": cors_origins},
        r"/uploads/*": {"origins": cors_origins},
        r"/media/*": {"origins": cors_origins},
        r"/*": {"origins": cors_origins}
    }, methods=['GET', 'POST', 'PUT', 'PATCH', 'DELETE', 'OPTIONS'], supports_credentials=True)

    # Register Blueprints
    app.register_blueprint(contact_bp)
    app.register_blueprint(internship_bp)
    app.register_blueprint(projects_bp)
    app.register_blueprint(events_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(upload_bp)
    app.register_blueprint(careers_bp)
    app.register_blueprint(gallery_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(student_bp)
    app.register_blueprint(cert_admin_bp)
    app.register_blueprint(public_bp)

    @app.route('/', methods=['GET', 'HEAD', 'OPTIONS'])
    @app.route('/health', methods=['GET', 'HEAD', 'OPTIONS'])
    @app.route('/healthcheck', methods=['GET', 'HEAD', 'OPTIONS'])
    @app.route('/api/health', methods=['GET', 'HEAD', 'OPTIONS'])
    def health_check():
        return jsonify({
            'status': 'healthy',
            'service': 'Wingroo Technologies Backend API',
            'version': '1.0.0',
            'message': 'Wingroo Technologies Backend is running operational'
        }), 200

    @app.route('/favicon.ico', methods=['GET', 'HEAD'])
    def favicon():
        return '', 204

    # Initialize tables and seed default admin
    with app.app_context():
        try:
            init_mysql_tables_if_needed()
        except Exception as e:
            print(f"[Database warning] init_mysql_tables_if_needed: {e}")
        try:
            db.create_all()
            with db.engine.connect() as conn:
                for col_def in [
                    "active_session_id VARCHAR(100) DEFAULT NULL",
                    "active_session_time DATETIME DEFAULT NULL",
                    "contact_email VARCHAR(254) DEFAULT NULL",
                    "phone VARCHAR(20) DEFAULT NULL",
                    "branch VARCHAR(50) DEFAULT NULL",
                    "dob VARCHAR(20) DEFAULT NULL",
                    "gender VARCHAR(20) DEFAULT NULL",
                    "designation VARCHAR(100) DEFAULT NULL",
                    "qualification VARCHAR(120) DEFAULT NULL",
                    "joining_date VARCHAR(20) DEFAULT NULL",
                    "address VARCHAR(255) DEFAULT NULL",
                ]:
                    try:
                        conn.execute(db.text(f"ALTER TABLE accounts_user ADD COLUMN {col_def}"))
                        conn.commit()
                    except Exception:
                        pass
                try:
                    conn.execute(db.text("ALTER TABLE accounts_studentprofile ADD COLUMN initial_password VARCHAR(255) DEFAULT NULL"))
                    conn.commit()
                except Exception:
                    pass
                for tbl in ["accounts_studentprofile", "internships_internship"]:
                    for col_name, col_sql in [
                        ("branch", "branch VARCHAR(50) DEFAULT '100ft'"),
                        ("reporting_time", "reporting_time VARCHAR(30) DEFAULT '11:00 AM'"),
                        ("internship_mode", "internship_mode VARCHAR(20) DEFAULT 'Offline'"),
                        ("duration", "duration VARCHAR(60) DEFAULT '15 Days Internship Program'"),
                    ]:
                        try:
                            conn.execute(db.text(f"ALTER TABLE {tbl} ADD COLUMN {col_sql}"))
                            conn.commit()
                        except Exception:
                            pass
                    try:
                        conn.execute(db.text(f"UPDATE {tbl} SET duration = '15 Days Internship Program' WHERE duration IS NULL OR duration = ''"))
                        conn.commit()
                    except Exception:
                        pass
                for col_sql in [
                    "payment_method VARCHAR(20) DEFAULT NULL",
                    "payment_amount VARCHAR(40) DEFAULT NULL",
                    "sent_to_admin BOOLEAN DEFAULT 0",
                    "sent_to_admin_at DATETIME DEFAULT NULL",
                    "receipt_number VARCHAR(40) DEFAULT NULL",
                    "receipt_generated_at DATETIME DEFAULT NULL",
                    "counseller_name VARCHAR(120) DEFAULT NULL",
                ]:
                    try:
                        conn.execute(db.text(f"ALTER TABLE internships_internship ADD COLUMN {col_sql}"))
                        conn.commit()
                    except Exception:
                        pass
                try:
                    conn.execute(db.text("ALTER TABLE website_lead_tracking ADD COLUMN branch VARCHAR(50) DEFAULT '100ft'"))
                    conn.commit()
                except Exception:
                    pass
                try:
                    conn.execute(db.text("UPDATE website_lead_tracking SET branch = '100ft' WHERE branch IS NULL OR branch = ''"))
                    conn.commit()
                except Exception:
                    pass
                try:
                    conn.execute(db.text("UPDATE internships_internship SET sent_to_admin = 0 WHERE sent_to_admin IS NULL"))
                    conn.execute(db.text("UPDATE internships_internship SET sent_to_admin = 1 WHERE (sent_to_admin IS NULL OR sent_to_admin = 0) AND status IN ('APPROVED', 'IN_PROGRESS', 'COMPLETED', 'CERTIFICATE_ISSUED')"))
                    conn.execute(db.text("UPDATE internships_internship SET status = 'IN_PROGRESS' WHERE status IN ('APPROVED', 'COMPLETED') AND id NOT IN (SELECT internship_id FROM certificates_certificate)"))
                    conn.execute(db.text("UPDATE internships_internship SET status = 'CERTIFICATE_ISSUED' WHERE id IN (SELECT internship_id FROM certificates_certificate) AND status != 'CERTIFICATE_ISSUED'"))
                    conn.commit()
                except Exception:
                    pass
            # Non-destructively restore missing end_date for existing certified records from snapshot
            try:
                from models import Internship, Certificate
                from datetime import date as _dt_date
                certified_missing_end = (
                    Internship.query.join(Certificate, Internship.certificate)
                    .filter(Internship.end_date.is_(None))
                    .all()
                )
                if certified_missing_end:
                    for intr in certified_missing_end:
                        c = intr.certificate
                        snap_end = (c.snapshot or {}).get("end_date") if c else None
                        restored = None
                        if snap_end:
                            try:
                                restored = _dt_date.fromisoformat(str(snap_end).split("T")[0])
                            except ValueError:
                                restored = None
                        if (not restored or (intr.start_date and restored <= intr.start_date)) and c and c.issue_date:
                            if not intr.start_date or c.issue_date > intr.start_date:
                                restored = c.issue_date
                        if restored and (not intr.start_date or restored > intr.start_date):
                            intr.end_date = restored
                    db.session.commit()
            except Exception:
                db.session.rollback()
            # Backfill missing receipt numbers for existing sent_to_admin records
            try:
                from models import Internship
                from datetime import date, datetime, timezone
                missing_rcps = Internship.query.filter(
                    Internship.sent_to_admin == True,
                    db.or_(Internship.receipt_number.is_(None), Internship.receipt_number == ""),
                ).all()
                if missing_rcps:
                    yr = date.today().year
                    now_utc = datetime.now(timezone.utc)
                    for intr in missing_rcps:
                        intr.receipt_number = f"WR-RCP-{yr}-{intr.id:04d}"
                        if not intr.receipt_generated_at:
                            intr.receipt_generated_at = intr.sent_to_admin_at or now_utc
                    db.session.commit()
            except Exception:
                db.session.rollback()
            # Ensure default administrator exists
            admin_user = User.query.filter_by(role='ADMIN').first()
            if not admin_user:
                default_admin = User(
                    email='admin@wingroo.com',
                    full_name='Wingroo Administrator',
                    role='ADMIN',
                    is_staff=True,
                    is_superuser=True
                )
                default_admin.set_password('Admin@12345')
                db.session.add(default_admin)
                db.session.commit()
                print("Default admin initialized: admin@wingroo.com / Admin@12345")
        except Exception as e:
            print(f"[SQLAlchemy error] create_all/seed: {e}")

    return app

app = create_app()
application = app  # Standard WSGI entry point for AWS Elastic Beanstalk

if __name__ == '__main__':
    port = int(os.getenv("PORT", 5000))
    app.run(host='0.0.0.0', port=port, debug=True)
