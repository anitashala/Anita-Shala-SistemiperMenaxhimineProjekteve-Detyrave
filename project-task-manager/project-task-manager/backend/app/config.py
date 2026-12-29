import os
from dotenv import load_dotenv

load_dotenv()

DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = int(os.getenv("DB_PORT", "3306"))
DB_USER = os.getenv("DB_USER", "root")
DB_PASSWORD = os.getenv("DB_PASSWORD", "")
DB_NAME = os.getenv("DB_NAME", "task_manager")
DB_SSL_CA = os.getenv("DB_SSL_CA", "")
if DB_SSL_CA.lower() == "certifi":
    import certifi
    DB_SSL_CA = certifi.where()

JWT_SECRET = os.getenv("JWT_SECRET", "")
JWT_EXPIRE_MINUTES = int(os.getenv("JWT_EXPIRE_MINUTES", "60"))

# Mbrojtja nga brute-force: pas kaq përpjekjesh të dështuara radhazi, kyçja bllokohet përkohësisht
MAX_LOGIN_ATTEMPTS = int(os.getenv("MAX_LOGIN_ATTEMPTS", "5"))
LOGIN_LOCKOUT_MINUTES = int(os.getenv("LOGIN_LOCKOUT_MINUTES", "15"))

# Cookie-ja e sesionit (HttpOnly). Lokalisht: lax + jo secure. Në prodhim (frontend dhe backend në
# domene të ndryshme): COOKIE_SECURE=true dhe COOKIE_SAMESITE=none.
COOKIE_NAME = "access_token"
COOKIE_SECURE = os.getenv("COOKIE_SECURE", "false").lower() == "true"
COOKIE_SAMESITE = os.getenv("COOKIE_SAMESITE", "lax").lower()

# Sa ditë para afatit njoftohet përgjegjësi i detyrës
DEADLINE_REMINDER_DAYS = int(os.getenv("DEADLINE_REMINDER_DAYS", "3"))

CORS_ORIGINS = [o.strip() for o in os.getenv("CORS_ORIGINS", "").split(",") if o.strip()]

if not JWT_SECRET:
    raise RuntimeError("JWT_SECRET mungon. Krijo skedarin .env nga .env.example.")
