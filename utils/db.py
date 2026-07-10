# utils/db.py

import sqlite3
import os
from werkzeug.security import generate_password_hash

DB_PATH = os.path.join('instance', 'database.db')


def get_db():
    os.makedirs('instance', exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    os.makedirs('instance', exist_ok=True)
    conn = get_db()

    # ── USERS (admin only) ────────────────────────────────────────────────────
    conn.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            username   TEXT    NOT NULL UNIQUE,
            password   TEXT    NOT NULL,
            role       TEXT    NOT NULL DEFAULT 'admin',
            is_active  INTEGER NOT NULL DEFAULT 1,
            created_at TEXT    NOT NULL DEFAULT (datetime('now','localtime'))
        )
    ''')

    # ── VEHICLES ──────────────────────────────────────────────────────────────
    conn.execute('''
        CREATE TABLE IF NOT EXISTS vehicles (
            id                  INTEGER PRIMARY KEY AUTOINCREMENT,
            registration_number TEXT    NOT NULL UNIQUE,
            vehicle_type        TEXT    NOT NULL,
            capacity            INTEGER NOT NULL,
            status              TEXT    NOT NULL DEFAULT 'Available',
            created_at          TEXT    NOT NULL DEFAULT (datetime('now','localtime'))
        )
    ''')

    # ── DRIVERS ───────────────────────────────────────────────────────────────
    conn.execute('''
        CREATE TABLE IF NOT EXISTS drivers (
            id             INTEGER PRIMARY KEY AUTOINCREMENT,
            full_name      TEXT    NOT NULL,
            license_number TEXT    NOT NULL UNIQUE,
            phone          TEXT    NOT NULL,
            status         TEXT    NOT NULL DEFAULT 'Available',
            vehicle_id     INTEGER REFERENCES vehicles(id) ON DELETE SET NULL,
            created_at     TEXT    NOT NULL DEFAULT (datetime('now','localtime'))
        )
    ''')

    # ── ROUTES ────────────────────────────────────────────────────────────────
    conn.execute('''
        CREATE TABLE IF NOT EXISTS routes (
            id               INTEGER PRIMARY KEY AUTOINCREMENT,
            route_name       TEXT    NOT NULL,
            origin           TEXT    NOT NULL,
            destination      TEXT    NOT NULL,
            distance_km      REAL    NOT NULL,
            estimated_hours  REAL    NOT NULL,
            created_at       TEXT    NOT NULL DEFAULT (datetime('now','localtime'))
        )
    ''')

    # ── BOOKINGS ──────────────────────────────────────────────────────────────
    conn.execute('''
        CREATE TABLE IF NOT EXISTS bookings (
            id             INTEGER PRIMARY KEY AUTOINCREMENT,
            customer_name  TEXT    NOT NULL,
            customer_phone TEXT,
            route_id       INTEGER NOT NULL REFERENCES routes(id),
            vehicle_id     INTEGER REFERENCES vehicles(id) ON DELETE SET NULL,
            driver_id      INTEGER REFERENCES drivers(id)  ON DELETE SET NULL,
            status         TEXT    NOT NULL DEFAULT 'Active',
            delivery_date  TEXT    NOT NULL,
            created_at     TEXT    NOT NULL DEFAULT (datetime('now','localtime'))
        )
    ''')

    # ── PAYMENTS ──────────────────────────────────────────────────────────────
    conn.execute('''
        CREATE TABLE IF NOT EXISTS payments (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            booking_id INTEGER NOT NULL UNIQUE REFERENCES bookings(id) ON DELETE CASCADE,
            amount     REAL    NOT NULL,
            status     TEXT    NOT NULL DEFAULT 'Unpaid',
            paid_at    TEXT,
            created_at TEXT    NOT NULL DEFAULT (datetime('now','localtime'))
        )
    ''')

    # ── MAINTENANCE ───────────────────────────────────────────────────────────
    conn.execute('''
        CREATE TABLE IF NOT EXISTS maintenance (
            id               INTEGER PRIMARY KEY AUTOINCREMENT,
            vehicle_id       INTEGER NOT NULL REFERENCES vehicles(id) ON DELETE CASCADE,
            description      TEXT    NOT NULL,
            cost             REAL    NOT NULL DEFAULT 0,
            maintenance_date TEXT    NOT NULL,
            created_at       TEXT    NOT NULL DEFAULT (datetime('now','localtime'))
        )
    ''')

    # ── DEFAULT ADMIN USER ────────────────────────────────────────────────────
    existing = conn.execute(
        "SELECT id FROM users WHERE username = 'admin'"
    ).fetchone()

    if not existing:
        conn.execute(
            "INSERT INTO users (username, password, role) VALUES (?, ?, 'admin')",
            ('admin', generate_password_hash('admin123'))
        )

    conn.commit()
    conn.close()
    print("Database initialized. Default admin: admin / admin123")