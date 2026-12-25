import math

from app import config
from app.db.database import execute, fetch_one
from app.errors import AppError
from app.security import create_access_token, hash_password, verify_password


def register(db, data):
    email = data.email.lower()
    if fetch_one(db, "SELECT id FROM users WHERE email = %s", (email,)):
        raise AppError(409, "EMAIL_ALREADY_EXISTS", "This email is already registered.")

    user_id = execute(
        db,
        "INSERT INTO users (full_name, email, password_hash) VALUES (%s, %s, %s)",
        (data.full_name, email, hash_password(data.password)),
    )
    return {"id": user_id, "full_name": data.full_name, "email": email, "role": "USER"}


# ---------- Mbrojtja nga brute-force ----------
# Përpjekjet e dështuara ruhen në tabelën login_attempts sipas email-it, edhe për email që nuk
# ekzistojnë, kështu që përgjigjja është e njëjtë dhe nuk zbulohet se cili email është i regjistruar.
# Kufiri është një dritare rrëshqitëse: pas MAX_LOGIN_ATTEMPTS dështimeve brenda
# LOGIN_LOCKOUT_MINUTES minutave, kyçja bllokohet derisa dështimet më të vjetra të dalin nga dritarja.


def _attempt_key(email):
    return email.strip().lower()[:150]  # 150 = gjatësia e kolonës users.email


def _ensure_not_locked(db, key):
    limit = config.MAX_LOGIN_ATTEMPTS
    window = config.LOGIN_LOCKOUT_MINUTES

    # Pastro përpjekjet që janë jashtë dritares kohore
    execute(
        db,
        "DELETE FROM login_attempts WHERE email = %s AND attempted_at <= NOW() - INTERVAL %s MINUTE",
        (key, window),
    )
    row = fetch_one(db, "SELECT COUNT(*) AS total FROM login_attempts WHERE email = %s", (key,))
    if row["total"] < limit:
        return

    # Bllokimi mbaron kur dështimi që e mban numrin te kufiri del nga dritarja
    wait = fetch_one(
        db,
        """SELECT TIMESTAMPDIFF(SECOND, NOW(), attempted_at + INTERVAL %s MINUTE) AS seconds
           FROM login_attempts WHERE email = %s
           ORDER BY attempted_at DESC, id DESC LIMIT 1 OFFSET %s""",
        (window, key, limit - 1),
    )
    seconds = max(int(wait["seconds"]), 1) if wait else window * 60
    minutes = math.ceil(seconds / 60)
    raise AppError(
        429,
        "TOO_MANY_ATTEMPTS",
        f"Too many failed login attempts. Try again in {minutes} minute(s).",
        headers={"Retry-After": str(seconds)},
    )


def login(db, data):
    email = data.email.strip().lower()
    key = _attempt_key(email)

    # Kontrolli bëhet PARA verifikimit të fjalëkalimit: gjatë bllokimit edhe fjalëkalimi i saktë refuzohet
    _ensure_not_locked(db, key)

    user = fetch_one(
        db,
        "SELECT id, password_hash FROM users WHERE email = %s",
        (email,),
    )
    # Mesazh i njëjtë për email të gabuar dhe fjalëkalim të gabuar
    if user is None or not verify_password(data.password, user["password_hash"]):
        execute(db, "INSERT INTO login_attempts (email) VALUES (%s)", (key,))
        raise AppError(401, "INVALID_CREDENTIALS", "Invalid email or password.")

    # Kyçje e suksesshme: numëruesi i dështimeve nisë nga zero
    execute(db, "DELETE FROM login_attempts WHERE email = %s", (key,))
    return {"access_token": create_access_token(user["id"]), "token_type": "bearer"}
