"""Ekzekuton një skedar migrimi SQL mbi databazën që tregon .env.

Përdorimi (nga dosja backend, me venv të aktivizuar):
    python migrations/run_migration.py migrations/001_login_attempts.sql

Nuk ka nevojë për komandën `mysql` dhe punon njësoj në Windows, Mac dhe Linux.
Për të ekzekutuar mbi databazën në cloud, vendos përkohësisht vlerat e saj në .env
(DB_HOST, DB_USER, DB_PASSWORD, DB_NAME, DB_SSL_CA), ose vendosi si variabla ambienti.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import mysql.connector  # noqa: E402

from app import config  # noqa: E402


def read_statements(path):
    with open(path, encoding="utf-8") as file:
        lines = [line for line in file if not line.strip().startswith("--")]
    return [part.strip() for part in "".join(lines).split(";") if part.strip()]


def main():
    if len(sys.argv) != 2:
        print("Përdorimi: python migrations/run_migration.py migrations/EMRI.sql")
        sys.exit(1)
    path = sys.argv[1]
    if not os.path.isfile(path):
        print(f"Skedari nuk u gjet: {path}")
        sys.exit(1)

    statements = read_statements(path)
    print(f"Skedari:   {path} ({len(statements)} komanda)")
    print(f"Databaza:  {config.DB_NAME} në {config.DB_HOST}:{config.DB_PORT} (përdoruesi {config.DB_USER})")
    if input("Vazhdo? (y/n): ").strip().lower() != "y":
        print("Anuluar. Asgjë nuk u ndryshua.")
        sys.exit(0)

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

    try:
        connection = mysql.connector.connect(**options)
    except mysql.connector.Error as error:
        print(f"Nuk u lidh me databazën: {error}")
        sys.exit(1)

    cursor = connection.cursor()
    try:
        for statement in statements:
            cursor.execute(statement)
        connection.commit()
    except mysql.connector.Error as error:
        connection.rollback()
        print(f"Gabim gjatë ekzekutimit: {error}")
        sys.exit(1)
    finally:
        cursor.close()
        connection.close()
    print("Migrimi u ekzekutua me sukses.")


if __name__ == "__main__":
    main()
