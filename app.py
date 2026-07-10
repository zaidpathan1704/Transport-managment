# app.py

from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
from config import Config
from utils.db import get_db, init_db
from utils.helpers import (login_required, admin_required, verify_password,
                           auto_assign_vehicle, auto_assign_driver,
                           get_dashboard_stats, is_admin)
from werkzeug.security import generate_password_hash
from datetime import datetime

app = Flask(__name__)
app.config.from_object(Config)

@app.context_processor
def inject_globals():
    return dict(is_admin=is_admin)

# ─── AUTH ────────────────────────────────────────────────────────────────────

@app.route('/', methods=['GET', 'POST'])
def login():
    if 'user_id' in session:
        return redirect(url_for('dashboard'))
    error = None
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '').strip()
        user = verify_password(username, password)
        if user:
            session['user_id']  = user['id']
            session['username'] = user['username']
            session['role']     = user['role']
            return redirect(url_for('dashboard'))
        else:
            error = 'Invalid username or password.'
    return render_template('auth/login.html', error=error)

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

# ─── DASHBOARD ───────────────────────────────────────────────────────────────

@app.route('/dashboard')
@login_required
def dashboard():
    stats = get_dashboard_stats()
    conn = get_db()
    recent_bookings = conn.execute('''
        SELECT b.id, b.customer_name, b.customer_phone, b.status, b.delivery_date,
               r.route_name, v.registration_number, d.full_name as driver_name,
               p.status as payment_status
        FROM bookings b
        LEFT JOIN routes r ON b.route_id = r.id
        LEFT JOIN vehicles v ON b.vehicle_id = v.id
        LEFT JOIN drivers d ON b.driver_id = d.id
        LEFT JOIN payments p ON p.booking_id = b.id
        ORDER BY b.created_at DESC LIMIT 5
    ''').fetchall()
    conn.close()
    return render_template('dashboard.html', stats=stats, recent_bookings=recent_bookings)

# ─── USER MANAGEMENT ─────────────────────────────────────────────────────────

@app.route('/users')
@admin_required
def users():
    conn = get_db()
    all_users = conn.execute(
        "SELECT id, username, role, is_active, created_at FROM users ORDER BY created_at DESC"
    ).fetchall()
    conn.close()
    return render_template('users.html', users=all_users)

@app.route('/users/add', methods=['POST'])
@admin_required
def add_user():
    username = request.form.get('username', '').strip()
    password = request.form.get('password', '').strip()
    if not username or not password:
        flash('Username and password are required.', 'error')
        return redirect(url_for('users'))
    if len(password) < 6:
        flash('Password must be at least 6 characters.', 'error')
        return redirect(url_for('users'))
    try:
        conn = get_db()
        conn.execute(
            "INSERT INTO users (username, password, role) VALUES (?, ?, 'admin')",
            (username, generate_password_hash(password))
        )
        conn.commit()
        conn.close()
        flash(f'Admin account created for {username}.', 'success')
    except Exception:
        flash('Error: Username already exists.', 'error')
    return redirect(url_for('users'))

@app.route('/users/toggle/<int:uid>', methods=['POST'])
@admin_required
def toggle_user(uid):
    if uid == session['user_id']:
        flash('You cannot deactivate your own account.', 'error')
        return redirect(url_for('users'))
    conn = get_db()
    user = conn.execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone()
    if user:
        new_status = 0 if user['is_active'] else 1
        conn.execute("UPDATE users SET is_active = ? WHERE id = ?", (new_status, uid))
        conn.commit()
        label = 'activated' if new_status else 'deactivated'
        flash(f'Account {label} successfully.', 'success')
    conn.close()
    return redirect(url_for('users'))

@app.route('/users/delete/<int:uid>', methods=['POST'])
@admin_required
def delete_user(uid):
    if uid == session['user_id']:
        flash('You cannot delete your own account.', 'error')
        return redirect(url_for('users'))
    conn = get_db()
    conn.execute("DELETE FROM users WHERE id = ?", (uid,))
    conn.commit()
    conn.close()
    flash('User account deleted.', 'success')
    return redirect(url_for('users'))

@app.route('/users/reset-password/<int:uid>', methods=['POST'])
@admin_required
def reset_password(uid):
    new_password = request.form.get('new_password', '').strip()
    if not new_password or len(new_password) < 6:
        flash('Password must be at least 6 characters.', 'error')
        return redirect(url_for('users'))
    conn = get_db()
    conn.execute(
        "UPDATE users SET password = ? WHERE id = ?",
        (generate_password_hash(new_password), uid)
    )
    conn.commit()
    conn.close()
    flash('Password reset successfully.', 'success')
    return redirect(url_for('users'))

