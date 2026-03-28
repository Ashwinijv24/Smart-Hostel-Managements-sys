
"""
Hostel Management System - QR Code Based Check-in & Facility Monitoring

HOW IT WORKS:
=============
Each hostel area has a QR code:
  - Mess QR
  - Study Hall QR
  - Laundry QR
  - Water Point QR

When a student scans a QR code:
  - System records Student ID
  - System records Area
  - System records Time

TECHNOLOGY STACK:
  - Backend: Python Flask
  - QR Generation: QR generator library
  - QR Scanning: JavaScript QR scanner
  - Database: SQLite
"""

from flask import Flask, render_template, request, redirect, url_for, jsonify, session, send_file
import sqlite3
from datetime import datetime, timedelta
from werkzeug.security import generate_password_hash, check_password_hash
import os
import qrcode
from io import BytesIO
import base64
import uuid
from collections import defaultdict
import statistics

app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY', 'dev-secret-key-change-in-production')
DB = "database.db"

def get_db():
    return sqlite3.connect(DB)

# Initialize database immediately when module loads
def init_db():
    conn = get_db()
    cur = conn.cursor()
    cur.execute("""
    CREATE TABLE IF NOT EXISTS wardens(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        password TEXT NOT NULL,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    )
    """)
    cur.execute("""
    CREATE TABLE IF NOT EXISTS parents(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        parent_id TEXT UNIQUE NOT NULL,
        name TEXT NOT NULL,
        email TEXT UNIQUE NOT NULL,
        phone TEXT,
        student_id TEXT NOT NULL,
        password TEXT NOT NULL,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(student_id) REFERENCES students(student_id)
    )
    """)
    cur.execute("""
    CREATE TABLE IF NOT EXISTS students(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        student_id TEXT UNIQUE NOT NULL,
        name TEXT NOT NULL,
        department TEXT NOT NULL,
        room_no TEXT NOT NULL,
        email TEXT UNIQUE NOT NULL,
        password TEXT NOT NULL,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    )
    """)
    cur.execute("""
    CREATE TABLE IF NOT EXISTS checkins(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        student_id TEXT NOT NULL,
        area TEXT NOT NULL,
        checkin_time TEXT NOT NULL,
        FOREIGN KEY(student_id) REFERENCES students(student_id)
    )
    """)
    cur.execute("""
    CREATE TABLE IF NOT EXISTS complaints(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        student_id TEXT NOT NULL,
        facility TEXT NOT NULL,
        description TEXT NOT NULL,
        date TEXT NOT NULL,
        status TEXT DEFAULT 'Open',
        FOREIGN KEY(student_id) REFERENCES students(student_id)
    )
    """)
    cur.execute("""
    CREATE TABLE IF NOT EXISTS maintenance_logs(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        facility TEXT NOT NULL,
        repair_date TEXT,
        technician TEXT,
        remarks TEXT,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    )
    """)
    cur.execute("""
    CREATE TABLE IF NOT EXISTS leave_requests(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        student_id TEXT NOT NULL,
        reason TEXT NOT NULL,
        start_date TEXT NOT NULL,
        end_date TEXT NOT NULL,
        parent_approval TEXT DEFAULT 'Pending',
        admin_approval TEXT DEFAULT 'Pending',
        parent_gate_pass_permission TEXT DEFAULT 'Pending',
        approval_qr_code TEXT,
        qr_code TEXT,
        gate_pass_used INTEGER DEFAULT 0,
        exit_confirmed INTEGER DEFAULT 0,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(student_id) REFERENCES students(student_id)
    )
    """)
    cur.execute("""
    CREATE TABLE IF NOT EXISTS pg_accommodations(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        location TEXT NOT NULL,
        latitude REAL,
        longitude REAL,
        price_range TEXT,
        room_type TEXT,
        facilities TEXT,
        rating REAL,
        contact TEXT,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    )
    """)
    cur.execute("""
    CREATE TABLE IF NOT EXISTS essential_services(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        service_type TEXT NOT NULL,
        name TEXT NOT NULL,
        location TEXT NOT NULL,
        latitude REAL,
        longitude REAL,
        rating REAL,
        contact TEXT,
        distance_km REAL,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    )
    """)
    cur.execute("""
    CREATE TABLE IF NOT EXISTS hostel_notices(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT NOT NULL,
        content TEXT NOT NULL,
        posted_by TEXT NOT NULL,
        posted_date TEXT DEFAULT CURRENT_TIMESTAMP,
        expiry_date TEXT
    )
    """)
    cur.execute("""
    CREATE TABLE IF NOT EXISTS fee_tracking(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        student_id TEXT NOT NULL,
        amount REAL NOT NULL,
        due_date TEXT NOT NULL,
        paid_date TEXT,
        status TEXT DEFAULT 'Pending',
        FOREIGN KEY(student_id) REFERENCES students(student_id)
    )
    """)
    cur.execute("""
    CREATE TABLE IF NOT EXISTS student_requirements(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        student_id TEXT NOT NULL,
        student_name TEXT NOT NULL,
        office_location TEXT,
        min_budget INTEGER,
        max_budget INTEGER,
        preferred_area TEXT,
        sharing_type TEXT,
        facilities TEXT,
        distance_preference TEXT,
        safety_preference TEXT,
        gender TEXT,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(student_id) REFERENCES students(student_id)
    )
    """)
    cur.execute("""
    CREATE TABLE IF NOT EXISTS pg_requests(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        student_id TEXT NOT NULL,
        full_name TEXT NOT NULL,
        min_budget INTEGER,
        max_budget INTEGER,
        preferred_area TEXT,
        sharing_type TEXT,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
        status TEXT DEFAULT 'Pending',
        email TEXT,
        phone TEXT,
        gender TEXT,
        office_location TEXT,
        distance_preference TEXT,
        safety_preference TEXT,
        facilities TEXT,
        special_requirements TEXT,
        FOREIGN KEY(student_id) REFERENCES students(student_id)
    )
    """)
    cur.execute("""
    CREATE TABLE IF NOT EXISTS behavior_reports(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        student_id TEXT NOT NULL,
        warden_id TEXT NOT NULL,
        title TEXT NOT NULL,
        description TEXT NOT NULL,
        behavior_category TEXT NOT NULL,
        rating INTEGER,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
        status TEXT DEFAULT 'Submitted',
        FOREIGN KEY(student_id) REFERENCES students(student_id),
        FOREIGN KEY(warden_id) REFERENCES wardens(username)
    )
    """)
    conn.commit()
    conn.close()
    
    # Create default warden if not exists
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT * FROM wardens WHERE username = ?", ("admin",))
    if not cur.fetchone():
        hashed_password = generate_password_hash("admin123")
        cur.execute("INSERT INTO wardens(username, password) VALUES(?, ?)", ("admin", hashed_password))
        conn.commit()
    conn.close()
    
    # Create default test students if not exists
    test_students = [
        ("STU001", "John Doe", "Computer Science", "101", "john@example.com"),
        ("STU002", "Sarah Smith", "Electronics Engineering", "102", "sarah@example.com"),
        ("STU003", "Raj Kumar", "Mechanical Engineering", "103", "raj@example.com"),
        ("STU004", "Priya Sharma", "Civil Engineering", "104", "priya@example.com"),
        ("STU005", "Mike Johnson", "Information Technology", "105", "mike@example.com"),
    ]
    
    conn = get_db()
    cur = conn.cursor()
    for student_id, name, dept, room, email in test_students:
        cur.execute("SELECT * FROM students WHERE student_id = ? OR email = ?", (student_id, email))
        if not cur.fetchone():
            hashed_password = generate_password_hash("password123")
            try:
                cur.execute("""
                    INSERT INTO students(student_id, name, department, room_no, email, password)
                    VALUES(?, ?, ?, ?, ?, ?)
                """, (student_id, name, dept, room, email, hashed_password))
                conn.commit()
            except sqlite3.IntegrityError:
                pass  # Student already exists
    conn.close()
    
    # Create default test parent if not exists
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT * FROM parents WHERE parent_id = ? OR email = ?", ("PAR001", "jane@example.com"))
    if not cur.fetchone():
        hashed_password = generate_password_hash("password123")
        try:
            cur.execute("""
                INSERT INTO parents(parent_id, name, email, phone, student_id, password)
                VALUES(?, ?, ?, ?, ?, ?)
            """, ("PAR001", "Jane Doe", "jane@example.com", "9876543210", "STU001", hashed_password))
            conn.commit()
        except sqlite3.IntegrityError:
            pass  # Parent already exists
    conn.close()
    
    # Add sample check-in data for crowd monitoring
    sample_checkins = [
        ("STU001", "Mess", "2026-03-16 07:30:00"),
        ("STU002", "Mess", "2026-03-16 07:45:00"),
        ("STU003", "Study Hall", "2026-03-16 08:00:00"),
        ("STU004", "Laundry", "2026-03-16 08:15:00"),
        ("STU005", "Water Point", "2026-03-16 08:30:00"),
        ("STU001", "Study Hall", "2026-03-16 09:00:00"),
        ("STU002", "Laundry", "2026-03-16 09:15:00"),
        ("STU003", "Mess", "2026-03-16 12:00:00"),
        ("STU004", "Study Hall", "2026-03-16 14:00:00"),
        ("STU005", "Mess", "2026-03-16 19:00:00"),
    ]
    
    conn = get_db()
    cur = conn.cursor()
    for student_id, area, checkin_time in sample_checkins:
        try:
            cur.execute("""
                INSERT INTO checkins(student_id, area, checkin_time)
                VALUES(?, ?, ?)
            """, (student_id, area, checkin_time))
        except sqlite3.IntegrityError:
            pass
    conn.commit()
    conn.close()
    
    # Add sample complaints
    sample_complaints = [
        ("STU001", "WiFi", "WiFi not working in room 101", "2026-03-15", "Open"),
        ("STU002", "Water Tank", "Water tank empty", "2026-03-15", "Pending"),
        ("STU003", "Lights", "Lights not working in study hall", "2026-03-14", "Fixed"),
        ("STU004", "Fan", "Fan broken in room 104", "2026-03-16", "Open"),
        ("STU005", "Washing Machine", "Washing machine not working", "2026-03-16", "Pending"),
    ]
    
    conn = get_db()
    cur = conn.cursor()
    for student_id, facility, description, date, status in sample_complaints:
        try:
            cur.execute("""
                INSERT INTO complaints(student_id, facility, description, date, status)
                VALUES(?, ?, ?, ?, ?)
            """, (student_id, facility, description, date, status))
        except sqlite3.IntegrityError:
            pass
    conn.commit()
    conn.close()
    
    # Add sample fees
    sample_fees = [
        ("STU001", 5000, "2026-04-01", None, "Pending"),
        ("STU002", 5000, "2026-04-01", "2026-03-15", "Paid"),
        ("STU003", 5000, "2026-04-01", None, "Pending"),
        ("STU004", 5000, "2026-04-01", None, "Pending"),
        ("STU005", 5000, "2026-04-01", "2026-03-10", "Paid"),
    ]
    
    conn = get_db()
    cur = conn.cursor()
    for student_id, amount, due_date, paid_date, status in sample_fees:
        try:
            cur.execute("""
                INSERT INTO fee_tracking(student_id, amount, due_date, paid_date, status)
                VALUES(?, ?, ?, ?, ?)
            """, (student_id, amount, due_date, paid_date, status))
        except sqlite3.IntegrityError:
            pass
    conn.commit()
    conn.close()
    
    # Add sample PG accommodations
    sample_pgs = [
        # Bangalore PGs
        ("Cozy Corner PG", "Koramangala, Bangalore", 12.9352, 77.6245, "₹4,000-₹6,000", "Single", "WiFi, AC, Laundry, Food", 4.5, "9876543210"),
        ("Home Away Home", "Indiranagar, Bangalore", 13.0011, 77.6398, "₹5,000-₹7,000", "Double", "WiFi, AC, Laundry, Attached Bathroom", 4.3, "9876543211"),
        ("Tech Hub PG", "Whitefield, Bangalore", 13.0011, 77.7399, "₹6,000-₹8,000", "Single", "WiFi, AC, Food, Parking", 4.7, "9876543212"),
        ("Budget Stay", "Marathahalli, Bangalore", 13.0011, 77.6899, "₹3,500-₹5,000", "Triple", "WiFi, Laundry, Food", 4.0, "9876543213"),
        ("Premium Rooms", "Bellandur, Bangalore", 12.9698, 77.6899, "₹7,000-₹10,000", "Single", "WiFi, AC, Laundry, Attached Bathroom, Parking", 4.8, "9876543214"),
        
        # Chennai PGs
        ("Marina View PG", "T. Nagar, Chennai", 13.0418, 80.2341, "₹5,000-₹7,000", "Single", "WiFi, AC, Laundry, Food", 4.6, "9444123456"),
        ("IT Park Residency", "OMR, Chennai", 12.8956, 80.2267, "₹6,000-₹8,500", "Double", "WiFi, AC, Parking, Attached Bathroom", 4.7, "9444123457"),
        ("Student Paradise", "Anna Nagar, Chennai", 13.0850, 80.2101, "₹4,500-₹6,500", "Double", "WiFi, AC, Food, Laundry", 4.4, "9444123458"),
        ("Budget Comfort", "Velachery, Chennai", 12.9756, 80.2207, "₹3,500-₹5,000", "Triple", "WiFi, Food, Laundry", 4.1, "9444123459"),
        ("Tech City PG", "Sholinganallur, Chennai", 12.9010, 80.2279, "₹5,500-₹7,500", "Single", "WiFi, AC, Parking, Food", 4.5, "9444123460"),
        ("Metro Stay", "Adyar, Chennai", 13.0067, 80.2206, "₹6,500-₹9,000", "Single", "WiFi, AC, Laundry, Attached Bathroom, Parking", 4.8, "9444123461"),
        ("Cozy Nest", "Mylapore, Chennai", 13.0339, 80.2619, "₹4,000-₹6,000", "Double", "WiFi, AC, Food, Laundry", 4.3, "9444123462"),
        ("Phoenix Residency", "Porur, Chennai", 13.0382, 80.1561, "₹5,000-₹7,000", "Double", "WiFi, AC, Laundry, Attached Bathroom", 4.4, "9444123463"),
        ("Smart Living PG", "Tambaram, Chennai", 12.9249, 80.1000, "₹3,000-₹4,500", "Triple", "WiFi, Food, Laundry", 3.9, "9444123464"),
        ("Executive Suites", "Nungambakkam, Chennai", 13.0732, 80.2609, "₹7,000-₹10,000", "Single", "WiFi, AC, Laundry, Attached Bathroom, Parking, Food", 4.9, "9444123465"),
        ("Green Valley PG", "Chromepet, Chennai", 12.9516, 80.1462, "₹4,200-₹6,200", "Double", "WiFi, AC, Food, Laundry", 4.2, "9444123466"),
        ("City Center Stay", "Egmore, Chennai", 13.0732, 80.2609, "₹4,800-₹6,800", "Double", "WiFi, AC, Laundry, Attached Bathroom", 4.3, "9444123467"),
        ("Affordable Haven", "Guduvanchery, Chennai", 12.8449, 80.0618, "₹2,800-₹4,000", "Triple", "WiFi, Food", 3.8, "9444123468"),
        ("Premium Lodge", "Besant Nagar, Chennai", 13.0067, 80.2679, "₹6,000-₹8,000", "Single", "WiFi, AC, Parking, Attached Bathroom", 4.6, "9444123469"),
        ("Student Hub", "Perungudi, Chennai", 12.9634, 80.2467, "₹5,200-₹7,200", "Double", "WiFi, AC, Food, Laundry, Parking", 4.5, "9444123470"),
    ]
    
    conn = get_db()
    cur = conn.cursor()
    for name, location, lat, lon, price, room_type, facilities, rating, contact in sample_pgs:
        try:
            cur.execute("SELECT * FROM pg_accommodations WHERE name = ?", (name,))
            if not cur.fetchone():
                cur.execute("""
                    INSERT INTO pg_accommodations(name, location, latitude, longitude, price_range, room_type, facilities, rating, contact)
                    VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (name, location, lat, lon, price, room_type, facilities, rating, contact))
        except sqlite3.IntegrityError:
            pass
    conn.commit()
    conn.close()
    
    # Add sample behavior reports
    sample_behavior_reports = [
        ("STU001", "admin", "Excellent Academic Performance", "John has demonstrated outstanding performance in all academic subjects. He consistently participates in class discussions and shows great initiative in completing assignments. His dedication to studies is commendable and he serves as a role model for other students.", "Academic", 5),
        ("STU002", "admin", "Good Discipline and Conduct", "Sarah maintains excellent discipline and follows all hostel rules. She is respectful to staff and fellow students. Her conduct in common areas is exemplary and she contributes positively to the hostel community.", "Discipline", 4),
        ("STU003", "admin", "Attendance and Punctuality Issues", "Raj has been irregular with attendance in recent weeks. While his academic work is satisfactory, he needs to improve his punctuality and attendance record. A meeting with parents is recommended to address this concern.", "Attendance", 2),
        ("STU004", "admin", "Outstanding Social Behavior", "Priya is an excellent team player and actively participates in hostel activities and events. She shows great leadership qualities and is well-liked by her peers. Her positive attitude contributes significantly to the hostel environment.", "Social", 5),
        ("STU005", "admin", "Hostel Rules Compliance - Needs Improvement", "Mike has been found violating hostel rules on multiple occasions including noise complaints and unauthorized guests. He needs to be more mindful of hostel regulations and show better compliance going forward.", "Hostel", 2),
    ]
    
    conn = get_db()
    cur = conn.cursor()
    for student_id, warden_id, title, description, category, rating in sample_behavior_reports:
        try:
            cur.execute("SELECT * FROM behavior_reports WHERE student_id = ? AND title = ?", (student_id, title))
            if not cur.fetchone():
                cur.execute("""
                    INSERT INTO behavior_reports(student_id, warden_id, title, description, behavior_category, rating, status)
                    VALUES(?, ?, ?, ?, ?, ?, ?)
                """, (student_id, warden_id, title, description, category, rating, "Submitted"))
                conn.commit()
        except sqlite3.IntegrityError:
            pass
    conn.close()
    
    # Add sample leave requests
    sample_leave_requests = [
        ("STU001", "Home visit", "2026-03-20", "2026-03-22", "Pending", "Pending"),
        ("STU002", "Family emergency", "2026-03-21", "2026-03-23", "Approved", "Pending"),
        ("STU003", "Medical appointment", "2026-03-22", "2026-03-22", "Pending", "Pending"),
    ]
    
    conn = get_db()
    cur = conn.cursor()
    for student_id, reason, start_date, end_date, parent_approval, admin_approval in sample_leave_requests:
        try:
            cur.execute("SELECT * FROM leave_requests WHERE student_id = ? AND reason = ? AND start_date = ?", (student_id, reason, start_date))
            if not cur.fetchone():
                cur.execute("""
                    INSERT INTO leave_requests(student_id, reason, start_date, end_date, parent_approval, admin_approval)
                    VALUES(?, ?, ?, ?, ?, ?)
                """, (student_id, reason, start_date, end_date, parent_approval, admin_approval))
                conn.commit()
        except sqlite3.IntegrityError:
            pass
    conn.close()

# Initialize database when module loads
init_db()

@app.route("/")
def index():
    return render_template("index.html")

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        student_id = request.form.get("student_id", "")
        name = request.form.get("name", "")
        department = request.form.get("department", "")
        room_no = request.form.get("room_no", "")
        email = request.form.get("email", "")
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        if not all([student_id, name, department, room_no, email, password, confirm_password]):
            return render_template("register.html", error="Please fill in all fields")

        if password != confirm_password:
            return render_template("register.html", error="Passwords do not match")

        try:
            conn = get_db()
            cur = conn.cursor()
            hashed_password = generate_password_hash(password)
            cur.execute("""
                INSERT INTO students(student_id, name, department, room_no, email, password)
                VALUES(?, ?, ?, ?, ?, ?)
            """, (student_id, name, department, room_no, email, hashed_password))
            conn.commit()
            conn.close()
            return redirect(url_for("login"))
        except sqlite3.IntegrityError:
            return render_template("register.html", error="Student ID or Email already exists")

    return render_template("register.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        student_id = request.form.get("student_id", "")
        password = request.form.get("password", "")
        
        if not student_id or not password:
            return render_template("login.html", error="Please fill in all fields")

        conn = get_db()
        cur = conn.cursor()
        cur.execute("SELECT * FROM students WHERE student_id = ?", (student_id,))
        student = cur.fetchone()
        conn.close()

        if student and check_password_hash(student[6], password):
            session["student_id"] = student[1]
            session["name"] = student[2]
            return redirect(url_for("dashboard"))
        else:
            return render_template("login.html", error="Invalid credentials")

    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("index"))

@app.route("/warden-login", methods=["GET", "POST"])
def warden_login():
    if request.method == "POST":
        warden_id = request.form.get("warden_id", "")
        password = request.form.get("password", "")

        conn = get_db()
        cur = conn.cursor()
        cur.execute("SELECT * FROM wardens WHERE username = ?", (warden_id,))
        warden = cur.fetchone()
        conn.close()

        if warden and check_password_hash(warden[2], password):
            session["warden_id"] = warden[0]
            session["warden_username"] = warden[1]
            session["is_warden"] = True
            return redirect(url_for("warden_dashboard"))
        else:
            return render_template("warden_login.html", error="Invalid credentials")

    return render_template("warden_login.html")

@app.route("/warden-logout")
def warden_logout():
    session.clear()
    return redirect(url_for("index"))

@app.route("/parent-login", methods=["GET", "POST"])
def parent_login():
    if request.method == "POST":
        parent_id = request.form.get("parent_id", "")
        password = request.form.get("password", "")
        
        if not parent_id or not password:
            return render_template("parent_login.html", error="Please fill in all fields")

        conn = get_db()
        cur = conn.cursor()
        cur.execute("SELECT * FROM parents WHERE parent_id = ?", (parent_id,))
        parent = cur.fetchone()
        conn.close()

        if parent and check_password_hash(parent[6], password):
            session["parent_id"] = parent[1]
            session["parent_name"] = parent[2]
            session["parent_email"] = parent[3]
            session["is_parent"] = True
            # Don't set student_id here - let parent choose which student to view
            return redirect(url_for("parent_select_student"))
        else:
            return render_template("parent_login.html", error="Invalid credentials")

    return render_template("parent_login.html")

@app.route("/parent-logout")
def parent_logout():
    session.clear()
    return redirect(url_for("index"))

def parent_required(f):
    """Decorator to check if user is parent."""
    from functools import wraps
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if "parent_id" not in session:
            return redirect(url_for("parent_login"))
        return f(*args, **kwargs)
    return decorated_function

def warden_required(f):
    """Decorator to check if user is warden."""
    from functools import wraps
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if "warden_id" not in session:
            return redirect(url_for("warden_login"))
        return f(*args, **kwargs)
    return decorated_function

def login_required(f):
    """Decorator to check if user is logged in."""
    from functools import wraps
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if "student_id" not in session:
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorated_function

@app.route("/parent-select-student", methods=["GET", "POST"])
@parent_required
def parent_select_student():
    """Parent selects which student to view records for."""
    if request.method == "POST":
        student_id = request.form.get("student_id", "").strip()
        
        if not student_id:
            return render_template("parent_select_student.html", error="Please enter a Student ID")
        
        # Get parent's linked student ID from database
        conn = get_db()
        cur = conn.cursor()
        cur.execute("SELECT student_id FROM parents WHERE parent_id = ?", (session.get("parent_id"),))
        parent_record = cur.fetchone()
        
        if not parent_record:
            conn.close()
            return render_template("parent_select_student.html", error="Parent record not found")
        
        parent_student_id = parent_record[0]
        
        # Verify the entered student ID matches the parent's linked student
        if student_id != parent_student_id:
            conn.close()
            return render_template("parent_select_student.html", 
                                 error="You can only view your own child's records. Access denied.")
        
        # Verify student exists
        cur.execute("SELECT student_id, name FROM students WHERE student_id = ?", (student_id,))
        student = cur.fetchone()
        conn.close()
        
        if not student:
            return render_template("parent_select_student.html", error="Student ID not found")
        
        # Set the selected student in session
        session["student_id"] = student_id
        session["selected_student_name"] = student[1]
        return redirect(url_for("parent_dashboard"))
    
    return render_template("parent_select_student.html", parent_name=session.get("parent_name"))


@app.route("/checkin", methods=["GET","POST"])
@login_required
def checkin():
    if request.method == "POST":
        area = request.form["area"]
        checkin_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        conn = get_db()
        cur = conn.cursor()
        cur.execute("INSERT INTO checkins(student_id, area, checkin_time) VALUES(?, ?, ?)",
                   (session["student_id"], area, checkin_time))
        conn.commit()
        conn.close()

        return redirect(url_for("dashboard"))
    return render_template("checkin.html")

def get_crowd_level(count):
    """Determine crowd level based on student count."""
    if count <= 5:
        return "Low", "🟢"
    elif count <= 15:
        return "Medium", "🟡"
    else:
        return "High", "🔴"

def get_peak_usage_times(area):
    """Analyze peak usage times for an area."""
    conn = get_db()
    cur = conn.cursor()
    
    # Get check-ins for the area in the last 7 days
    cur.execute("""
        SELECT strftime('%H', checkin_time) as hour, COUNT(*) as count
        FROM checkins
        WHERE area = ? AND date(checkin_time) >= date('now', '-7 days')
        GROUP BY hour
        ORDER BY hour
    """, (area,))
    
    hourly_data = cur.fetchall()
    conn.close()
    
    if not hourly_data:
        return []
    
    peak_times = []
    for hour, count in hourly_data:
        level, indicator = get_crowd_level(count)
        peak_times.append({
            "hour": f"{hour}:00",
            "count": count,
            "level": level,
            "indicator": indicator
        })
    
    return peak_times

def get_area_usage_stats(area):
    """Get detailed usage statistics for an area."""
    conn = get_db()
    cur = conn.cursor()
    
    # Total check-ins
    cur.execute("SELECT COUNT(*) FROM checkins WHERE area = ?", (area,))
    total_checkins = cur.fetchone()[0]
    
    # Check-ins today
    cur.execute("""
        SELECT COUNT(*) FROM checkins 
        WHERE area = ? AND date(checkin_time) = date('now')
    """, (area,))
    today_checkins = cur.fetchone()[0]
    
    # Average daily usage
    cur.execute("""
        SELECT COUNT(*) FROM checkins 
        WHERE area = ? AND date(checkin_time) >= date('now', '-7 days')
    """, (area,))
    week_checkins = cur.fetchone()[0]
    avg_daily = week_checkins / 7 if week_checkins > 0 else 0
    
    # Peak hour
    cur.execute("""
        SELECT strftime('%H', checkin_time) as hour, COUNT(*) as count
        FROM checkins
        WHERE area = ? AND date(checkin_time) >= date('now', '-7 days')
        GROUP BY hour
        ORDER BY count DESC LIMIT 1
    """, (area,))
    
    peak_hour_data = cur.fetchone()
    peak_hour = f"{peak_hour_data[0]}:00" if peak_hour_data else "N/A"
    
    conn.close()
    
    return {
        "total_checkins": total_checkins,
        "today_checkins": today_checkins,
        "avg_daily": round(avg_daily, 2),
        "peak_hour": peak_hour
    }

def get_smart_suggestions():
    """Generate smart suggestions based on current crowd levels."""
    conn = get_db()
    cur = conn.cursor()
    
    # Get current crowd levels
    cur.execute("SELECT area, COUNT(*) FROM checkins GROUP BY area")
    current_data = cur.fetchall()
    conn.close()
    
    suggestions = []
    
    for area, count in current_data:
        level, indicator = get_crowd_level(count)
        
        if level == "High":
            # Suggest alternative time
            peak_times = get_peak_usage_times(area)
            if peak_times:
                # Find least crowded hour
                least_crowded = min(peak_times, key=lambda x: x["count"])
                suggestion = {
                    "area": area,
                    "indicator": indicator,
                    "level": level,
                    "message": f"{area} is highly crowded now ({count} students). Try visiting after 20 minutes.",
                    "best_time": least_crowded["hour"],
                    "expected_crowd": least_crowded["count"]
                }
                suggestions.append(suggestion)
        elif level == "Medium":
            suggestion = {
                "area": area,
                "indicator": indicator,
                "level": level,
                "message": f"{area} is moderately crowded ({count} students). Good time to visit.",
                "best_time": "Now",
                "expected_crowd": count
            }
            suggestions.append(suggestion)
    
    return suggestions

def get_crowd_trends(area, days=7):
    """Get crowd trends for an area over specified days."""
    conn = get_db()
    cur = conn.cursor()
    
    trends = []
    for i in range(days, 0, -1):
        date = (datetime.now() - timedelta(days=i)).strftime("%Y-%m-%d")
        cur.execute("""
            SELECT COUNT(*) FROM checkins 
            WHERE area = ? AND date(checkin_time) = ?
        """, (area, date))
        count = cur.fetchone()[0]
        level, indicator = get_crowd_level(count)
        trends.append({
            "date": date,
            "count": count,
            "level": level,
            "indicator": indicator
        })
    
    conn.close()
    return trends

def get_unusual_crowd_alert():
    """Detect unusual crowd movement."""
    conn = get_db()
    cur = conn.cursor()
    
    alerts = []
    
    # Get all areas
    cur.execute("SELECT DISTINCT area FROM checkins")
    areas = cur.fetchall()
    
    for (area,) in areas:
        # Get average crowd for this area
        cur.execute("""
            SELECT AVG(daily_count) FROM (
                SELECT COUNT(*) as daily_count
                FROM checkins
                WHERE area = ? AND date(checkin_time) >= date('now', '-7 days')
                GROUP BY date(checkin_time)
            )
        """, (area,))
        
        avg_result = cur.fetchone()
        avg_crowd = avg_result[0] if avg_result and avg_result[0] else 0
        
        # Get current crowd
        cur.execute("""
            SELECT COUNT(*) FROM checkins 
            WHERE area = ? AND date(checkin_time) = date('now')
        """, (area,))
        current_crowd = cur.fetchone()[0]
        
        # Check if unusual (more than 150% of average)
        if avg_crowd > 0 and current_crowd > (avg_crowd * 1.5):
            alerts.append({
                "area": area,
                "current": current_crowd,
                "average": round(avg_crowd, 2),
                "increase": round(((current_crowd - avg_crowd) / avg_crowd * 100), 1),
                "message": f"⚠️ Unusual crowd detected in {area}! Current: {current_crowd}, Average: {round(avg_crowd, 2)}"
            })
    
    conn.close()
    return alerts

@app.route("/dashboard")
@login_required
def dashboard():
    conn = get_db()
    cur = conn.cursor()
    
    # Get student's leave request counts
    student_id = session.get("student_id")
    cur.execute("SELECT COUNT(*) FROM leave_requests WHERE student_id = ?", (student_id,))
    leave_count = cur.fetchone()[0]
    
    cur.execute("SELECT COUNT(*) FROM leave_requests WHERE student_id = ? AND parent_approval = 'Approved' AND admin_approval = 'Approved'", (student_id,))
    approved_count = cur.fetchone()[0]
    
    cur.execute("SELECT COUNT(*) FROM leave_requests WHERE student_id = ? AND (parent_approval = 'Pending' OR admin_approval = 'Pending')", (student_id,))
    pending_count = cur.fetchone()[0]
    
    cur.execute("SELECT COUNT(*) FROM leave_requests WHERE student_id = ? AND parent_approval = 'Approved' AND admin_approval = 'Approved'", (student_id,))
    gate_pass_count = cur.fetchone()[0]
    
    conn.close()

    return render_template("dashboard.html", 
                         leave_count=leave_count,
                         approved_count=approved_count,
                         pending_count=pending_count,
                         gate_pass_count=gate_pass_count)

@app.route("/complaint", methods=["GET","POST"])
@login_required
def complaint():
    if request.method == "POST":
        facility = request.form["facility"]
        description = request.form["description"]
        date = datetime.now().strftime("%Y-%m-%d")

        conn = get_db()
        cur = conn.cursor()
        cur.execute("INSERT INTO complaints(student_id, facility, description, date) VALUES(?, ?, ?, ?)",
                   (session["student_id"], facility, description, date))
        conn.commit()
        conn.close()

        return redirect(url_for("maintenance"))

    return render_template("complaints.html")

@app.route("/maintenance")
@login_required
def maintenance():
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT facility, COUNT(*) FROM complaints GROUP BY facility")
    data = cur.fetchall()
    conn.close()

    alerts = []
    for f, c in data:
        if c >= 3:
            alerts.append(f"Frequent issues detected in {f}. Preventive maintenance recommended.")

    return render_template("maintenance.html", alerts=alerts, data=data)

@app.route("/api/crowd-data")
def api_crowd_data():
    """API endpoint for real-time crowd data (AJAX)."""
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT area, COUNT(*) FROM checkins GROUP BY area")
    data = cur.fetchall()
    conn.close()

    crowd_data = {}
    for area, count in data:
        level, indicator = get_crowd_level(count)
        crowd_data[area] = {
            "count": count,
            "level": level,
            "indicator": indicator
        }

    return jsonify(crowd_data)

@app.route("/admin")
def admin():
    """Admin dashboard showing all records: students, parents, wardens, maintenance."""
    conn = get_db()
    cur = conn.cursor()
    
    # Get all students
    cur.execute("""
        SELECT student_id, name, department, room_no, email, created_at
        FROM students
        ORDER BY student_id
    """)
    students = cur.fetchall()
    
    # Get all parents
    cur.execute("""
        SELECT parent_id, name, email, phone, student_id, created_at
        FROM parents
        ORDER BY parent_id
    """)
    parents = cur.fetchall()
    
    # Get all wardens
    cur.execute("""
        SELECT username, created_at
        FROM wardens
        ORDER BY username
    """)
    wardens = cur.fetchall()
    
    # Get all maintenance records
    cur.execute("""
        SELECT facility, COUNT(*) as complaints, 
               CASE 
                   WHEN COUNT(*) >= 3 THEN 'Needs Maintenance'
                   WHEN COUNT(*) >= 1 THEN 'Check Required'
                   ELSE 'Good'
               END as status
        FROM complaints
        GROUP BY facility
        ORDER BY complaints DESC
    """)
    maintenance = cur.fetchall()
    
    # Get summary stats
    cur.execute("SELECT COUNT(*) FROM students")
    total_students = cur.fetchone()[0]
    
    cur.execute("SELECT COUNT(*) FROM parents")
    total_parents = cur.fetchone()[0]
    
    cur.execute("SELECT COUNT(*) FROM wardens")
    total_wardens = cur.fetchone()[0]
    
    conn.close()

    return render_template("admin.html", 
                         students=students,
                         parents=parents,
                         wardens=wardens,
                         maintenance=maintenance,
                         total_students=total_students,
                         total_parents=total_parents,
                         total_wardens=total_wardens)

@app.route("/warden-dashboard")
@warden_required
def warden_dashboard():
    """Warden dashboard with crowd monitoring and management."""
    conn = get_db()
    cur = conn.cursor()
    
    # Total students
    cur.execute("SELECT COUNT(*) FROM students")
    total_students = cur.fetchone()[0]
    
    # Total check-ins today
    cur.execute("SELECT COUNT(*) FROM checkins WHERE date(checkin_time) = date('now')")
    total_checkins = cur.fetchone()[0]
    
    # Crowd levels
    cur.execute("SELECT area, COUNT(*) FROM checkins GROUP BY area")
    crowd_data = cur.fetchall()
    
    # Open complaints
    cur.execute("SELECT COUNT(*) FROM complaints WHERE status = 'Open'")
    open_complaints = cur.fetchone()[0]
    
    # Maintenance alerts
    cur.execute("SELECT facility, COUNT(*) as count FROM complaints GROUP BY facility HAVING count >= 3")
    alerts = cur.fetchall()
    
    # Pending leave requests (awaiting warden approval)
    cur.execute("SELECT COUNT(*) FROM leave_requests WHERE admin_approval = 'Pending'")
    pending_requests = cur.fetchone()[0]
    
    # Active gate passes
    cur.execute("""
        SELECT COUNT(*) FROM leave_requests 
        WHERE parent_approval = 'Approved' AND admin_approval = 'Approved' 
        AND qr_code IS NOT NULL AND gate_pass_used = 0
    """)
    active_passes = cur.fetchone()[0]
    
    # Maintenance issues (open complaints)
    cur.execute("SELECT COUNT(*) FROM complaints WHERE status IN ('Open', 'Pending')")
    maintenance_issues = cur.fetchone()[0]
    
    conn.close()

    crowd_levels = {}
    for area, count in crowd_data:
        level, indicator = get_crowd_level(count)
        crowd_levels[area] = {"count": count, "level": level, "indicator": indicator}

    return render_template("warden_dashboard.html",
                         total_students=total_students,
                         total_checkins=total_checkins,
                         crowd_levels=crowd_levels,
                         open_complaints=open_complaints,
                         alerts=alerts,
                         pending_requests=pending_requests,
                         active_passes=active_passes,
                         maintenance_issues=maintenance_issues)

@app.route("/warden/complaints")
@warden_required
def warden_complaints():
    """View and manage complaints."""
    conn = get_db()
    cur = conn.cursor()
    cur.execute("""
        SELECT c.id, s.name, c.facility, c.description, c.date, c.status
        FROM complaints c
        JOIN students s ON c.student_id = s.student_id
        ORDER BY c.date DESC
    """)
    complaints = cur.fetchall()
    conn.close()

    return render_template("warden_complaints.html", complaints=complaints)

@app.route("/warden/complaint/<int:complaint_id>/update", methods=["POST"])
@warden_required
def update_complaint_status(complaint_id):
    """Update complaint status."""
    status = request.form.get("status")
    
    conn = get_db()
    cur = conn.cursor()
    cur.execute("UPDATE complaints SET status = ? WHERE id = ?", (status, complaint_id))
    conn.commit()
    conn.close()

    return redirect(url_for("warden_complaints"))

@app.route("/warden/students")
@warden_required
def warden_students():
    """View and manage students."""
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT id, student_id, name, department, room_no, email FROM students ORDER BY name")
    students = cur.fetchall()
    conn.close()

    return render_template("warden_students.html", students=students)

@app.route("/warden/student/add", methods=["GET", "POST"])
@warden_required
def add_student():
    """Add new student."""
    if request.method == "POST":
        student_id = request.form["student_id"]
        name = request.form["name"]
        department = request.form["department"]
        room_no = request.form["room_no"]
        email = request.form["email"]
        password = request.form["password"]

        try:
            conn = get_db()
            cur = conn.cursor()
            hashed_password = generate_password_hash(password)
            cur.execute("""
                INSERT INTO students(student_id, name, department, room_no, email, password)
                VALUES(?, ?, ?, ?, ?, ?)
            """, (student_id, name, department, room_no, email, hashed_password))
            conn.commit()
            conn.close()
            return redirect(url_for("warden_students"))
        except sqlite3.IntegrityError:
            return render_template("add_student.html", error="Student ID or Email already exists")

    return render_template("add_student.html")

@app.route("/warden/student/<int:student_id>/delete", methods=["POST"])
@warden_required
def delete_student(student_id):
    """Delete student."""
    conn = get_db()
    cur = conn.cursor()
    cur.execute("DELETE FROM students WHERE id = ?", (student_id,))
    conn.commit()
    conn.close()

    return redirect(url_for("warden_students"))

@app.route("/warden/maintenance")
@warden_required
def warden_maintenance():
    """View maintenance alerts and facility health."""
    conn = get_db()
    cur = conn.cursor()
    
    # Get facility complaint counts
    cur.execute("SELECT facility, COUNT(*) as count FROM complaints GROUP BY facility ORDER BY count DESC")
    facilities = cur.fetchall()
    
    conn.close()

    facility_data = []
    for facility, count in facilities:
        if count >= 3:
            status = "Needs Maintenance"
        elif count >= 1:
            status = "Check Required"
        else:
            status = "Good"
        facility_data.append({"facility": facility, "complaints": count, "status": status})

    return render_template("warden_maintenance.html", facilities=facility_data)

@app.route("/parent-dashboard")
@parent_required
def parent_dashboard():
    """Parent dashboard showing student activity."""
    # Check if student_id is selected
    if "student_id" not in session:
        return redirect(url_for("parent_select_student"))
    
    student_id = session["student_id"]
    conn = get_db()
    cur = conn.cursor()
    
    # Get student info
    cur.execute("SELECT name, department, room_no FROM students WHERE student_id = ?", (student_id,))
    student_info = cur.fetchone()
    
    if not student_info:
        session.pop("student_id", None)
        return redirect(url_for("parent_select_student"))
    
    # Get recent check-ins (last 7 days)
    cur.execute("""
        SELECT area, checkin_time FROM checkins 
        WHERE student_id = ? AND date(checkin_time) >= date('now', '-7 days')
        ORDER BY checkin_time DESC LIMIT 20
    """, (student_id,))
    checkins = cur.fetchall()
    
    # Get student complaints
    cur.execute("""
        SELECT facility, description, date, status FROM complaints 
        WHERE student_id = ? ORDER BY date DESC LIMIT 10
    """, (student_id,))
    complaints = cur.fetchall()
    
    # Get maintenance alerts
    cur.execute("""
        SELECT facility, remarks, created_at FROM maintenance_logs 
        ORDER BY created_at DESC LIMIT 5
    """)
    maintenance_alerts = cur.fetchall()
    
    # Get stats for dashboard
    # Count children (linked students)
    cur.execute("SELECT COUNT(*) FROM parents WHERE parent_id = ?", (session.get("parent_id"),))
    children_count = cur.fetchone()[0]
    
    # Count leave requests
    cur.execute("SELECT COUNT(*) FROM leave_requests WHERE student_id = ?", (student_id,))
    leave_requests = cur.fetchone()[0]
    
    # Count pending approvals (leave requests waiting for parent approval)
    cur.execute("SELECT COUNT(*) FROM leave_requests WHERE student_id = ? AND parent_approval = 'Pending'", (student_id,))
    pending_approvals = cur.fetchone()[0]
    
    # Get fee status
    cur.execute("SELECT status FROM fee_tracking WHERE student_id = ? ORDER BY due_date DESC LIMIT 1", (student_id,))
    fee_result = cur.fetchone()
    fee_status = fee_result[0] if fee_result else "OK"
    
    conn.close()

    return render_template("parent_dashboard.html",
                         student_id=student_id,
                         student_name=student_info[0] if student_info else "N/A",
                         student_department=student_info[1] if student_info else "N/A",
                         student_room=student_info[2] if student_info else "N/A",
                         checkins=checkins,
                         complaints=complaints,
                         maintenance_alerts=maintenance_alerts,
                         children_count=children_count,
                         leave_requests=leave_requests,
                         pending_approvals=pending_approvals,
                         fee_status=fee_status)

@app.route("/parent/leave-requests")
@parent_required
def parent_leave_requests():
    """Show pending leave requests for parent to approve."""
    if "student_id" not in session:
        return redirect(url_for("parent_select_student"))
    
    student_id = session["student_id"]
    conn = get_db()
    cur = conn.cursor()
    
    # Get all leave requests for this student
    cur.execute("""
        SELECT id, reason, start_date, end_date, parent_approval, admin_approval, created_at
        FROM leave_requests
        WHERE student_id = ?
        ORDER BY created_at DESC
    """, (student_id,))
    
    leaves = []
    for row in cur.fetchall():
        leaves.append({
            "id": row[0],
            "reason": row[1],
            "start_date": row[2],
            "end_date": row[3],
            "parent_approval": row[4],
            "admin_approval": row[5],
            "created_at": row[6]
        })
    
    conn.close()
    
    return render_template("parent_leave_requests.html", leaves=leaves)

@app.route("/parent/activity")
@parent_required
def parent_activity():
    """View detailed student activity history."""
    student_id = session["student_id"]
    conn = get_db()
    cur = conn.cursor()
    
    # Get all check-ins
    cur.execute("""
        SELECT area, checkin_time FROM checkins 
        WHERE student_id = ? ORDER BY checkin_time DESC
    """, (student_id,))
    checkins = cur.fetchall()
    
    conn.close()

    return render_template("parent_activity.html", checkins=checkins)

@app.route("/parent/complaints")
@parent_required
def parent_complaints():
    """View student complaints."""
    student_id = session["student_id"]
    conn = get_db()
    cur = conn.cursor()
    
    cur.execute("""
        SELECT facility, description, date, status FROM complaints 
        WHERE student_id = ? ORDER BY date DESC
    """, (student_id,))
    complaints = cur.fetchall()
    
    conn.close()

    return render_template("parent_complaints.html", complaints=complaints)

@app.route("/parent/maintenance-updates")
@parent_required
def parent_maintenance_updates():
    """View hostel maintenance updates."""
    conn = get_db()
    cur = conn.cursor()
    
    cur.execute("""
        SELECT facility, remarks, created_at FROM maintenance_logs 
        ORDER BY created_at DESC
    """)
    updates = cur.fetchall()
    
    conn.close()

    return render_template("parent_maintenance_updates.html", updates=updates)

@app.route("/parent/register", methods=["GET", "POST"])
def parent_register():
    """Parent registration."""
    if request.method == "POST":
        parent_id = request.form["parent_id"]
        name = request.form["name"]
        email = request.form["email"]
        phone = request.form["phone"]
        student_id = request.form["student_id"]
        password = request.form["password"]
        confirm_password = request.form["confirm_password"]

        if password != confirm_password:
            return render_template("parent_register.html", error="Passwords do not match")

        # Verify student exists
        conn = get_db()
        cur = conn.cursor()
        cur.execute("SELECT student_id FROM students WHERE student_id = ?", (student_id,))
        if not cur.fetchone():
            conn.close()
            return render_template("parent_register.html", error="Student ID not found")

        try:
            hashed_password = generate_password_hash(password)
            cur.execute("""
                INSERT INTO parents(parent_id, name, email, phone, student_id, password)
                VALUES(?, ?, ?, ?, ?, ?)
            """, (parent_id, name, email, phone, student_id, hashed_password))
            conn.commit()
            conn.close()
            return redirect(url_for("parent_login"))
        except sqlite3.IntegrityError:
            conn.close()
            return render_template("parent_register.html", error="Parent ID or Email already exists")

    return render_template("parent_register.html")

# ============ LEAVE MANAGEMENT ROUTES ============

def generate_qr_code(leave_id, student_id):
    """Generate QR code for gate pass."""
    qr_data = f"LEAVE_{leave_id}_{student_id}_{datetime.now().strftime('%Y%m%d')}"
    qr = qrcode.QRCode(version=1, box_size=10, border=5)
    qr.add_data(qr_data)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    
    # Convert to base64
    buffer = BytesIO()
    img.save(buffer, format='PNG')
    buffer.seek(0)
    img_base64 = base64.b64encode(buffer.getvalue()).decode()
    return img_base64

def validate_gate_pass(qr_code):
    """Validate gate pass QR code with comprehensive checks."""
    conn = get_db()
    cur = conn.cursor()
    
    # Parse QR code data - format: LEAVE_ID_<leave_id>_<timestamp>
    try:
        if qr_code.startswith("LEAVE_ID_"):
            parts = qr_code.split("_")
            if len(parts) >= 3:
                leave_id = int(parts[2])
            else:
                conn.close()
                return {
                    "valid": False,
                    "message": "❌ Invalid QR code format.",
                    "code": "NOT_FOUND"
                }
        else:
            # Fallback: try to find by stored QR code (for backward compatibility)
            cur.execute("""
                SELECT id FROM leave_requests WHERE qr_code = ?
            """, (qr_code,))
            result = cur.fetchone()
            if not result:
                conn.close()
                return {
                    "valid": False,
                    "message": "❌ Invalid QR code. Leave request not found.",
                    "code": "NOT_FOUND"
                }
            leave_id = result[0]
    except (ValueError, IndexError):
        conn.close()
        return {
            "valid": False,
            "message": "❌ Invalid QR code format.",
            "code": "NOT_FOUND"
        }
    
    # Find leave request by ID
    cur.execute("""
        SELECT id, student_id, start_date, end_date, gate_pass_used, exit_confirmed
        FROM leave_requests WHERE id = ?
    """, (leave_id,))
    
    leave = cur.fetchone()
    
    if not leave:
        conn.close()
        return {
            "valid": False,
            "message": "❌ Invalid QR code. Leave request not found.",
            "code": "NOT_FOUND"
        }
    
    leave_id, student_id, start_date, end_date, gate_pass_used, exit_confirmed = leave
    
    # Check if already used
    if gate_pass_used:
        conn.close()
        return {
            "valid": False,
            "message": "❌ Gate pass already used. One-time use only.",
            "code": "ALREADY_USED",
            "leave_id": leave_id
        }
    
    # Check if exit already confirmed
    if exit_confirmed:
        conn.close()
        return {
            "valid": False,
            "message": "❌ Exit already confirmed for this leave.",
            "code": "EXIT_CONFIRMED",
            "leave_id": leave_id
        }
    
    # Check date validity
    today = datetime.now().strftime("%Y-%m-%d")
    if today < start_date:
        conn.close()
        return {
            "valid": False,
            "message": f"❌ Leave not yet valid. Valid from {start_date}.",
            "code": "NOT_YET_VALID",
            "leave_id": leave_id
        }
    
    if today > end_date:
        conn.close()
        return {
            "valid": False,
            "message": f"❌ Leave expired. Valid until {end_date}.",
            "code": "EXPIRED",
            "leave_id": leave_id
        }
    
    # Get student info
    cur.execute("SELECT name, email FROM students WHERE student_id = ?", (student_id,))
    student = cur.fetchone()
    
    # Get parent info for notification
    cur.execute("SELECT email FROM parents WHERE student_id = ?", (student_id,))
    parent = cur.fetchone()
    
    conn.close()
    
    return {
        "valid": True,
        "message": "✓ Gate pass verified successfully!",
        "code": "VALID",
        "leave_id": leave_id,
        "student_id": student_id,
        "student_name": student[0] if student else "Unknown",
        "student_email": student[1] if student else None,
        "parent_email": parent[0] if parent else None,
        "start_date": start_date,
        "end_date": end_date,
        "exit_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    }

def record_gate_pass_exit(leave_id):
    """Record gate pass exit and mark as used."""
    conn = get_db()
    cur = conn.cursor()
    
    # Update leave request
    cur.execute("""
        UPDATE leave_requests 
        SET gate_pass_used = 1, exit_confirmed = 1 
        WHERE id = ?
    """, (leave_id,))
    
    conn.commit()
    conn.close()
    
    return True

def get_gate_pass_status(leave_id):
    """Get detailed gate pass status."""
    conn = get_db()
    cur = conn.cursor()
    
    cur.execute("""
        SELECT id, student_id, start_date, end_date, gate_pass_used, 
               exit_confirmed, qr_code, created_at
        FROM leave_requests WHERE id = ?
    """, (leave_id,))
    
    leave = cur.fetchone()
    conn.close()
    
    if not leave:
        return None
    
    leave_id, student_id, start_date, end_date, gate_pass_used, exit_confirmed, qr_code, created_at = leave
    
    today = datetime.now().strftime("%Y-%m-%d")
    
    # Determine status
    if exit_confirmed:
        status = "Exited"
        status_color = "success"
    elif gate_pass_used:
        status = "Used"
        status_color = "warning"
    elif today > end_date:
        status = "Expired"
        status_color = "danger"
    elif today < start_date:
        status = "Not Yet Valid"
        status_color = "info"
    else:
        status = "Active"
        status_color = "primary"
    
    return {
        "leave_id": leave_id,
        "student_id": student_id,
        "start_date": start_date,
        "end_date": end_date,
        "status": status,
        "status_color": status_color,
        "gate_pass_used": gate_pass_used,
        "exit_confirmed": exit_confirmed,
        "has_qr": bool(qr_code),
        "created_at": created_at
    }

def get_all_gate_passes():
    """Get all gate passes with their status."""
    conn = get_db()
    cur = conn.cursor()
    
    cur.execute("""
        SELECT lr.id, s.name, lr.start_date, lr.end_date, 
               lr.gate_pass_used, lr.exit_confirmed
        FROM leave_requests lr
        JOIN students s ON lr.student_id = s.student_id
        ORDER BY lr.created_at DESC
    """)
    
    leaves = cur.fetchall()
    conn.close()
    
    gate_passes = []
    for leave in leaves:
        leave_id, student_name, start_date, end_date, gate_pass_used, exit_confirmed = leave
        status = get_gate_pass_status(leave_id)
        gate_passes.append({
            "leave_id": leave_id,
            "student_name": student_name,
            "start_date": start_date,
            "end_date": end_date,
            **status
        })
    
    return gate_passes

@app.route("/student/leave-request", methods=["GET", "POST"])
@login_required
def student_leave_request():
    """Student submit leave request and generate approval QR."""
    if request.method == "POST":
        reason = request.form["reason"]
        start_date = request.form["start_date"]
        end_date = request.form["end_date"]
        
        conn = get_db()
        cur = conn.cursor()
        cur.execute("""
            INSERT INTO leave_requests(student_id, reason, start_date, end_date)
            VALUES(?, ?, ?, ?)
        """, (session["student_id"], reason, start_date, end_date))
        conn.commit()
        
        # Get the leave_id of the newly created request
        leave_id = cur.lastrowid
        
        # Generate approval QR code
        approval_qr_data = f"LEAVE_REQUEST_{leave_id}_{session['student_id']}_{datetime.now().strftime('%Y%m%d%H%M%S')}"
        qr = qrcode.QRCode(version=1, box_size=10, border=5)
        qr.add_data(approval_qr_data)
        qr.make(fit=True)
        img = qr.make_image(fill_color="black", back_color="white")
        
        # Convert to base64
        buffer = BytesIO()
        img.save(buffer, format='PNG')
        buffer.seek(0)
        approval_qr_base64 = base64.b64encode(buffer.getvalue()).decode()
        
        # Store approval QR in database
        cur.execute("""
            UPDATE leave_requests SET approval_qr_code = ? WHERE id = ?
        """, (approval_qr_base64, leave_id))
        conn.commit()
        conn.close()
        
        return redirect(url_for("student_leave_status"))
    
    return render_template("student_leave_request.html")

@app.route("/student/leave-status")
@login_required
def student_leave_status():
    """View leave request status."""
    conn = get_db()
    cur = conn.cursor()
    cur.execute("""
        SELECT id, reason, start_date, end_date, parent_approval, admin_approval, approval_qr_code, qr_code
        FROM leave_requests WHERE student_id = ? ORDER BY created_at DESC
    """, (session["student_id"],))
    leave_tuples = cur.fetchall()
    conn.close()
    
    # Convert tuples to dictionaries
    leaves = []
    for leave in leave_tuples:
        # Determine status
        parent_approval = leave[4]
        admin_approval = leave[5]
        
        if parent_approval == "Approved" and admin_approval == "Approved":
            status = "Approved"
        elif parent_approval == "Rejected" or admin_approval == "Rejected":
            status = "Rejected"
        else:
            status = "Pending"
        
        leaves.append({
            'id': leave[0],
            'reason': leave[1],
            'start_date': leave[2],
            'end_date': leave[3],
            'parent_approval': leave[4],
            'admin_approval': leave[5],
            'approval_qr_code': leave[6],
            'qr_code': leave[7],
            'status': status
        })
    
    return render_template("student_leave_status.html", leaves=leaves)

@app.route("/parent/leave-approval/<int:leave_id>", methods=["POST"])
@parent_required
def parent_leave_approval(leave_id):
    """Parent approve/reject leave. QR generated only when both parent and warden approve."""
    approval = request.form.get("approval")
    
    conn = get_db()
    cur = conn.cursor()
    
    if approval == "Approved":
        # Check if warden already approved
        cur.execute("SELECT student_id, admin_approval FROM leave_requests WHERE id = ?", (leave_id,))
        result = cur.fetchone()
        if result:
            student_id, admin_approval = result
            # Generate QR only if warden already approved
            if admin_approval == "Approved":
                qr_code = generate_qr_code(leave_id, student_id)
                cur.execute("""
                    UPDATE leave_requests SET parent_approval = ?, qr_code = ? WHERE id = ?
                """, (approval, qr_code, leave_id))
            else:
                # Warden hasn't approved yet, just update parent approval
                cur.execute("""
                    UPDATE leave_requests SET parent_approval = ? WHERE id = ?
                """, (approval, leave_id))
        else:
            cur.execute("UPDATE leave_requests SET parent_approval = ? WHERE id = ?", (approval, leave_id))
    else:
        cur.execute("UPDATE leave_requests SET parent_approval = ? WHERE id = ?", (approval, leave_id))
    
    conn.commit()
    conn.close()
    
    return redirect(url_for("parent_dashboard"))

@app.route("/warden/leave-approval/<int:leave_id>", methods=["POST"])
@warden_required
def warden_leave_approval(leave_id):
    """Warden approve/reject leave. QR generated only when both parent and warden approve."""
    approval = request.form.get("approval")
    
    conn = get_db()
    cur = conn.cursor()
    
    if approval == "Approved":
        # Check if parent already approved
        cur.execute("SELECT student_id, parent_approval FROM leave_requests WHERE id = ?", (leave_id,))
        result = cur.fetchone()
        if result:
            student_id, parent_approval = result
            # Generate QR only if parent already approved
            if parent_approval == "Approved":
                qr_code = generate_qr_code(leave_id, student_id)
                cur.execute("""
                    UPDATE leave_requests SET admin_approval = ?, qr_code = ? WHERE id = ?
                """, (approval, qr_code, leave_id))
            else:
                # Parent hasn't approved yet, just update admin approval
                cur.execute("""
                    UPDATE leave_requests SET admin_approval = ? WHERE id = ?
                """, (approval, leave_id))
        else:
            cur.execute("UPDATE leave_requests SET admin_approval = ? WHERE id = ?", (approval, leave_id))
    else:
        cur.execute("UPDATE leave_requests SET admin_approval = ? WHERE id = ?", (approval, leave_id))
    
    conn.commit()
    conn.close()
    
    return redirect(url_for("warden_leave_requests"))
@app.route("/api/generate-qr/<int:leave_id>")
def api_generate_qr(leave_id):
    """Generate QR code in real-time for a leave request."""
    conn = get_db()
    cur = conn.cursor()
    cur.execute("""
        SELECT lr.id, lr.student_id, s.name, lr.start_date, lr.end_date, lr.reason
        FROM leave_requests lr
        JOIN students s ON lr.student_id = s.student_id
        WHERE lr.id = ?
    """, (leave_id,))
    result = cur.fetchone()
    conn.close()

    if not result:
        return "QR Code not found", 404

    leave_id, student_id, student_name, start_date, end_date, reason = result

    # Generate QR code with just the leave_id for easy scanning and validation
    # Format: LEAVE_ID_<leave_id>_<timestamp>
    qr_data = f"LEAVE_ID_{leave_id}_{datetime.now().strftime('%Y%m%d%H%M%S')}"
    qr = qrcode.QRCode(version=1, box_size=10, border=5)
    qr.add_data(qr_data)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")

    # Return as PNG image
    buffer = BytesIO()
    img.save(buffer, format='PNG')
    buffer.seek(0)

    return send_file(buffer, mimetype='image/png', as_attachment=False)


@app.route("/warden/leave-requests")
@warden_required
def warden_leave_requests():
    """View all leave requests for approval."""
    conn = get_db()
    cur = conn.cursor()
    cur.execute("""
        SELECT lr.id, s.name, lr.reason, lr.start_date, lr.end_date, 
               lr.parent_approval, lr.admin_approval, lr.qr_code
        FROM leave_requests lr
        JOIN students s ON lr.student_id = s.student_id
        ORDER BY lr.created_at DESC
    """)
    leave_tuples = cur.fetchall()
    conn.close()
    
    # Convert tuples to dictionaries
    leaves = []
    for leave in leave_tuples:
        leaves.append({
            'id': leave[0],
            'student_name': leave[1],
            'reason': leave[2],
            'start_date': leave[3],
            'end_date': leave[4],
            'parent_approval': leave[5],
            'admin_approval': leave[6],
            'qr_code': leave[7]
        })
    
    return render_template("warden_leave_requests.html", leaves=leaves)

@app.route("/watchman/scan-qr", methods=["GET", "POST"])
def watchman_scan_qr():
    """Watchman scan QR code at gate with comprehensive validation."""
    if request.method == "POST":
        qr_code = request.form.get("qr_code", "").strip()
        
        if not qr_code:
            return render_template("watchman_scan_result.html", 
                                 success=False, 
                                 message="❌ Please scan a valid QR code.",
                                 code="EMPTY")
        
        # Validate gate pass
        validation = validate_gate_pass(qr_code)
        
        if not validation["valid"]:
            return render_template("watchman_scan_result.html", 
                                 success=False, 
                                 message=validation["message"],
                                 code=validation["code"],
                                 details=validation)
        
        # Get leave details to show approval status
        conn = get_db()
        cur = conn.cursor()
        cur.execute("""
            SELECT parent_approval, admin_approval FROM leave_requests WHERE id = ?
        """, (validation["leave_id"],))
        approval_result = cur.fetchone()
        conn.close()
        
        parent_approval = approval_result[0] if approval_result else "Pending"
        admin_approval = approval_result[1] if approval_result else "Pending"
        
        # Create approval message
        approval_message = "✓ "
        if parent_approval == "Approved" and admin_approval == "Approved":
            approval_message += "Parent and Warden Approved the Leave"
        elif parent_approval == "Approved":
            approval_message += "Parent Approved (Awaiting Warden)"
        elif admin_approval == "Approved":
            approval_message += "Warden Approved (Awaiting Parent)"
        else:
            approval_message += "Gate pass verified successfully!"
        
        # Record exit
        record_gate_pass_exit(validation["leave_id"])
        
        # Get detailed status
        status = get_gate_pass_status(validation["leave_id"])
        
        return render_template("watchman_scan_result.html", 
                             success=True, 
                             message=approval_message,
                             code="VALID",
                             student_name=validation["student_name"],
                             student_id=validation["student_id"],
                             exit_time=validation["exit_time"],
                             leave_dates=f"{validation['start_date']} to {validation['end_date']}",
                             details=status)
    
    return render_template("watchman_scan_qr.html")

@app.route("/scan-approval-qr", methods=["GET", "POST"])
def scan_approval_qr():
    """Scan QR code to approve leave requests (for parent and warden)."""
    if request.method == "POST":
        qr_code = request.form.get("qr_code", "").strip()
        action = request.form.get("action", "").strip()  # approve or reject

        if not qr_code:
            return render_template("scan_approval_qr.html",
                                 error="Please scan a valid QR code")

        # Parse QR code: LEAVE_REQUEST_{leave_id}_{student_id}_{timestamp}
        try:
            parts = qr_code.split("_")
            if len(parts) < 4 or parts[0] != "LEAVE" or parts[1] != "REQUEST":
                return render_template("scan_approval_qr.html",
                                     error="Invalid QR code format")

            leave_id = int(parts[2])
            student_id = parts[3]
        except (ValueError, IndexError):
            return render_template("scan_approval_qr.html",
                                 error="Invalid QR code data")

        # Get leave request details
        conn = get_db()
        cur = conn.cursor()
        cur.execute("""
            SELECT id, student_id, reason, start_date, end_date, parent_approval, admin_approval
            FROM leave_requests
            WHERE id = ? AND student_id = ?
        """, (leave_id, student_id))
        leave = cur.fetchone()
        conn.close()

        if not leave:
            return render_template("scan_approval_qr.html",
                                 error="Leave request not found")

        # Determine who is approving (parent or warden)
        if "parent_id" in session:
            # Parent is approving
            if action == "approve":
                conn = get_db()
                cur = conn.cursor()
                cur.execute("""
                    UPDATE leave_requests SET parent_approval = 'Approved' WHERE id = ?
                """, (leave_id,))
                conn.commit()
                conn.close()
                return render_template("scan_approval_qr.html",
                                     success=True,
                                     message="✓ Leave approved by parent!",
                                     leave_id=leave_id)
            else:
                conn = get_db()
                cur = conn.cursor()
                cur.execute("""
                    UPDATE leave_requests SET parent_approval = 'Rejected' WHERE id = ?
                """, (leave_id,))
                conn.commit()
                conn.close()
                return render_template("scan_approval_qr.html",
                                     success=False,
                                     message="✗ Leave rejected by parent",
                                     leave_id=leave_id)

        elif "username" in session:
            # Warden is approving
            if action == "approve":
                conn = get_db()
                cur = conn.cursor()
                # Check if parent already approved
                cur.execute("SELECT parent_approval FROM leave_requests WHERE id = ?", (leave_id,))
                result = cur.fetchone()
                if result and result[0] == "Approved":
                    # Generate QR code for gate pass
                    qr_code_gate = generate_qr_code(leave_id, student_id)
                    cur.execute("""
                        UPDATE leave_requests SET admin_approval = 'Approved', qr_code = ? WHERE id = ?
                    """, (qr_code_gate, leave_id))
                else:
                    cur.execute("""
                        UPDATE leave_requests SET admin_approval = 'Approved' WHERE id = ?
                    """, (leave_id,))
                conn.commit()
                conn.close()
                return render_template("scan_approval_qr.html",
                                     success=True,
                                     message="✓ Leave approved by admin!",
                                     leave_id=leave_id)
            else:
                conn = get_db()
                cur = conn.cursor()
                cur.execute("""
                    UPDATE leave_requests SET admin_approval = 'Rejected' WHERE id = ?
                """, (leave_id,))
                conn.commit()
                conn.close()
                return render_template("scan_approval_qr.html",
                                     success=False,
                                     message="✗ Leave rejected by admin",
                                     leave_id=leave_id)

        return render_template("scan_approval_qr.html",
                             error="You are not authorized to approve")

    return render_template("scan_approval_qr.html")

# ============ INTERNSHIP/PG ACCOMMODATION ROUTES ============

@app.route("/student/requirements", methods=["GET", "POST"])
@login_required
def student_requirements():
    """Student accommodation requirements form."""
    if request.method == "POST":
        student_id = session.get("student_id")
        student_name = request.form.get("student_name")
        office_location = request.form.get("office_location")
        min_budget = request.form.get("min_budget")
        max_budget = request.form.get("max_budget")
        preferred_area = request.form.get("preferred_area")
        sharing_type = request.form.get("sharing_type")
        distance_preference = request.form.get("distance_preference")
        safety_preference = request.form.get("safety_preference")
        gender = request.form.get("gender")
        
        # Get selected facilities
        facilities = []
        if request.form.get("wifi"):
            facilities.append("WiFi")
        if request.form.get("food"):
            facilities.append("Food")
        if request.form.get("ac"):
            facilities.append("AC")
        if request.form.get("laundry"):
            facilities.append("Laundry")
        if request.form.get("bathroom"):
            facilities.append("Attached Bathroom")
        if request.form.get("parking"):
            facilities.append("Parking")
        
        facilities_str = ", ".join(facilities) if facilities else ""
        
        conn = get_db()
        cur = conn.cursor()
        
        try:
            # Delete existing requirements if any
            cur.execute("DELETE FROM student_requirements WHERE student_id = ?", (student_id,))
            
            # Insert new requirements
            cur.execute("""
                INSERT INTO student_requirements(
                    student_id, student_name, office_location, min_budget, max_budget,
                    preferred_area, sharing_type, facilities, distance_preference,
                    safety_preference, gender
                ) VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (student_id, student_name, office_location, min_budget, max_budget,
                  preferred_area, sharing_type, facilities_str, distance_preference,
                  safety_preference, gender))
            conn.commit()
            
            return redirect(url_for("pg_finder"))
        except Exception as e:
            conn.rollback()
            return render_template("student_requirements.html", error=str(e))
        finally:
            conn.close()
    
    # GET request - show form
    conn = get_db()
    cur = conn.cursor()
    student_id = session.get("student_id")
    cur.execute("SELECT * FROM student_requirements WHERE student_id = ?", (student_id,))
    existing = cur.fetchone()
    conn.close()
    
    return render_template("student_requirements.html", existing=existing)

