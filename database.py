import sqlite3
import os
import json
import time
import hashlib

DB_PATH = os.path.join(os.path.dirname(__file__), "aquasense.db")

def hash_password(password: str) -> str:
    """Standard SHA-256 password hash."""
    return hashlib.sha256(password.encode('utf-8')).hexdigest()

def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db(dataset_records=None):
    """Initializes SQLite database schema and seeds initial dataset and users."""
    conn = get_db_connection()
    cursor = conn.cursor()

    # 1. Dataset Records Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS dataset_records (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        ph REAL,
        hardness REAL,
        solids REAL,
        chloramines REAL,
        sulfate REAL,
        conductivity REAL,
        organic_carbon REAL,
        trihalomethanes REAL,
        turbidity REAL,
        potability INTEGER
    )
    """)

    # 2. Real-Time Telemetry Logs Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS telemetry_logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        timestamp TEXT,
        node_id TEXT,
        ph REAL,
        turbidity REAL,
        solids REAL,
        chloramines REAL,
        do REAL,
        conductivity REAL,
        orp REAL,
        temperature REAL,
        wqi REAL,
        status TEXT,
        is_anomaly INTEGER
    )
    """)

    # 3. Industrial Actuator Override Logs Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS actuator_logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        timestamp TEXT,
        node_id TEXT,
        actuator_key TEXT,
        new_state TEXT
    )
    """)

    # 4. Anomaly Event Log Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS anomaly_events (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        timestamp TEXT,
        node_id TEXT,
        anomaly_type TEXT
    )
    """)

    # 5. User Authentication Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL,
        full_name TEXT NOT NULL,
        role TEXT NOT NULL,
        designation TEXT,
        created_at TEXT
    )
    """)

    # 6. Login Access Audit Log
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS login_logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        timestamp TEXT,
        username TEXT,
        ip_address TEXT,
        status TEXT
    )
    """)

    conn.commit()

    # Seed Default Industrial Users if table is empty
    cursor.execute("SELECT COUNT(*) FROM users")
    user_count = cursor.fetchone()[0]
    if user_count == 0:
        default_users = [
            ("admin", hash_password("admin@aquasense123"), "Supervisor Sandeep", "admin", "Chief Plant Director & Operations Lead"),
            ("engineer", hash_password("engineer@aqua2026"), "Dr. Elena Chen", "analyst", "Senior Water Quality AI Specialist"),
            ("operator", hash_password("operator@plant123"), "Rajesh Kumar", "operator", "Field IoT Actuator & Valve Operator"),
            ("guest", hash_password("guest@water"), "Auditor Guest", "viewer", "Municipal Regulatory Inspector (Read-Only)")
        ]
        now_str = time.strftime("%Y-%m-%d %H:%M:%S")
        for u in default_users:
            cursor.execute("""
            INSERT INTO users (username, password_hash, full_name, role, designation, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """, (u[0], u[1], u[2], u[3], u[4], now_str))
        conn.commit()

    # Seed dataset if table is empty
    cursor.execute("SELECT COUNT(*) FROM dataset_records")
    count = cursor.fetchone()[0]

    if count == 0 and dataset_records is not None:
        if hasattr(dataset_records, 'to_dict'):
            records_list = dataset_records.to_dict(orient='records')
        else:
            records_list = dataset_records

        for r in records_list:
            cursor.execute("""
            INSERT INTO dataset_records 
            (ph, hardness, solids, chloramines, sulfate, conductivity, organic_carbon, trihalomethanes, turbidity, potability)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                r.get('ph'), r.get('Hardness'), r.get('Solids'), r.get('Chloramines'),
                r.get('Sulfate'), r.get('Conductivity'), r.get('Organic_Carbon'),
                r.get('Trihalomethanes'), r.get('Turbidity'), r.get('Potability')
            ))
        conn.commit()

    conn.close()

def verify_user(username: str, password: str):
    """Verifies user credentials against SQLite database."""
    conn = get_db_connection()
    cursor = conn.cursor()
    pwd_hash = hash_password(password)
    cursor.execute("SELECT id, username, full_name, role, designation FROM users WHERE username = ? AND password_hash = ?", (username.strip().lower(), pwd_hash))
    user = cursor.fetchone()
    conn.close()
    if user:
        return dict(user)
    return None

def register_user(username: str, password: str, full_name: str, role: str = "operator", designation: str = "Certified Water Quality Operator"):
    """Registers a new user into SQLite database."""
    conn = get_db_connection()
    cursor = conn.cursor()
    username_clean = username.strip().lower()
    
    cursor.execute("SELECT id FROM users WHERE username = ?", (username_clean,))
    if cursor.fetchone():
        conn.close()
        return False, "Username already exists. Please choose a different username."
        
    pwd_hash = hash_password(password)
    now_str = time.strftime("%Y-%m-%d %H:%M:%S")
    cursor.execute("""
    INSERT INTO users (username, password_hash, full_name, role, designation, created_at)
    VALUES (?, ?, ?, ?, ?, ?)
    """, (username_clean, pwd_hash, full_name.strip(), role.strip().lower(), designation.strip(), now_str))
    conn.commit()
    user_id = cursor.lastrowid
    conn.close()
    return True, {
        "id": user_id,
        "username": username_clean,
        "full_name": full_name.strip(),
        "role": role.strip().lower(),
        "designation": designation.strip()
    }

def log_login_event(username: str, ip: str, status: str):
    """Records login attempt for industrial security compliance."""
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("INSERT INTO login_logs (timestamp, username, ip_address, status) VALUES (?, ?, ?, ?)",
                       (time.strftime("%Y-%m-%d %H:%M:%S"), username, ip, status))
        conn.commit()
        conn.close()
    except Exception as e:
        print("Login audit log error:", e)

def list_system_accounts():
    """Lists preconfigured credentials for display on login portal."""
    return [
        {
            "username": "admin",
            "password": "admin@aquasense123",
            "role": "admin",
            "role_title": "Plant Supervisor (Admin)",
            "name": "Supervisor Sandeep",
            "access": "Full System Access: Valves, Anomaly Lab, ML Retraining, PDF Reports"
        },
        {
            "username": "engineer",
            "password": "engineer@aqua2026",
            "role": "analyst",
            "role_title": "AI & Water Quality Lead",
            "name": "Dr. Elena Chen",
            "access": "Analysis Access: ML Simulator, Retraining, Telemetry, PDF Reports"
        },
        {
            "username": "operator",
            "password": "operator@plant123",
            "role": "operator",
            "role_title": "Field Plant Operator",
            "name": "Rajesh Kumar",
            "access": "Operations Access: Live Telemetry, Valve & Actuator Controls"
        },
        {
            "username": "guest",
            "password": "guest@water",
            "role": "viewer",
            "role_title": "Environmental Auditor",
            "name": "Auditor Guest",
            "access": "Read-Only Access: Live Stream Telemetry & GIS Topology Map"
        }
    ]

def log_telemetry_event(node_id, telemetry, ai_prediction):
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("""
        INSERT INTO telemetry_logs 
        (timestamp, node_id, ph, turbidity, solids, chloramines, do, conductivity, orp, temperature, wqi, status, is_anomaly)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            time.strftime("%Y-%m-%d %H:%M:%S"),
            node_id,
            telemetry.get('ph'),
            telemetry.get('Turbidity'),
            telemetry.get('Solids'),
            telemetry.get('Chloramines'),
            telemetry.get('DO', 7.5),
            telemetry.get('Conductivity'),
            telemetry.get('ORP'),
            telemetry.get('Temperature'),
            ai_prediction.get('wqi'),
            ai_prediction.get('status'),
            1 if ai_prediction.get('is_anomaly') else 0
        ))
        conn.commit()
        conn.close()
    except Exception as e:
        print("DB Log Error:", e)

def get_db_stats():
    conn = get_db_connection()
    cursor = conn.cursor()
    
    stats = {}
    for table in ['dataset_records', 'telemetry_logs', 'actuator_logs', 'anomaly_events', 'users', 'login_logs']:
        cursor.execute(f"SELECT COUNT(*) FROM {table}")
        stats[table] = cursor.fetchone()[0]
        
    conn.close()
    return stats