# ─── VEHICLES ────────────────────────────────────────────────────────────────

@app.route('/vehicles')
@login_required
def vehicles():
    conn = get_db()
    all_vehicles = conn.execute(
        "SELECT * FROM vehicles ORDER BY created_at DESC"
    ).fetchall()
    conn.close()
    return render_template('vehicles.html', vehicles=all_vehicles)

@app.route('/vehicles/add', methods=['POST'])
@login_required
def add_vehicle():
    reg      = request.form.get('registration_number', '').strip().upper()
    vtype    = request.form.get('vehicle_type', '').strip()
    capacity = request.form.get('capacity', '').strip()
    if not reg or not vtype or not capacity:
        flash('All fields are required.', 'error')
        return redirect(url_for('vehicles'))
    try:
        conn = get_db()
        conn.execute(
            "INSERT INTO vehicles (registration_number, vehicle_type, capacity) VALUES (?, ?, ?)",
            (reg, vtype, int(capacity))
        )
        conn.commit()
        conn.close()
        flash('Vehicle added successfully.', 'success')
    except Exception:
        flash('Error: Registration number already exists.', 'error')
    return redirect(url_for('vehicles'))

@app.route('/vehicles/edit/<int:vid>', methods=['POST'])
@login_required
def edit_vehicle(vid):
    reg      = request.form.get('registration_number', '').strip().upper()
    vtype    = request.form.get('vehicle_type', '').strip()
    capacity = request.form.get('capacity', '').strip()
    status   = request.form.get('status', '').strip()
    conn = get_db()
    conn.execute(
        "UPDATE vehicles SET registration_number=?, vehicle_type=?, capacity=?, status=? WHERE id=?",
        (reg, vtype, int(capacity), status, vid)
    )
    conn.commit()
    conn.close()
    flash('Vehicle updated successfully.', 'success')
    return redirect(url_for('vehicles'))

@app.route('/vehicles/delete/<int:vid>', methods=['POST'])
@admin_required
def delete_vehicle(vid):
    conn = get_db()
    active = conn.execute(
        "SELECT id FROM bookings WHERE vehicle_id = ? AND status = 'Active'", (vid,)
    ).fetchone()
    if active:
        flash('Cannot delete vehicle assigned to an active booking.', 'error')
        conn.close()
        return redirect(url_for('vehicles'))
    conn.execute("UPDATE drivers SET vehicle_id = NULL WHERE vehicle_id = ?", (vid,))
    conn.execute("DELETE FROM vehicles WHERE id = ?", (vid,))
    conn.commit()
    conn.close()
    flash('Vehicle deleted.', 'success')
    return redirect(url_for('vehicles'))

# ─── DRIVERS ─────────────────────────────────────────────────────────────────

@app.route('/drivers')
@login_required
def drivers():
    conn = get_db()
    all_drivers = conn.execute('''
        SELECT d.*, v.registration_number as vehicle_reg
        FROM drivers d
        LEFT JOIN vehicles v ON d.vehicle_id = v.id
        ORDER BY d.created_at DESC
    ''').fetchall()
    all_vehicles = conn.execute(
        "SELECT * FROM vehicles ORDER BY registration_number"
    ).fetchall()
    conn.close()
    return render_template('drivers.html', drivers=all_drivers, vehicles=all_vehicles)

@app.route('/drivers/add', methods=['POST'])
@login_required
def add_driver():
    name       = request.form.get('full_name', '').strip()
    license_no = request.form.get('license_number', '').strip().upper()
    phone      = request.form.get('phone', '').strip()
    vehicle_id = request.form.get('vehicle_id', '').strip()
    if not name or not license_no or not phone:
        flash('Name, license and phone are required.', 'error')
        return redirect(url_for('drivers'))
    vehicle_id = int(vehicle_id) if vehicle_id else None
    try:
        conn = get_db()
        conn.execute(
            "INSERT INTO drivers (full_name, license_number, phone, vehicle_id) VALUES (?, ?, ?, ?)",
            (name, license_no, phone, vehicle_id)
        )
        conn.commit()
        conn.close()
        flash('Driver added successfully.', 'success')
    except Exception:
        flash('Error: License number already exists.', 'error')
    return redirect(url_for('drivers'))