@app.route("/student/pg-request", methods=["GET", "POST"])
@login_required
def pg_request():
    """PG accommodation request form."""
    if request.method == "POST":
        student_id = session.get("student_id")
        full_name = request.form.get("full_name")
        email = request.form.get("email")
        phone = request.form.get("phone")
        gender = request.form.get("gender")
        min_budget = request.form.get("min_budget")
        max_budget = request.form.get("max_budget")
        preferred_area = request.form.get("preferred_area")
        office_location = request.form.get("office_location")
        sharing_type = request.form.get("sharing_type")
        distance_preference = request.form.get("distance_preference")
        safety_preference = request.form.get("safety_preference")
        special_requirements = request.form.get("special_requirements")
        
        # Get selected facilities
        facilities = []
        if request.form.get("wifi"):
            facilities.append("WiFi")
        if request.form.get("food"):
            facilities.append("Food")
        if request.form.get("ac"):
            facilities.append("AC")
        if request.form.get("laundry"):
            facilities.append("Laundry")
        if request.form.get("bathroom"):
            facilities.append("Attached Bathroom")
        if request.form.get("parking"):
            facilities.append("Parking")
        
        facilities_str = ", ".join(facilities) if facilities else ""
        
        conn = get_db()
        cur = conn.cursor()
        
        try:
            cur.execute("""
                INSERT INTO pg_requests(
                    student_id, full_name, email, phone, gender, min_budget, max_budget,
                    preferred_area, office_location, sharing_type, distance_preference,
                    safety_preference, facilities, special_requirements, status
                ) VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (student_id, full_name, email, phone, gender, min_budget, max_budget,
                  preferred_area, office_location, sharing_type, distance_preference,
                  safety_preference, facilities_str, special_requirements, "Pending"))
            conn.commit()
            
            return render_template("pg_request.html", success="✅ Your PG request has been submitted successfully!")
        except Exception as e:
            conn.rollback()
            return render_template("pg_request.html", error=str(e))
        finally:
            conn.close()
    
    # GET request - show form and existing requests
    conn = get_db()
    cur = conn.cursor()
    student_id = session.get("student_id")
    cur.execute("SELECT * FROM pg_requests WHERE student_id = ? ORDER BY created_at DESC", (student_id,))
    requests = cur.fetchall()
    conn.close()
    
    return render_template("pg_request.html", requests=requests)

@app.route("/student/pg-request-details/<int:request_id>")
@login_required
def pg_request_details(request_id):
    """View PG request details."""
    conn = get_db()
    cur = conn.cursor()
    student_id = session.get("student_id")
    cur.execute("SELECT * FROM pg_requests WHERE id = ? AND student_id = ?", (request_id, student_id))
    req = cur.fetchone()
    conn.close()
    
    if not req:
        return redirect(url_for("pg_request"))
    
    return render_template("pg_request_details.html", request=req)

@app.route("/student/pg-finder")
@login_required
def pg_finder():
    """Find PG accommodations based on preferences."""
    student_id = session.get("student_id")
    conn = get_db()
    cur = conn.cursor()
    
    # Get student requirements if available
    cur.execute("SELECT * FROM student_requirements WHERE student_id = ?", (student_id,))
    requirements = cur.fetchone()
    
    # Get all PGs ordered by rating
    cur.execute("SELECT id, name, location, price_range, room_type, facilities, rating, contact FROM pg_accommodations ORDER BY rating DESC")
    all_pgs = cur.fetchall()
    conn.close()
    
    # Smart filtering based on requirements
    filtered_pgs = []
    match_scores = []
    
    if requirements:
        min_budget = requirements[3] if requirements[3] else 0
        max_budget = requirements[4] if requirements[4] else 999999
        preferred_area = requirements[6] if requirements[6] else ""
        sharing_type = requirements[7] if requirements[7] else ""
        required_facilities = requirements[8].split(", ") if requirements[8] else []
        
        for pg in all_pgs:
            pg_id, pg_name, pg_location, pg_price, pg_room_type, pg_facilities, pg_rating, pg_contact = pg
            
            # Calculate match score
            score = 0
            max_score = 0
            
            # Budget match (40 points) - More flexible budget matching
            max_score += 40
            try:
                price_str = pg_price.replace("₹", "").replace(",", "").strip()
                if "-" in price_str:
                    price_min, price_max = map(int, price_str.split("-"))
                    price_avg = (price_min + price_max) / 2
                else:
                    price_avg = int(price_str)
                
                # More flexible budget matching - allow 50% variance
                budget_range = max_budget - min_budget if max_budget > min_budget else max_budget * 0.5
                flexible_min = min_budget - budget_range * 0.5
                flexible_max = max_budget + budget_range * 0.5
                
                if flexible_min <= price_avg <= flexible_max:
                    score += 40
                elif price_avg < flexible_min:
                    score += max(0, 40 - (flexible_min - price_avg) // 500)
                else:
                    score += max(0, 40 - (price_avg - flexible_max) // 500)
            except:
                score += 20  # Give some points if price parsing fails
            
            # Room type match (30 points) - More flexible
            max_score += 30
            if sharing_type and pg_room_type:
                if sharing_type.lower() in pg_room_type.lower() or pg_room_type.lower() in sharing_type.lower():
                    score += 30
                else:
                    score += 15  # Partial points for different room types
            else:
                score += 30  # Full points if no preference specified
            
            # Location match (20 points) - More flexible
            max_score += 20
            if preferred_area and pg_location:
                if preferred_area.lower() in pg_location.lower() or any(word in pg_location.lower() for word in preferred_area.lower().split()):
                    score += 20
                else:
                    score += 10  # Partial points for different locations
            else:
                score += 20  # Full points if no preference specified
            
            # Facilities match (10 points)
            max_score += 10
            if pg_facilities:
                pg_facilities_list = [f.strip() for f in pg_facilities.split(",")] if pg_facilities else []
                if required_facilities:
                    matching_facilities = sum(1 for f in required_facilities if any(f.lower() in pf.lower() for pf in pg_facilities_list))
                    score += (matching_facilities / len(required_facilities)) * 10
                else:
                    score += 10
            else:
                score += 5
            
            # Include PGs with at least 30% match (more lenient)
            if score >= (max_score * 0.3):
                filtered_pgs.append(pg)
                match_scores.append((score, max_score))
        
        # Sort by match score (highest first)
        sorted_data = sorted(zip(filtered_pgs, match_scores), key=lambda x: x[1][0], reverse=True)
        filtered_pgs = [pg for pg, _ in sorted_data]
        match_scores = [score for _, score in sorted_data]
        
        # If no matches found with requirements, show top 12 anyway
        if not filtered_pgs:
            pgs = all_pgs[:12]
            has_requirements = False
            match_scores = [(0, 0)] * len(pgs)
        else:
            pgs = filtered_pgs[:20]  # Show up to 20 matches
            has_requirements = True
    else:
        # Show top 12 PGs by rating when no requirements are set
        pgs = all_pgs[:12]
        has_requirements = False
        match_scores = [(0, 0)] * len(pgs)
    
    return render_template("pg_finder.html", pgs=pgs, match_scores=match_scores, has_requirements=has_requirements, requirements=requirements)

@app.route("/student/pg-finder-manual")
@login_required
def pg_finder_manual():
    """Manual PG search with filters."""
    budget = request.args.get("budget", "")
    room_type = request.args.get("room_type", "")
    location = request.args.get("location", "")
    
    conn = get_db()
    cur = conn.cursor()
    
    query = "SELECT id, name, location, price_range, room_type, facilities, rating, contact FROM pg_accommodations WHERE 1=1"
    params = []
    
    if budget:
        # Handle budget search more intelligently
        # Remove commas and currency symbols for comparison
        try:
            budget_int = int(budget.replace(",", "").replace("₹", ""))
            # Search for budget in various formats: 5000, 5,000, ₹5000, ₹5,000
            query += " AND (price_range LIKE ? OR price_range LIKE ? OR price_range LIKE ? OR price_range LIKE ?)"
            params.extend([
                f"%{budget}%",  # Original format
                f"%{budget_int:,}%",  # With comma
                f"%₹{budget}%",  # With rupee symbol
                f"%₹{budget_int:,}%"  # With rupee and comma
            ])
        except ValueError:
            # Fallback to original search if budget is not a number
            query += " AND price_range LIKE ?"
            params.append(f"%{budget}%")
    
    if room_type:
        query += " AND room_type = ?"
        params.append(room_type)
    
    if location:
        query += " AND LOWER(location) LIKE LOWER(?)"
        params.append(f"%{location}%")
    
    cur.execute(query, params)
    pgs = cur.fetchall()
    conn.close()
    
    return render_template("pg_finder.html", pgs=pgs, has_requirements=False, match_scores=[(0, 0)] * len(pgs))

@app.route("/pg-search")
def public_pg_search():
    """Public PG search without login requirement - Location-based search."""
    location = request.args.get("location", "")
    budget = request.args.get("budget", "")
    room_type = request.args.get("room_type", "")
    
    conn = get_db()
    cur = conn.cursor()
    
    # Base query to get all PGs
    query = "SELECT id, name, location, price_range, room_type, facilities, rating, contact FROM pg_accommodations WHERE 1=1"
    params = []
    
    # Location-based filtering (primary filter)
    if location:
        query += " AND LOWER(location) LIKE LOWER(?)"
        params.append(f"%{location}%")
    
    # Budget filtering with improved logic
    if budget:
        try:
            budget_int = int(budget.replace(",", "").replace("₹", ""))
            query += " AND (price_range LIKE ? OR price_range LIKE ? OR price_range LIKE ? OR price_range LIKE ?)"
            params.extend([
                f"%{budget}%",
                f"%{budget_int:,}%",
                f"%₹{budget}%",
                f"%₹{budget_int:,}%"
            ])
        except ValueError:
            query += " AND price_range LIKE ?"
            params.append(f"%{budget}%")
    
    # Room type filtering
    if room_type:
        query += " AND room_type = ?"
        params.append(room_type)
    
    # Order by rating for better results
    query += " ORDER BY rating DESC, name ASC"
    
    cur.execute(query, params)
    pgs = cur.fetchall()
    conn.close()
    
    # Get location suggestions for autocomplete
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT DISTINCT location FROM pg_accommodations ORDER BY location")
    all_locations = [row[0] for row in cur.fetchall()]
    conn.close()
    
    return render_template("public_pg_search.html", 
                         pgs=pgs, 
                         search_location=location,
                         search_budget=budget,
                         search_room_type=room_type,
                         all_locations=all_locations)

@app.route("/student/pg-details/<int:pg_id>")
@login_required
def pg_details(pg_id):
    """View PG accommodation details."""
    conn = get_db()
    cur = conn.cursor()
    cur.execute("""
        SELECT name, location, price_range, room_type, facilities, rating, contact
        FROM pg_accommodations WHERE id = ?
    """, (pg_id,))
    pg = cur.fetchone()
    conn.close()
    
    return render_template("pg_details.html", pg=pg)

# ============ ESSENTIAL SERVICES ROUTES ============

@app.route("/student/nearby-services")
@login_required
def nearby_services():
    """Find nearby essential services."""
    service_type = request.args.get("service_type", "")
    
    conn = get_db()
    cur = conn.cursor()
    
    if service_type:
        cur.execute("""
            SELECT service_type, name, location, rating, contact, distance_km
            FROM essential_services WHERE service_type = ?
            ORDER BY distance_km ASC
        """, (service_type,))
    else:
        cur.execute("""
            SELECT service_type, name, location, rating, contact, distance_km
            FROM essential_services ORDER BY service_type, distance_km ASC
        """)
    
    services = cur.fetchall()
    conn.close()
    
    service_types = ["Grocery Store", "Supermarket", "Restaurant", "Beauty Parlour", 
                     "Medical Shop", "Clinic", "Transport"]
    
    return render_template("nearby_services.html", services=services, service_types=service_types)

# ============ HOSTEL NOTICES ROUTES ============

@app.route("/notices")
def hostel_notices():
    """View hostel notices."""
    conn = get_db()
    cur = conn.cursor()
    cur.execute("""
        SELECT title, content, posted_date, expiry_date
        FROM hostel_notices WHERE expiry_date IS NULL OR expiry_date >= date('now')
        ORDER BY posted_date DESC
    """)
    notices = cur.fetchall()
    conn.close()
    
    return render_template("hostel_notices.html", notices=notices)

@app.route("/warden/post-notice", methods=["GET", "POST"])
@warden_required
def post_notice():
    """Post hostel notice."""
    if request.method == "POST":
        title = request.form["title"]
        content = request.form["content"]
        expiry_date = request.form.get("expiry_date", None)
        
        conn = get_db()
        cur = conn.cursor()
        cur.execute("""
            INSERT INTO hostel_notices(title, content, posted_by, expiry_date)
            VALUES(?, ?, ?, ?)
        """, (title, content, session["warden_username"], expiry_date))
        conn.commit()
        conn.close()
        
        return redirect(url_for("warden_dashboard"))
    
    return render_template("post_notice.html")

# ============ FEE TRACKING ROUTES ============

@app.route("/student/fee-status")
@login_required
def student_fee_status():
    """View fee status."""
    conn = get_db()
    cur = conn.cursor()
    cur.execute("""
        SELECT amount, due_date, paid_date, status
        FROM fee_tracking WHERE student_id = ?
        ORDER BY due_date DESC
    """, (session["student_id"],))
    fees = cur.fetchall()
    conn.close()
    
    return render_template("student_fee_status.html", fees=fees)

@app.route("/parent/child-fee-status")
@parent_required
def parent_fee_status():
    """Parent view child's fee status."""
    conn = get_db()
    cur = conn.cursor()
    cur.execute("""
        SELECT amount, due_date, paid_date, status
        FROM fee_tracking WHERE student_id = ?
        ORDER BY due_date DESC
    """, (session["student_id"],))
    fees = cur.fetchall()
    conn.close()
    
    return render_template("parent_fee_status.html", fees=fees)

@app.route("/warden/fee-management")
@warden_required
def warden_fee_management():
    """Warden manage fees."""
    conn = get_db()
    cur = conn.cursor()
    cur.execute("""
        SELECT s.name, f.amount, f.due_date, f.status
        FROM fee_tracking f
        JOIN students s ON f.student_id = s.student_id
        ORDER BY f.due_date
    """)
    fees = cur.fetchall()
    conn.close()
    
    return render_template("warden_fee_management.html", fees=fees)

# ============ CROWD ANALYTICS ROUTES ============

@app.route("/student/crowd-analytics")
@login_required
def crowd_analytics():
    """View detailed crowd analytics."""
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT DISTINCT area FROM checkins")
    areas = cur.fetchall()
    conn.close()
    
    analytics_data = {}
    for (area,) in areas:
        analytics_data[area] = {
            "stats": get_area_usage_stats(area),
            "peak_times": get_peak_usage_times(area),
            "trends": get_crowd_trends(area, 7)
        }
    
    return render_template("crowd_analytics.html", analytics_data=analytics_data)

@app.route("/student/area-details/<area>")
@login_required
def area_details(area):
    """View detailed analytics for specific area."""
    stats = get_area_usage_stats(area)
    peak_times = get_peak_usage_times(area)
    trends = get_crowd_trends(area, 14)
    
    return render_template("area_details.html", 
                         area=area,
                         stats=stats,
                         peak_times=peak_times,
                         trends=trends)

@app.route("/api/crowd-analytics")
@login_required
def api_crowd_analytics():
    """API endpoint for real-time crowd analytics."""
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT DISTINCT area FROM checkins")
    areas = cur.fetchall()
    conn.close()
    
    analytics = {}
    for (area,) in areas:
        current_count = 0
        cur = get_db().cursor()
        cur.execute("SELECT COUNT(*) FROM checkins WHERE area = ? AND date(checkin_time) = date('now')", (area,))
        current_count = cur.fetchone()[0]
        cur.close()
        
        level, indicator = get_crowd_level(current_count)
        analytics[area] = {
            "current": current_count,
            "level": level,
            "indicator": indicator,
            "stats": get_area_usage_stats(area)
        }
    
    return jsonify(analytics)

@app.route("/warden/crowd-analytics")
@warden_required
def warden_crowd_analytics():
    """Warden view comprehensive crowd analytics."""
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT DISTINCT area FROM checkins")
    areas = cur.fetchall()
    conn.close()
    
    analytics_data = {}
    for (area,) in areas:
        analytics_data[area] = {
            "stats": get_area_usage_stats(area),
            "peak_times": get_peak_usage_times(area),
            "trends": get_crowd_trends(area, 30)
        }
    
    unusual_alerts = get_unusual_crowd_alert()
    
    return render_template("warden_crowd_analytics.html", 
                         analytics_data=analytics_data,
                         unusual_alerts=unusual_alerts)

@app.route("/warden/crowd-report")
@warden_required
def crowd_report():
    """Generate crowd analysis report."""
    conn = get_db()
    cur = conn.cursor()
    
    # Total check-ins this month
    cur.execute("""
        SELECT COUNT(*) FROM checkins 
        WHERE date(checkin_time) >= date('now', 'start of month')
    """)
    monthly_checkins = cur.fetchone()[0]
    
    # Average daily check-ins
    cur.execute("""
        SELECT AVG(daily_count) FROM (
            SELECT COUNT(*) as daily_count
            FROM checkins
            WHERE date(checkin_time) >= date('now', '-30 days')
            GROUP BY date(checkin_time)
        )
    """)
    avg_daily = cur.fetchone()[0] or 0
    
    # Most used area
    cur.execute("""
        SELECT area, COUNT(*) as count FROM checkins
        WHERE date(checkin_time) >= date('now', '-30 days')
        GROUP BY area
        ORDER BY count DESC LIMIT 1
    """)
    most_used = cur.fetchone()
    
    # Least used area
    cur.execute("""
        SELECT area, COUNT(*) as count FROM checkins
        WHERE date(checkin_time) >= date('now', '-30 days')
        GROUP BY area
        ORDER BY count ASC LIMIT 1
    """)
    least_used = cur.fetchone()
    
    conn.close()
    
    report = {
        "monthly_checkins": monthly_checkins,
        "avg_daily": round(avg_daily, 2),
        "most_used": most_used[0] if most_used else "N/A",
        "most_used_count": most_used[1] if most_used else 0,
        "least_used": least_used[0] if least_used else "N/A",
        "least_used_count": least_used[1] if least_used else 0
    }
    
    return render_template("crowd_report.html", report=report)

# ============ GATE PASS MANAGEMENT ROUTES ============

@app.route("/student/gate-pass-status")
@login_required
def student_gate_pass_status():
    """View student's gate pass status."""
    conn = get_db()
    cur = conn.cursor()
    
    cur.execute("""
        SELECT id, reason, start_date, end_date, parent_approval, admin_approval, 
               qr_code, gate_pass_used, exit_confirmed
        FROM leave_requests WHERE student_id = ?
        ORDER BY created_at DESC
    """, (session["student_id"],))
    
    leaves = cur.fetchall()
    conn.close()
    
    gate_passes = []
    for leave in leaves:
        leave_id = leave[0]
        status = get_gate_pass_status(leave_id)
        gate_passes.append({
            "leave_id": leave_id,
            "reason": leave[1],
            "start_date": leave[2],
            "end_date": leave[3],
            "parent_approval": leave[4],
            "admin_approval": leave[5],
            "has_qr": bool(leave[6]),
            "qr_code": leave[6],
            **status
        })
    
    return render_template("student_gate_pass_status.html", gate_passes=gate_passes)

@app.route("/warden/gate-pass-management")
@warden_required
def warden_gate_pass_management():
    """Warden view all gate passes."""
    gate_passes = get_all_gate_passes()
    
    # Statistics
    total_passes = len(gate_passes)
    active_passes = sum(1 for gp in gate_passes if gp["status"] == "Active")
    used_passes = sum(1 for gp in gate_passes if gp["status"] == "Exited")
    expired_passes = sum(1 for gp in gate_passes if gp["status"] == "Expired")
    
    stats = {
        "total": total_passes,
        "active": active_passes,
        "used": used_passes,
        "expired": expired_passes
    }
    
    return render_template("warden_gate_pass_management.html", 
                         gate_passes=gate_passes,
                         stats=stats)

@app.route("/warden/gate-pass-details/<int:leave_id>")
@warden_required
def warden_gate_pass_details(leave_id):
    """View detailed gate pass information."""
    conn = get_db()
    cur = conn.cursor()
    
    cur.execute("""
        SELECT lr.id, s.student_id, s.name, s.email, s.room_no, 
               lr.reason, lr.start_date, lr.end_date, lr.parent_approval, 
               lr.admin_approval, lr.qr_code, lr.gate_pass_used, lr.exit_confirmed, 
               lr.created_at
        FROM leave_requests lr
        JOIN students s ON lr.student_id = s.student_id
        WHERE lr.id = ?
    """, (leave_id,))
    
    leave = cur.fetchone()
    conn.close()
    
    if not leave:
        return redirect(url_for("warden_gate_pass_management"))
    
    status = get_gate_pass_status(leave_id)
    
    details = {
        "leave_id": leave[0],
        "student_id": leave[1],
        "student_name": leave[2],
        "student_email": leave[3],
        "room_no": leave[4],
        "reason": leave[5],
        "start_date": leave[6],
        "end_date": leave[7],
        "parent_approval": leave[8],
        "admin_approval": leave[9],
        "qr_code": leave[10],
        "gate_pass_used": leave[11],
        "exit_confirmed": leave[12],
        "created_at": leave[13],
        **status
    }
    
    return render_template("warden_gate_pass_details.html", details=details)

@app.route("/api/gate-pass-validation", methods=["POST"])
def api_gate_pass_validation():
    """API endpoint for gate pass validation."""
    qr_code = request.json.get("qr_code", "").strip()
    
    if not qr_code:
        return jsonify({
            "valid": False,
            "message": "QR code is required",
            "code": "EMPTY"
        }), 400
    
    validation = validate_gate_pass(qr_code)
    
    if validation["valid"]:
        return jsonify(validation), 200
    else:
        return jsonify(validation), 400

@app.route("/api/gate-pass-exit", methods=["POST"])
def api_gate_pass_exit():
    """API endpoint to record gate pass exit."""
    leave_id = request.json.get("leave_id")
    
    if not leave_id:
        return jsonify({
            "success": False,
            "message": "Leave ID is required"
        }), 400
    
    try:
        record_gate_pass_exit(leave_id)
        status = get_gate_pass_status(leave_id)
        return jsonify({
            "success": True,
            "message": "Exit recorded successfully",
            "status": status
        }), 200
    except Exception as e:
        return jsonify({
            "success": False,
            "message": str(e)
        }), 500

# ============ BEHAVIOR REPORTS ROUTES ============

@app.route("/warden/behavior-reports")
@warden_required
def warden_behavior_reports():
    """Warden view all behavior reports."""
    conn = get_db()
    cur = conn.cursor()
    
    cur.execute("""
        SELECT br.id, s.name, br.title, br.behavior_category, br.rating, 
               br.created_at, br.status
        FROM behavior_reports br
        JOIN students s ON br.student_id = s.student_id
        ORDER BY br.created_at DESC
    """)
    
    report_tuples = cur.fetchall()
    conn.close()
    
    # Convert tuples to dictionaries
    reports = []
    for report in report_tuples:
        reports.append({
            'id': report[0],
            'student_name': report[1],
            'title': report[2],
            'category': report[3],
            'rating': report[4],
            'created_at': report[5],
            'status': report[6]
        })
    
    return render_template("warden_behavior_reports.html", reports=reports)

@app.route("/warden/behavior-reports/create/<student_id>", methods=["GET", "POST"])
@warden_required
def create_behavior_report(student_id):
    """Warden create behavior report for a student."""
    conn = get_db()
    cur = conn.cursor()
    
    # Verify student exists
    cur.execute("SELECT name FROM students WHERE student_id = ?", (student_id,))
    student = cur.fetchone()
    
    if not student:
        conn.close()
        return redirect(url_for("warden_students"))
    
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        description = request.form.get("description", "").strip()
        behavior_category = request.form.get("behavior_category", "").strip()
        rating = request.form.get("rating", 5)
        
        if not title or not description or not behavior_category:
            conn.close()
            return render_template("create_behavior_report.html", 
                                 student_id=student_id,
                                 student_name=student[0],
                                 error="All fields are required")
        
        try:
            rating = int(rating)
            if rating < 1 or rating > 5:
                rating = 5
        except:
            rating = 5
        
        try:
            cur.execute("""
                INSERT INTO behavior_reports(student_id, warden_id, title, description, 
                                            behavior_category, rating, status)
                VALUES(?, ?, ?, ?, ?, ?, ?)
            """, (student_id, session["warden_username"], title, description, 
                  behavior_category, rating, "Submitted"))
            conn.commit()
            conn.close()
            
            return redirect(url_for("warden_behavior_reports"))
        except Exception as e:
            conn.close()
            return render_template("create_behavior_report.html",
                                 student_id=student_id,
                                 student_name=student[0],
                                 error=f"Error creating report: {str(e)}")
    
    conn.close()
    return render_template("create_behavior_report.html",
                         student_id=student_id,
                         student_name=student[0])

@app.route("/warden/behavior-reports/<int:report_id>/edit", methods=["GET", "POST"])
@warden_required
def edit_behavior_report(report_id):
    """Warden edit behavior report."""
    conn = get_db()
    cur = conn.cursor()
    
    cur.execute("""
        SELECT br.id, br.student_id, s.name, br.title, br.description, 
               br.behavior_category, br.rating, br.status
        FROM behavior_reports br
        JOIN students s ON br.student_id = s.student_id
        WHERE br.id = ? AND br.warden_id = ?
    """, (report_id, session["warden_username"]))
    
    report = cur.fetchone()
    
    if not report:
        conn.close()
        return redirect(url_for("warden_behavior_reports"))
    
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        description = request.form.get("description", "").strip()
        behavior_category = request.form.get("behavior_category", "").strip()
        rating = request.form.get("rating", report[6])
        
        if not title or not description or not behavior_category:
            conn.close()
            return render_template("edit_behavior_report.html",
                                 report=report,
                                 error="All fields are required")
        
        try:
            rating = int(rating)
            if rating < 1 or rating > 5:
                rating = 5
        except:
            rating = 5
        
        try:
            cur.execute("""
                UPDATE behavior_reports 
                SET title = ?, description = ?, behavior_category = ?, rating = ?
                WHERE id = ?
            """, (title, description, behavior_category, rating, report_id))
            conn.commit()
            conn.close()
            
            return redirect(url_for("warden_behavior_reports"))
        except Exception as e:
            conn.close()
            return render_template("edit_behavior_report.html",
                                 report=report,
                                 error=f"Error updating report: {str(e)}")
    
    conn.close()
    return render_template("edit_behavior_report.html", report=report)

@app.route("/warden/behavior-reports/<int:report_id>/delete", methods=["POST"])
@warden_required
def delete_behavior_report(report_id):
    """Warden delete behavior report."""
    conn = get_db()
    cur = conn.cursor()
    
    cur.execute("""
        DELETE FROM behavior_reports 
        WHERE id = ? AND warden_id = ?
    """, (report_id, session["warden_username"]))
    
    conn.commit()
    conn.close()
    
    return redirect(url_for("warden_behavior_reports"))

@app.route("/parent/behavior-reports")
@parent_required
def parent_behavior_reports():
    """Parent view student's behavior reports."""
    if "student_id" not in session:
        return redirect(url_for("parent_select_student"))
    
    student_id = session["student_id"]
    conn = get_db()
    cur = conn.cursor()
    
    cur.execute("""
        SELECT br.id, br.title, br.description, br.behavior_category, br.rating, 
               br.created_at, br.status
        FROM behavior_reports br
        WHERE br.student_id = ?
        ORDER BY br.created_at DESC
    """, (student_id,))
    
    report_tuples = cur.fetchall()
    conn.close()
    
    # Convert tuples to dictionaries
    reports = []
    for report in report_tuples:
        reports.append({
            'id': report[0],
            'title': report[1],
            'description': report[2],
            'category': report[3],
            'rating': report[4],
            'created_at': report[5],
            'status': report[6]
        })
    
    return render_template("parent_behavior_reports.html", reports=reports)

@app.route("/parent/behavior-reports/<int:report_id>")
@parent_required
def parent_view_behavior_report(report_id):
    """Parent view detailed behavior report."""
    if "student_id" not in session:
        return redirect(url_for("parent_select_student"))
    
    student_id = session["student_id"]
    conn = get_db()
    cur = conn.cursor()
    
    cur.execute("""
        SELECT br.id, br.title, br.description, br.behavior_category, br.rating, 
               br.created_at, br.status, s.name
        FROM behavior_reports br
        JOIN students s ON br.student_id = s.student_id
        WHERE br.id = ? AND br.student_id = ?
    """, (report_id, student_id))
    
    report_tuple = cur.fetchone()
    conn.close()
    
    if not report_tuple:
        return redirect(url_for("parent_behavior_reports"))
    
    # Convert tuple to dictionary
    report = {
        'id': report_tuple[0],
        'title': report_tuple[1],
        'description': report_tuple[2],
        'category': report_tuple[3],
        'rating': report_tuple[4],
        'created_at': report_tuple[5],
        'status': report_tuple[6],
        'student_name': report_tuple[7]
    }
    
    return render_template("parent_view_behavior_report.html", report=report)

if __name__ == "__main__":
    app.run(debug=True)
