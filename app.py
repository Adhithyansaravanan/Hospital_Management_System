from flask import Flask, render_template, request, jsonify, session, redirect
import sqlite3
from datetime import datetime, date
from functools import wraps

app = Flask(__name__)

app.secret_key = "smart_hospital_secret_2026"

DB_NAME = "database.db"


# =========================================================
# DATABASE
# =========================================================

def get_db():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():

    conn = get_db()
    cursor = conn.cursor()

    # -----------------------------------------------------
    # PATIENTS
    # -----------------------------------------------------

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS patients (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            patient_id TEXT UNIQUE NOT NULL,
            name TEXT NOT NULL,
            age INTEGER,
            gender TEXT,
            phone TEXT,
            created_at TEXT
        )
    """)

    # -----------------------------------------------------
    # QUEUE
    # -----------------------------------------------------

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS queue (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            token INTEGER,
            name TEXT NOT NULL,
            service_time REAL DEFAULT 5,
            status TEXT DEFAULT 'waiting',
            created_at TEXT,
            completed_at TEXT,
            patient_id TEXT
        )
    """)

    # -----------------------------------------------------
    # USERS
    # -----------------------------------------------------

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            role TEXT NOT NULL,
            full_name TEXT,
            patient_id TEXT
        )
    """)

    # -----------------------------------------------------
    # VISITS / MEDICAL RECORDS
    # -----------------------------------------------------

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS visits (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            patient_id TEXT NOT NULL,
            token INTEGER,
            visit_date TEXT,
            disease TEXT,
            diagnosis TEXT,
            prescription TEXT,
            doctor TEXT,
            notes TEXT,
            next_checkup TEXT,
            followup_status TEXT DEFAULT 'Pending',
            created_at TEXT
        )
    """)

    # =====================================================
    # MIGRATION - USERS
    # =====================================================

    user_columns = [
        row["name"]
        for row in cursor.execute(
            "PRAGMA table_info(users)"
        ).fetchall()
    ]

    if "full_name" not in user_columns:
        cursor.execute("""
            ALTER TABLE users
            ADD COLUMN full_name TEXT
        """)

    if "patient_id" not in user_columns:
        cursor.execute("""
            ALTER TABLE users
            ADD COLUMN patient_id TEXT
        """)

    # =====================================================
    # MIGRATION - QUEUE
    # =====================================================

    queue_columns = [
        row["name"]
        for row in cursor.execute(
            "PRAGMA table_info(queue)"
        ).fetchall()
    ]

    if "patient_id" not in queue_columns:
        cursor.execute("""
            ALTER TABLE queue
            ADD COLUMN patient_id TEXT
        """)

    if "completed_at" not in queue_columns:
        cursor.execute("""
            ALTER TABLE queue
            ADD COLUMN completed_at TEXT
        """)

    # =====================================================
    # DEFAULT USERS
    # =====================================================

    default_users = [
        (
            "admin",
            "admin123",
            "admin",
            "Hospital Admin",
            None
        ),
        (
            "receptionist",
            "recep123",
            "receptionist",
            "Receptionist",
            None
        ),
        (
            "doctor",
            "doctor123",
            "doctor",
            "Doctor",
            None
        ),
        (
            "attender",
            "attender123",
            "attender",
            "Attender",
            None
        )
    ]

    for user in default_users:

        existing = cursor.execute("""
            SELECT id
            FROM users
            WHERE username = ?
        """, (user[0],)).fetchone()

        if existing:

            cursor.execute("""
                UPDATE users
                SET password = ?,
                    role = ?,
                    full_name = ?,
                    patient_id = ?
                WHERE username = ?
            """, (
                user[1],
                user[2],
                user[3],
                user[4],
                user[0]
            ))

        else:

            cursor.execute("""
                INSERT INTO users
                (
                    username,
                    password,
                    role,
                    full_name,
                    patient_id
                )
                VALUES (?, ?, ?, ?, ?)
            """, user)

    # =====================================================
    # DEMO PATIENT
    # =====================================================

    demo_patient = cursor.execute("""
        SELECT id
        FROM patients
        WHERE patient_id = 'P001'
    """).fetchone()

    if not demo_patient:

        created_at = datetime.now().strftime(
            "%Y-%m-%d %H:%M:%S"
        )

        cursor.execute("""
            INSERT INTO patients
            (
                patient_id,
                name,
                age,
                gender,
                phone,
                created_at
            )
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            "P001",
            "Demo Patient",
            21,
            "Female",
            "9876543210",
            created_at
        ))

    # =====================================================
    # DEMO PATIENT LOGIN
    # =====================================================

    patient_user = cursor.execute("""
        SELECT id
        FROM users
        WHERE username = 'P001'
    """).fetchone()

    if patient_user:

        cursor.execute("""
            UPDATE users
            SET password = ?,
                role = ?,
                full_name = ?,
                patient_id = ?
            WHERE username = 'P001'
        """, (
            "patient123",
            "patient",
            "Demo Patient",
            "P001"
        ))

    else:

        cursor.execute("""
            INSERT INTO users
            (
                username,
                password,
                role,
                full_name,
                patient_id
            )
            VALUES (?, ?, ?, ?, ?)
        """, (
            "P001",
            "patient123",
            "patient",
            "Demo Patient",
            "P001"
        ))

    conn.commit()
    conn.close()


# =========================================================
# AUTHENTICATION
# =========================================================

def login_required(func):

    @wraps(func)
    def wrapper(*args, **kwargs):

        if "user_id" not in session:
            return jsonify({
                "success": False,
                "message": "Please login first"
            }), 401

        return func(*args, **kwargs)

    return wrapper


def role_required(*roles):

    def decorator(func):

        @wraps(func)
        def wrapper(*args, **kwargs):

            if "user_id" not in session:
                return jsonify({
                    "success": False,
                    "message": "Please login first"
                }), 401

            if session.get("role") not in roles:
                return jsonify({
                    "success": False,
                    "message": "Access denied"
                }), 403

            return func(*args, **kwargs)

        return wrapper

    return decorator


# =========================================================
# HOME
# =========================================================

@app.route("/")
def home():

    if "user_id" in session:
        return redirect("/dashboard")

    return redirect("/login")


# =========================================================
# LOGIN PAGE
# =========================================================

@app.route("/login")
def login_page():
    return render_template("login.html")


# =========================================================
# DASHBOARD
# =========================================================

@app.route("/dashboard")
def dashboard():

    if "user_id" not in session:
        return redirect("/login")

    return render_template("index.html")


# =========================================================
# LOGIN API
# =========================================================

@app.route("/api/login", methods=["POST"])
def login():

    data = request.get_json(silent=True)

    if not data:
        data = request.form.to_dict()

    username = str(
        data.get("username", "")
    ).strip()

    password = str(
        data.get("password", "")
    ).strip()

    if not username or not password:

        return jsonify({
            "success": False,
            "message": "Username and password required"
        }), 400

    init_db()

    conn = get_db()

    user = conn.execute("""
        SELECT *
        FROM users
        WHERE username = ?
        AND password = ?
        LIMIT 1
    """, (
        username,
        password
    )).fetchone()

    conn.close()

    if user is None:

        return jsonify({
            "success": False,
            "message": "Invalid username or password"
        }), 401

    session.clear()

    session["user_id"] = user["id"]
    session["username"] = user["username"]
    session["role"] = user["role"]
    session["full_name"] = user["full_name"]
    session["patient_id"] = user["patient_id"]

    return jsonify({
        "success": True,
        "message": "Login successful",
        "role": user["role"],
        "full_name": user["full_name"],
        "patient_id": user["patient_id"]
    })


# =========================================================
# LOGOUT
# =========================================================

@app.route("/api/logout", methods=["POST"])
def logout():

    session.clear()

    return jsonify({
        "success": True
    })


# =========================================================
# CURRENT USER
# =========================================================

@app.route("/api/me")
@login_required
def me():

    return jsonify({
        "success": True,
        "username": session.get("username"),
        "role": session.get("role"),
        "full_name": session.get("full_name"),
        "patient_id": session.get("patient_id")
    })


# =========================================================
# REGISTER PATIENT
# ATTENDER / ADMIN
# =========================================================

@app.route("/api/register-patient", methods=["POST"])
@role_required("attender", "admin")
def register_patient():

    data = request.get_json(silent=True) or {}

    name = str(
        data.get("name", "")
    ).strip()

    age = data.get("age")

    gender = str(
        data.get("gender", "")
    ).strip()

    phone = str(
        data.get("phone", "")
    ).strip()

    if not name:

        return jsonify({
            "success": False,
            "message": "Patient name is required"
        }), 400

    conn = get_db()

    last = conn.execute("""
        SELECT patient_id
        FROM patients
        ORDER BY id DESC
        LIMIT 1
    """).fetchone()

    if last:

        try:
            number = int(
                last["patient_id"].replace("P", "")
            ) + 1
        except:
            number = 1

    else:
        number = 1

    patient_id = f"P{number:03d}"

    created_at = datetime.now().strftime(
        "%Y-%m-%d %H:%M:%S"
    )

    conn.execute("""
        INSERT INTO patients
        (
            patient_id,
            name,
            age,
            gender,
            phone,
            created_at
        )
        VALUES (?, ?, ?, ?, ?, ?)
    """, (
        patient_id,
        name,
        age,
        gender,
        phone,
        created_at
    ))

    conn.execute("""
        INSERT INTO users
        (
            username,
            password,
            role,
            full_name,
            patient_id
        )
        VALUES (?, ?, ?, ?, ?)
    """, (
        patient_id,
        "patient123",
        "patient",
        name,
        patient_id
    ))

    conn.commit()
    conn.close()

    return jsonify({
        "success": True,
        "message": "Patient registered successfully",
        "patient_id": patient_id,
        "username": patient_id,
        "password": "patient123"
    })


# =========================================================
# SEARCH PATIENT
# =========================================================

@app.route("/api/search-patient")
@role_required(
    "attender",
    "receptionist",
    "doctor",
    "admin"
)
def search_patient():

    keyword = request.args.get(
        "q",
        ""
    ).strip()

    conn = get_db()

    rows = conn.execute("""
        SELECT *
        FROM patients
        WHERE patient_id LIKE ?
        OR name LIKE ?
        OR phone LIKE ?
        ORDER BY id DESC
    """, (
        "%" + keyword + "%",
        "%" + keyword + "%",
        "%" + keyword + "%"
    )).fetchall()

    conn.close()

    return jsonify([
        dict(row)
        for row in rows
    ])


# =========================================================
# ADD TO QUEUE
# RECEPTIONIST / ATTENDER / ADMIN
# =========================================================

@app.route("/api/add", methods=["POST"])
@role_required(
    "receptionist",
    "attender",
    "admin"
)
def add_to_queue():

    data = request.get_json(silent=True) or {}

    patient_id = str(
        data.get("patient_id", "")
    ).strip()

    if not patient_id:

        return jsonify({
            "success": False,
            "message": "Patient ID required"
        }), 400

    conn = get_db()

    patient = conn.execute("""
        SELECT *
        FROM patients
        WHERE patient_id = ?
    """, (patient_id,)).fetchone()

    if patient is None:

        conn.close()

        return jsonify({
            "success": False,
            "message": "Patient not found"
        }), 404

    last = conn.execute("""
        SELECT token
        FROM queue
        ORDER BY id DESC
        LIMIT 1
    """).fetchone()

    if last:
        token = last["token"] + 1
    else:
        token = 1

    created_at = datetime.now().strftime(
        "%Y-%m-%d %H:%M:%S"
    )

    conn.execute("""
        INSERT INTO queue
        (
            token,
            name,
            service_time,
            status,
            created_at,
            patient_id
        )
        VALUES (?, ?, ?, ?, ?, ?)
    """, (
        token,
        patient["name"],
        5,
        "waiting",
        created_at,
        patient_id
    ))

    conn.commit()
    conn.close()

    return jsonify({
        "success": True,
        "token": token,
        "name": patient["name"],
        "patient_id": patient_id,
        "message": f"Token {token} generated successfully"
    })


# =========================================================
# QUEUE
# =========================================================

@app.route("/api/queue")
@login_required
def queue():

    conn = get_db()

    rows = conn.execute("""
        SELECT *
        FROM queue
        WHERE status = 'waiting'
        ORDER BY id ASC
    """).fetchall()

    conn.close()

    result = []

    for i, row in enumerate(rows):

        result.append({
            "token": row["token"],
            "patient_id": row["patient_id"] or "-",
            "name": row["name"],
            "position": i + 1,
            "people_ahead": i,
            "estimated_wait": i * 5
        })

    return jsonify(result)


# =========================================================
# COMPLETE NEXT TOKEN
# RECEPTIONIST / ADMIN
# =========================================================

@app.route("/api/next", methods=["POST"])
@role_required(
    "receptionist",
    "admin"
)
def complete_next():

    conn = get_db()

    row = conn.execute("""
        SELECT *
        FROM queue
        WHERE status = 'waiting'
        ORDER BY id ASC
        LIMIT 1
    """).fetchone()

    if row is None:

        conn.close()

        return jsonify({
            "success": False,
            "message": "Queue is empty"
        })

    completed_at = datetime.now().strftime(
        "%Y-%m-%d %H:%M:%S"
    )

    conn.execute("""
        UPDATE queue
        SET status = 'completed',
            completed_at = ?
        WHERE id = ?
    """, (
        completed_at,
        row["id"]
    ))

    conn.commit()
    conn.close()

    return jsonify({
        "success": True,
        "message": f"Token {row['token']} completed"
    })


# =========================================================
# STATS
# =========================================================

@app.route("/api/stats")
@login_required
def stats():

    conn = get_db()

    waiting = conn.execute("""
        SELECT COUNT(*)
        FROM queue
        WHERE status = 'waiting'
    """).fetchone()[0]

    completed = conn.execute("""
        SELECT COUNT(*)
        FROM queue
        WHERE status = 'completed'
    """).fetchone()[0]

    patients = conn.execute("""
        SELECT COUNT(*)
        FROM patients
    """).fetchone()[0]

    conn.close()

    if waiting <= 3:
        crowd = "LOW"
    elif waiting <= 7:
        crowd = "MODERATE"
    else:
        crowd = "HIGH"

    return jsonify({
        "waiting": waiting,
        "completed": completed,
        "patients": patients,
        "crowd": crowd
    })


# =========================================================
# PATIENT OWN QUEUE
# =========================================================

@app.route("/api/my-queue")
@role_required("patient")
def my_queue():

    patient_id = session.get("patient_id")

    conn = get_db()

    row = conn.execute("""
        SELECT *
        FROM queue
        WHERE patient_id = ?
        AND status = 'waiting'
        ORDER BY id DESC
        LIMIT 1
    """, (patient_id,)).fetchone()

    if row is None:

        conn.close()

        return jsonify({
            "waiting": False
        })

    ahead = conn.execute("""
        SELECT COUNT(*)
        FROM queue
        WHERE status = 'waiting'
        AND id < ?
    """, (row["id"],)).fetchone()[0]

    conn.close()

    return jsonify({
        "waiting": True,
        "token": row["token"],
        "position": ahead + 1,
        "people_ahead": ahead,
        "estimated_wait": ahead * 5
    })


# =========================================================
# ADMIN - MEDICAL RECORD
# =========================================================

@app.route(
    "/api/admin/medical-record",
    methods=["POST"]
)
@role_required("admin")
def save_medical_record():

    data = request.get_json(silent=True) or {}

    patient_id = str(
        data.get("patient_id", "")
    ).strip()

    if not patient_id:

        return jsonify({
            "success": False,
            "message": "Patient ID required"
        }), 400

    conn = get_db()

    patient = conn.execute("""
        SELECT *
        FROM patients
        WHERE patient_id = ?
    """, (patient_id,)).fetchone()

    if patient is None:

        conn.close()

        return jsonify({
            "success": False,
            "message": "Patient not found"
        }), 404

    created_at = datetime.now().strftime(
        "%Y-%m-%d %H:%M:%S"
    )

    visit_date = data.get(
        "visit_date"
    ) or str(date.today())

    conn.execute("""
        INSERT INTO visits
        (
            patient_id,
            token,
            visit_date,
            disease,
            diagnosis,
            prescription,
            doctor,
            notes,
            next_checkup,
            followup_status,
            created_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        patient_id,
        data.get("token"),
        visit_date,
        data.get("disease", ""),
        data.get("diagnosis", ""),
        data.get("prescription", ""),
        data.get("doctor", ""),
        data.get("notes", ""),
        data.get("next_checkup", ""),
        "Pending",
        created_at
    ))

    conn.commit()
    conn.close()

    return jsonify({
        "success": True,
        "message": "Medical record saved successfully"
    })