@app.route('/drivers/edit/<int:did>', methods=['POST'])
@login_required
def edit_driver(did):
    name       = request.form.get('full_name', '').strip()
    license_no = request.form.get('license_number', '').strip().upper()
    phone      = request.form.get('phone', '').strip()
    status     = request.form.get('status', '').strip()
    vehicle_id = request.form.get('vehicle_id', '').strip()
    vehicle_id = int(vehicle_id) if vehicle_id else None
    conn = get_db()
    conn.execute(
        "UPDATE drivers SET full_name=?, license_number=?, phone=?, status=?, vehicle_id=? WHERE id=?",
        (name, license_no, phone, status, vehicle_id, did)
    )
    conn.commit()
    conn.close()
    flash('Driver updated successfully.', 'success')
    return redirect(url_for('drivers'))

@app.route('/drivers/delete/<int:did>', methods=['POST'])
@admin_required
def delete_driver(did):
    conn = get_db()
    active = conn.execute(
        "SELECT id FROM bookings WHERE driver_id = ? AND status = 'Active'", (did,)
    ).fetchone()
    if active:
        flash('Cannot delete driver assigned to an active booking.', 'error')
        conn.close()
        return redirect(url_for('drivers'))
    conn.execute("DELETE FROM drivers WHERE id = ?", (did,))
    conn.commit()
    conn.close()
    flash('Driver deleted.', 'success')
    return redirect(url_for('drivers'))

# ─── ROUTES ──────────────────────────────────────────────────────────────────

@app.route('/routes')
@login_required
def routes():
    conn = get_db()
    all_routes = conn.execute(
        "SELECT * FROM routes ORDER BY created_at DESC"
    ).fetchall()
    conn.close()
    return render_template('routes.html', routes=all_routes)

@app.route('/routes/add', methods=['POST'])
@login_required
def add_route():
    name        = request.form.get('route_name', '').strip()
    origin      = request.form.get('origin', '').strip()
    destination = request.form.get('destination', '').strip()
    distance    = request.form.get('distance_km', '').strip()
    hours       = request.form.get('estimated_hours', '').strip()
    if not all([name, origin, destination, distance, hours]):
        flash('All fields are required.', 'error')
        return redirect(url_for('routes'))
    conn = get_db()
    conn.execute(
        "INSERT INTO routes (route_name, origin, destination, distance_km, estimated_hours) VALUES (?, ?, ?, ?, ?)",
        (name, origin, destination, float(distance), float(hours))
    )
    conn.commit()
    conn.close()
    flash('Route added successfully.', 'success')
    return redirect(url_for('routes'))

@app.route('/routes/edit/<int:rid>', methods=['POST'])
@login_required
def edit_route(rid):
    name        = request.form.get('route_name', '').strip()
    origin      = request.form.get('origin', '').strip()
    destination = request.form.get('destination', '').strip()
    distance    = request.form.get('distance_km', '').strip()
    hours       = request.form.get('estimated_hours', '').strip()
    conn = get_db()
    conn.execute(
        "UPDATE routes SET route_name=?, origin=?, destination=?, distance_km=?, estimated_hours=? WHERE id=?",
        (name, origin, destination, float(distance), float(hours), rid)
    )
    conn.commit()
    conn.close()
    flash('Route updated successfully.', 'success')
    return redirect(url_for('routes'))

@app.route('/routes/delete/<int:rid>', methods=['POST'])
@admin_required
def delete_route(rid):
    conn = get_db()
    active = conn.execute(
        "SELECT id FROM bookings WHERE route_id = ? AND status IN ('Pending','Active')", (rid,)
    ).fetchone()
    if active:
        flash('Cannot delete route with active bookings.', 'error')
        conn.close()
        return redirect(url_for('routes'))
    conn.execute("DELETE FROM routes WHERE id = ?", (rid,))
    conn.commit()
    conn.close()
    flash('Route deleted.', 'success')
    return redirect(url_for('routes'))

# ─── BOOKINGS ────────────────────────────────────────────────────────────────

@app.route('/bookings')
@login_required
def bookings():
    conn = get_db()

    # ── KEY FIX: pass as 'all_routes' to match template variable ──
    all_routes = conn.execute(
        "SELECT id, route_name, origin, destination, distance_km, estimated_hours FROM routes ORDER BY route_name ASC"
    ).fetchall()

    try:
        all_bookings = conn.execute('''
            SELECT b.id, b.customer_name, b.customer_phone, b.status,
                   b.delivery_date, b.created_at,
                   r.route_name, r.distance_km, r.estimated_hours,
                   v.registration_number, d.full_name as driver_name,
                   p.status as payment_status, p.amount as payment_amount,
                   p.id as payment_id
            FROM bookings b
            LEFT JOIN routes   r ON b.route_id  = r.id
            LEFT JOIN vehicles v ON b.vehicle_id = v.id
            LEFT JOIN drivers  d ON b.driver_id  = d.id
            LEFT JOIN payments p ON p.booking_id = b.id
            ORDER BY b.created_at DESC
        ''').fetchall()
    except Exception:
        all_bookings = []

    conn.close()
    # ── KEY FIX: all_routes=all_routes not routes=all_routes ──
    return render_template('bookings.html', bookings=all_bookings, all_routes=all_routes)

