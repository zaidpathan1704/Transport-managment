# utils/helpers.py

from functools import wraps
from flask import session, redirect, url_for, flash
from werkzeug.security import check_password_hash
from utils.db import get_db


# ─── AUTH HELPERS ─────────────────────────────────────────────────────────────

def is_admin():
    """Returns True only if current user is admin."""
    return session.get('role') == 'admin'


def verify_password(username, password):
    """
    Check username + password against DB.
    Only allows admin accounts to login.
    """
    conn = get_db()
    user = conn.execute(
        "SELECT * FROM users WHERE username = ? AND is_active = 1 AND role = 'admin'",
        (username,)
    ).fetchone()
    conn.close()

    if user and check_password_hash(user['password'], password):
        return user
    return None


# ─── DECORATORS ───────────────────────────────────────────────────────────────

def login_required(f):
    """Block access if not logged in as admin."""
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'user_id' not in session:
            flash('Please log in to access this page.', 'error')
            return redirect(url_for('login'))
        if session.get('role') != 'admin':
            flash('Access denied. Administrator privileges required.', 'error')
            session.clear()
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated


def admin_required(f):
    """Same as login_required — all routes require admin now."""
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'user_id' not in session:
            flash('Please log in to access this page.', 'error')
            return redirect(url_for('login'))
        if session.get('role') != 'admin':
            flash('Access denied. Administrator privileges required.', 'error')
            session.clear()
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated


# ─── AUTO ASSIGN ──────────────────────────────────────────────────────────────

def auto_assign_vehicle():
    """Find and return the ID of the first Available vehicle."""
    conn = get_db()
    vehicle = conn.execute(
        "SELECT id FROM vehicles WHERE status = 'Available' ORDER BY id LIMIT 1"
    ).fetchone()
    conn.close()
    return vehicle['id'] if vehicle else None


def auto_assign_driver(vehicle_id=None):
    """
    Find and return the ID of the first Available driver.
    Prefers a driver assigned to the given vehicle_id if provided.
    """
    conn = get_db()
    driver = None

    if vehicle_id:
        driver = conn.execute(
            """SELECT id FROM drivers
               WHERE status = 'Available' AND vehicle_id = ?
               ORDER BY id LIMIT 1""",
            (vehicle_id,)
        ).fetchone()

    if not driver:
        driver = conn.execute(
            "SELECT id FROM drivers WHERE status = 'Available' ORDER BY id LIMIT 1"
        ).fetchone()

    conn.close()
    return driver['id'] if driver else None


# ─── DASHBOARD STATS ──────────────────────────────────────────────────────────

def get_dashboard_stats():
    """Return dict of stats for dashboard cards."""
    conn = get_db()

    total_vehicles   = conn.execute("SELECT COUNT(*) FROM vehicles").fetchone()[0]
    total_drivers    = conn.execute("SELECT COUNT(*) FROM drivers").fetchone()[0]
    active_bookings  = conn.execute(
        "SELECT COUNT(*) FROM bookings WHERE status = 'Active'"
    ).fetchone()[0]
    completed_trips  = conn.execute(
        "SELECT COUNT(*) FROM bookings WHERE status = 'Completed'"
    ).fetchone()[0]
    pending_bookings = conn.execute(
        "SELECT COUNT(*) FROM bookings WHERE status = 'Pending'"
    ).fetchone()[0]
    total_revenue    = conn.execute(
        "SELECT COALESCE(SUM(amount), 0) FROM payments WHERE status = 'Paid'"
    ).fetchone()[0]

    conn.close()

    return {
        'total_vehicles':   total_vehicles,
        'total_drivers':    total_drivers,
        'active_bookings':  active_bookings,
        'completed_trips':  completed_trips,
        'pending_bookings': pending_bookings,
        'total_revenue':    total_revenue,
    }