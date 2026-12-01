import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent

load_dotenv(BASE_DIR / ".env")

class Config:
    SECRET_KEY = os.getenv("SECRET_KEY", "wingroo-technologies-secret-key-2026")
    
    # MySQL Database Configuration (XAMPP default settings)
    MYSQL_HOST = os.getenv("MYSQL_HOST", "localhost")
    MYSQL_PORT = int(os.getenv("MYSQL_PORT", 3306))
    MYSQL_USER = os.getenv("MYSQL_USER", "root")
    MYSQL_PASSWORD = os.getenv("MYSQL_PASSWORD", "")
    MYSQL_DB = os.getenv("MYSQL_DB", "wingrootech_db")
    
    # SQLAlchemy database connection
    # Connect to MySQL wingrootech_db if available, otherwise fallback smoothly to SQLite
    if os.getenv("DATABASE_URL"):
        SQLALCHEMY_DATABASE_URI = os.getenv("DATABASE_URL")
    elif MYSQL_USER and MYSQL_DB:
        mysql_reachable = False
        try:
            import pymysql
            _test_conn = pymysql.connect(
                host=MYSQL_HOST,
                port=MYSQL_PORT,
                user=MYSQL_USER,
                password=MYSQL_PASSWORD,
                connect_timeout=2
            )
            _test_conn.close()
            mysql_reachable = True
        except Exception:
            mysql_reachable = False

        if mysql_reachable:
            pw_part = f":{MYSQL_PASSWORD}" if MYSQL_PASSWORD else ""
            SQLALCHEMY_DATABASE_URI = f"mysql+pymysql://{MYSQL_USER}{pw_part}@{MYSQL_HOST}:{MYSQL_PORT}/{MYSQL_DB}"
        else:
            instance_dir = BASE_DIR / "instance"
            instance_dir.mkdir(parents=True, exist_ok=True)
            SQLALCHEMY_DATABASE_URI = f"sqlite:///{instance_dir / 'certificate.db'}"
    else:
        instance_dir = BASE_DIR / "instance"
        instance_dir.mkdir(parents=True, exist_ok=True)
        SQLALCHEMY_DATABASE_URI = f"sqlite:///{instance_dir / 'certificate.db'}"

    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # Media folder for uploads & generated certificate PDFs
    # If /var/app_media exists on Linux (persistent folder outside /var/app/current), use it
    if os.getenv("MEDIA_FOLDER"):
        MEDIA_FOLDER = os.getenv("MEDIA_FOLDER")
    elif os.name != "nt" and os.path.exists("/var/app_media"):
        MEDIA_FOLDER = "/var/app_media"
    else:
        MEDIA_FOLDER = str(BASE_DIR / "uploads")

    # AWS S3 Storage for permanent persistence of media, certificates & uploads
    S3_MEDIA_BUCKET = os.getenv("S3_MEDIA_BUCKET") or os.getenv("MEDIA_BUCKET_NAME") or os.getenv("SSL_BUCKET_NAME", "wingroo-23243253453")
    S3_MEDIA_PREFIX = os.getenv("S3_MEDIA_PREFIX", "media")
    AWS_REGION = os.getenv("AWS_REGION", "ap-south-1")

    ASSETS_FOLDER = os.getenv("ASSETS_FOLDER") or str(BASE_DIR / "assets")

    FRONTEND_BASE_URL = os.getenv("FRONTEND_BASE_URL", "https://wingrootechnologies.com")
    JWT_EXPIRATION_HOURS = 24
    CANDIDATE_REGISTRATION_CODE = os.getenv("CANDIDATE_REGISTRATION_CODE", "wingroo")
    
    # Frontend Origin for CORS
    CORS_ORIGINS = os.getenv("CORS_ORIGINS", "*")

    # Email Notification Settings (Webmail SMTP)
    SMTP_SERVER = os.getenv("SMTP_SERVER", "mail.wingrootechnologies.com")
    SMTP_PORT = int(os.getenv("SMTP_PORT", 465))
    SMTP_EMAIL = os.getenv("SMTP_EMAIL", "hr@wingrootechnologies.com")
    SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "Covai@641006")
    NOTIFICATION_RECEIVER_EMAIL = os.getenv("NOTIFICATION_RECEIVER_EMAIL", "hr@wingrootechnologies.com")