@app.route('/bookings/add', methods=['POST'])
@login_required
def add_booking():
    customer       = request.form.get('customer_name', '').strip()
    customer_phone = request.form.get('customer_phone', '').strip()
    route_id       = request.form.get('route_id', '').strip()
    delivery_date  = request.form.get('delivery_date', '').strip()
    amount         = request.form.get('amount', '').strip()

    if not customer or not route_id or not delivery_date or not amount:
        flash('Customer name, route, delivery date and amount are required.', 'error')
        return redirect(url_for('bookings'))

    conn = get_db()
    route = conn.execute(
        "SELECT id FROM routes WHERE id = ?", (int(route_id),)
    ).fetchone()
    if not route:
        flash('Selected route does not exist.', 'error')
        conn.close()
        return redirect(url_for('bookings'))

    vehicle_id = auto_assign_vehicle()
    driver_id  = auto_assign_driver(vehicle_id) if vehicle_id else None

    try:
        cursor = conn.execute(
            '''INSERT INTO bookings
               (customer_name, customer_phone, route_id, vehicle_id, driver_id, delivery_date, status)
               VALUES (?, ?, ?, ?, ?, ?, 'Active')''',
            (customer, customer_phone, int(route_id), vehicle_id, driver_id, delivery_date)
        )
        booking_id = cursor.lastrowid
        conn.execute(
            "INSERT INTO payments (booking_id, amount, status) VALUES (?, ?, 'Unpaid')",
            (booking_id, float(amount))
        )
        if vehicle_id:
            conn.execute(
                "UPDATE vehicles SET status = 'On Trip' WHERE id = ?", (vehicle_id,)
            )
        if driver_id:
            conn.execute(
                "UPDATE drivers SET status = 'On Trip' WHERE id = ?", (driver_id,)
            )
        conn.commit()
        if not vehicle_id:
            flash('Booking created but no available vehicle found.', 'error')
        elif not driver_id:
            flash('Booking created but no available driver found.', 'error')
        else:
            flash('Booking created. Vehicle and driver auto-assigned.', 'success')
    except Exception as e:
        conn.rollback()
        flash(f'Error creating booking: {str(e)}', 'error')
    finally:
        conn.close()
    return redirect(url_for('bookings'))

@app.route('/bookings/complete/<int:bid>', methods=['POST'])
@login_required
def complete_booking(bid):
    conn = get_db()
    booking = conn.execute("SELECT * FROM bookings WHERE id = ?", (bid,)).fetchone()
    if not booking:
        flash('Booking not found.', 'error')
        conn.close()
        return redirect(url_for('bookings'))
    if booking['status'] != 'Active':
        flash('Only active bookings can be completed.', 'error')
        conn.close()
        return redirect(url_for('bookings'))
    conn.execute("UPDATE bookings SET status = 'Completed' WHERE id = ?", (bid,))
    if booking['vehicle_id']:
        conn.execute(
            "UPDATE vehicles SET status = 'Available' WHERE id = ?", (booking['vehicle_id'],)
        )
    if booking['driver_id']:
        conn.execute(
            "UPDATE drivers SET status = 'Available' WHERE id = ?", (booking['driver_id'],)
        )
    conn.commit()
    conn.close()
    flash('Booking completed. Vehicle and driver are now available.', 'success')
    return redirect(url_for('bookings'))

@app.route('/bookings/cancel/<int:bid>', methods=['POST'])
@login_required
def cancel_booking(bid):
    conn = get_db()
    booking = conn.execute("SELECT * FROM bookings WHERE id = ?", (bid,)).fetchone()
    if not booking:
        flash('Booking not found.', 'error')
        conn.close()
        return redirect(url_for('bookings'))
    if booking['status'] not in ('Active', 'Pending'):
        flash('Only active or pending bookings can be cancelled.', 'error')
        conn.close()
        return redirect(url_for('bookings'))
    conn.execute("UPDATE bookings SET status = 'Cancelled' WHERE id = ?", (bid,))
    if booking['vehicle_id']:
        conn.execute(
            "UPDATE vehicles SET status = 'Available' WHERE id = ?", (booking['vehicle_id'],)
        )
    if booking['driver_id']:
        conn.execute(
            "UPDATE drivers SET status = 'Available' WHERE id = ?", (booking['driver_id'],)
        )
    conn.commit()
    conn.close()
    flash('Booking cancelled. Vehicle and driver are now available.', 'success')
    return redirect(url_for('bookings'))

