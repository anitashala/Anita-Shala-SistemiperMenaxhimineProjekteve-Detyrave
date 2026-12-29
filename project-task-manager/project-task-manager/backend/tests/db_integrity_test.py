"""Teston kufizimet në nivel databaze (kërkesa 9), pa kaluar nga API-ja.

Ekzekutimi (nga dosja backend, me venv të aktivizuar):
    python tests/db_integrity_test.py

Përdor databazën që tregon .env. Krijon të dhëna të përkohshme dhe i fshin në fund.
Pas migrimit 003 (ose me schema.sql të re) çdo rresht duhet të tregojë PASS.
"""
import os
import sys
import uuid

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import mysql.connector  # noqa: E402

from app import config  # noqa: E402

options = {
    "host": config.DB_HOST,
    "port": config.DB_PORT,
    "user": config.DB_USER,
    "password": config.DB_PASSWORD,
    "database": config.DB_NAME,
}
if config.DB_SSL_CA:
    options["ssl_ca"] = config.DB_SSL_CA
    options["ssl_verify_cert"] = True

db = mysql.connector.connect(**options)
cur = db.cursor()
run = uuid.uuid4().hex[:8]
results = []


def check(code, name, ok, detail=""):
    results.append(ok)
    print(f"{'PASS' if ok else 'FAIL'}  {code}  {name}  {detail}")


def attempt(sql, params=()):
    """Kthen (True, None) nëse komanda kalon, ose (False, kodi i gabimit) nëse databaza e refuzon."""
    try:
        cur.execute(sql, params)
        return True, None
    except mysql.connector.Error as error:
        db.rollback()
        return False, error.errno


user_ids = []
project_id = None
try:
    for tag in ("owner", "member", "outsider"):
        cur.execute(
            "INSERT INTO users (full_name, email, password_hash) VALUES (%s, %s, %s)",
            (f"DB {tag}", f"db_{tag}_{run}@test.com", "x"),
        )
        user_ids.append(cur.lastrowid)
    owner, member, outsider = user_ids
    cur.execute("INSERT INTO projects (owner_id, name) VALUES (%s, %s)", (owner, f"DB test {run}"))
    project_id = cur.lastrowid
    cur.execute("INSERT INTO project_members (project_id, user_id, member_role) VALUES (%s, %s, 'OWNER')", (project_id, owner))
    cur.execute("INSERT INTO project_members (project_id, user_id, member_role) VALUES (%s, %s, 'MEMBER')", (project_id, member))
    db.commit()

    insert = "INSERT INTO tasks (project_id, assigned_to, created_by, title) VALUES (%s, %s, %s, %s)"

    ok, code = attempt(insert, (project_id, outsider, owner, "te nje i regjistruar jo-anetar"))
    check("D1", "Detyrë e caktuar te përdorues i regjistruar që NUK është anëtar refuzohet", not ok, f"(kodi {code})")

    ok, code = attempt(insert, (project_id, member, owner, "te anetari"))
    db.commit()
    check("D2", "Detyrë e caktuar te anëtar i projektit pranohet", ok)

    ok, code = attempt(insert, (project_id, None, owner, "e pacaktuar"))
    db.commit()
    check("D3", "Detyrë e pacaktuar (assigned_to = NULL) pranohet", ok)

    ok, code = attempt("UPDATE tasks SET assigned_to = %s WHERE project_id = %s AND title = 'e pacaktuar'", (outsider, project_id))
    check("D4", "Ndryshimi i përgjegjësit te një jo-anëtar refuzohet", not ok, f"(kodi {code})")

    ok, code = attempt("DELETE FROM project_members WHERE project_id = %s AND user_id = %s", (project_id, member))
    check("D5", "Anëtari me detyra të caktuara nuk mund të fshihet drejtpërdrejt", not ok, f"(kodi {code})")

    cur.execute("UPDATE tasks SET assigned_to = NULL WHERE project_id = %s AND assigned_to = %s", (project_id, member))
    ok, code = attempt("DELETE FROM project_members WHERE project_id = %s AND user_id = %s", (project_id, member))
    db.commit()
    check("D6", "Pasi detyrat e tij bëhen të pacaktuara, anëtari fshihet", ok)
finally:
    db.rollback()
    if project_id:
        cur.execute("DELETE FROM tasks WHERE project_id = %s", (project_id,))
        cur.execute("DELETE FROM projects WHERE id = %s", (project_id,))
    for user_id in user_ids:
        cur.execute("DELETE FROM users WHERE id = %s", (user_id,))
    db.commit()
    cur.close()
    db.close()

print(f"\nRezultati: {sum(results)}/{len(results)} PASS")
sys.exit(0 if all(results) and len(results) == 6 else 1)