# =========================================================
# HISTORY
# =========================================================

@app.route("/api/history")
@login_required
def history():

    requested_patient = request.args.get(
        "patient_id"
    )

    if session["role"] == "patient":

        patient_id = session.get(
            "patient_id"
        )

    else:

        patient_id = requested_patient

    if not patient_id:
        return jsonify([])

    conn = get_db()

    rows = conn.execute("""
        SELECT *
        FROM visits
        WHERE patient_id = ?
        ORDER BY id DESC
    """, (patient_id,)).fetchall()

    conn.close()

    return jsonify([
        dict(row)
        for row in rows
    ])


# =========================================================
# DOCTOR PATIENT LIST
# VIEW ONLY
# =========================================================

@app.route("/api/doctor-patients")
@role_required("doctor")
def doctor_patients():

    conn = get_db()

    rows = conn.execute("""
        SELECT
            p.patient_id,
            p.name,
            p.age,
            p.gender,
            p.phone,
            MAX(v.visit_date) AS last_visit
        FROM patients p
        LEFT JOIN visits v
        ON p.patient_id = v.patient_id
        GROUP BY
            p.patient_id,
            p.name,
            p.age,
            p.gender,
            p.phone
        ORDER BY p.id DESC
    """).fetchall()

    conn.close()

    return jsonify([
        dict(row)
        for row in rows
    ])


