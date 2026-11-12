
import sqlite3
import hashlib
import secrets
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DATABASE_DIR = BASE_DIR / "instance"
DATABASE_PATH = DATABASE_DIR / "examination.db"
SCHEMA_PATH = BASE_DIR / "schema.sql"

ADMIN_NAME = "Administrator"
ADMIN_EMAIL = "admin@emp.com"
ADMIN_PASSWORD = "Admin@123"


def hash_password(password):
    salt = secrets.token_hex(16)
    password_hash = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        260000
    ).hex()

    return f"pbkdf2_sha256${salt}${password_hash}"


def verify_password(password, stored_hash):
    algorithm, salt, original_hash = stored_hash.split("$")

    if algorithm != "pbkdf2_sha256":
        return False

    password_hash = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        260000
    ).hex()

    return secrets.compare_digest(password_hash, original_hash)


def initialize_database():
    os.makedirs(DATABASE_DIR, exist_ok=True)

    connection = sqlite3.connect(DATABASE_PATH)
    connection.execute("PRAGMA foreign_keys = ON")

    with open(SCHEMA_PATH, "r", encoding="utf-8") as schema_file:
        connection.executescript(schema_file.read())

    admin = connection.execute(
        "SELECT user_id FROM users WHERE email = ?",
        (ADMIN_EMAIL,)
    ).fetchone()

    if admin is None:
        connection.execute(
            """
            INSERT INTO users (name, email, password_hash, role)
            VALUES (?, ?, ?, ?)
            """,
            (
                ADMIN_NAME,
                ADMIN_EMAIL,
                hash_password(ADMIN_PASSWORD),
                "admin"
            )
        )

    connection.commit()
    connection.close()

    print("Database initialized successfully.")
    print("All tables created successfully.")
    print("Admin account created or already exists.")


if __name__ == "__main__":
    initialize_database()