# ─── PAYMENTS ────────────────────────────────────────────────────────────────

@app.route('/payments')
@login_required
def payments():
    conn = get_db()
    all_payments = conn.execute('''
        SELECT p.*, b.customer_name, b.customer_phone, b.delivery_date,
               b.status as booking_status, r.route_name
        FROM payments p
        JOIN bookings b ON p.booking_id = b.id
        JOIN routes   r ON b.route_id   = r.id
        ORDER BY p.id DESC
    ''').fetchall()
    conn.close()
    return render_template('payments.html', payments=all_payments)

@app.route('/payments/pay/<int:pid>', methods=['POST'])
@login_required
def process_payment(pid):
    conn = get_db()
    payment = conn.execute("SELECT * FROM payments WHERE id = ?", (pid,)).fetchone()
    if not payment:
        conn.close()
        return jsonify({'success': False, 'message': 'Payment not found.'})
    if payment['status'] == 'Paid':
        conn.close()
        return jsonify({'success': False, 'message': 'Payment already completed.'})
    conn.execute(
        "UPDATE payments SET status = 'Paid', paid_at = ? WHERE id = ?",
        (datetime.now().strftime('%Y-%m-%d %H:%M:%S'), pid)
    )
    conn.commit()
    conn.close()
    return jsonify({'success': True, 'message': 'Payment Successful!'})

# ─── MAINTENANCE ─────────────────────────────────────────────────────────────

@app.route('/maintenance')
@login_required
def maintenance():
    conn = get_db()
    records = conn.execute('''
        SELECT m.*, v.registration_number, v.vehicle_type, v.status as vehicle_status
        FROM maintenance m
        JOIN vehicles v ON m.vehicle_id = v.id
        ORDER BY m.created_at DESC
    ''').fetchall()
    all_vehicles = conn.execute(
        "SELECT * FROM vehicles ORDER BY registration_number"
    ).fetchall()
    conn.close()
    return render_template('maintenance.html', records=records, vehicles=all_vehicles)

@app.route('/maintenance/add', methods=['POST'])
@login_required
def add_maintenance():
    vehicle_id  = request.form.get('vehicle_id', '').strip()
    description = request.form.get('description', '').strip()
    cost        = request.form.get('cost', '').strip()
    mdate       = request.form.get('maintenance_date', '').strip()
    if not all([vehicle_id, description, cost, mdate]):
        flash('All fields are required.', 'error')
        return redirect(url_for('maintenance'))
    conn = get_db()
    try:
        conn.execute(
            "INSERT INTO maintenance (vehicle_id, description, cost, maintenance_date) VALUES (?, ?, ?, ?)",
            (int(vehicle_id), description, float(cost), mdate)
        )
        conn.execute(
            "UPDATE vehicles SET status = 'Maintenance' WHERE id = ?", (int(vehicle_id),)
        )
        conn.commit()
        flash('Maintenance record added. Vehicle set to Maintenance.', 'success')
    except Exception as e:
        conn.rollback()
        flash(f'Error: {str(e)}', 'error')
    finally:
        conn.close()
    return redirect(url_for('maintenance'))

@app.route('/maintenance/resolve/<int:mid>', methods=['POST'])
@login_required
def resolve_maintenance(mid):
    conn = get_db()
    record = conn.execute("SELECT * FROM maintenance WHERE id = ?", (mid,)).fetchone()
    if record:
        conn.execute(
            "UPDATE vehicles SET status = 'Available' WHERE id = ?", (record['vehicle_id'],)
        )
        conn.commit()
        flash('Maintenance resolved. Vehicle is now Available.', 'success')
    else:
        flash('Record not found.', 'error')
    conn.close()
    return redirect(url_for('maintenance'))

@app.route('/maintenance/delete/<int:mid>', methods=['POST'])
@admin_required
def delete_maintenance(mid):
    conn = get_db()
    record = conn.execute("SELECT * FROM maintenance WHERE id = ?", (mid,)).fetchone()
    if record:
        conn.execute(
            "UPDATE vehicles SET status = 'Available' WHERE id = ?", (record['vehicle_id'],)
        )
        conn.execute("DELETE FROM maintenance WHERE id = ?", (mid,))
        conn.commit()
        flash('Maintenance deleted. Vehicle restored to Available.', 'success')
    conn.close()
    return redirect(url_for('maintenance'))

# ─── RUN ─────────────────────────────────────────────────────────────────────

if __name__ == '__main__':
    init_db()
    app.run(debug=True)