# =========================================================
# FOLLOWUPS
# =========================================================

@app.route("/api/followups")
@role_required(
    "receptionist",
    "admin"
)
def followups():

    conn = get_db()

    rows = conn.execute("""
        SELECT
            v.*,
            p.name,
            p.phone
        FROM visits v
        JOIN patients p
        ON v.patient_id = p.patient_id
        WHERE v.next_checkup IS NOT NULL
        AND v.next_checkup != ''
        ORDER BY v.next_checkup ASC
    """).fetchall()

    conn.close()

    today = date.today()

    result = []

    for row in rows:

        item = dict(row)

        try:

            checkup_date = datetime.strptime(
                row["next_checkup"],
                "%Y-%m-%d"
            ).date()

            if checkup_date < today:
                status = "OVERDUE"
            elif checkup_date == today:
                status = "DUE TODAY"
            else:
                status = "UPCOMING"

        except:

            status = "UNKNOWN"

        item["status_display"] = status

        result.append(item)

    return jsonify(result)


# =========================================================
# FOLLOWUP STATUS
# =========================================================

@app.route(
    "/api/followup-status",
    methods=["POST"]
)
@role_required(
    "receptionist",
    "admin"
)
def update_followup_status():

    data = request.get_json(silent=True) or {}

    visit_id = data.get("visit_id")

    status = data.get(
        "status",
        "Pending"
    )

    conn = get_db()

    conn.execute("""
        UPDATE visits
        SET followup_status = ?
        WHERE id = ?
    """, (
        status,
        visit_id
    ))

    conn.commit()
    conn.close()

    return jsonify({
        "success": True,
        "message": "Follow-up status updated"
    })


# =========================================================
# ADMIN REPORTS
# =========================================================

@app.route("/api/admin/reports")
@role_required("admin")
def admin_reports():

    conn = get_db()

    total_patients = conn.execute("""
        SELECT COUNT(*)
        FROM patients
    """).fetchone()[0]

    total_visits = conn.execute("""
        SELECT COUNT(*)
        FROM visits
    """).fetchone()[0]

    total_queue = conn.execute("""
        SELECT COUNT(*)
        FROM queue
    """).fetchone()[0]

    pending_followups = conn.execute("""
        SELECT COUNT(*)
        FROM visits
        WHERE followup_status = 'Pending'
    """).fetchone()[0]

    conn.close()

    return jsonify({
        "total_patients": total_patients,
        "total_visits": total_visits,
        "total_queue": total_queue,
        "pending_followups": pending_followups
    })


# =========================================================
# START
# =========================================================

if __name__ == "__main__":

    init_db()

    print("")
    print("========================================")
    print("       SMART HOSPITAL SYSTEM")
    print("========================================")
    print("")
    print("ADMIN")
    print("Username : admin")
    print("Password : admin123")
    print("")
    print("RECEPTIONIST")
    print("Username : receptionist")
    print("Password : recep123")
    print("")
    print("DOCTOR")
    print("Username : doctor")
    print("Password : doctor123")
    print("")
    print("ATTENDER")
    print("Username : attender")
    print("Password : attender123")
    print("")
    print("PATIENT")
    print("Username : P001")
    print("Password : patient123")
    print("")
    print("========================================")
    print("Server: http://127.0.0.1:5000")
    print("========================================")

    app.run(
        debug=True,
        host="127.0.0.1",
        port=5000
    )