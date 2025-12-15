import os
import uuid
import sqlite3
from datetime import timedelta
from flask import Flask, jsonify, request, send_from_directory, abort
from flask_cors import CORS
from werkzeug.utils import secure_filename
from flask_bcrypt import Bcrypt
from flask_jwt_extended import (
    create_access_token, get_jwt_identity, jwt_required, JWTManager,
    verify_jwt_in_request, get_jwt
)

# --- CONFIG ---
UPLOAD_FOLDER = os.getenv("UPLOAD_FOLDER", "uploads")
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif'}
DB_FILE = os.getenv("DB_FILE", "reports.db")

os.makedirs(UPLOAD_FOLDER, exist_ok=True)

app = Flask(__name__)
CORS(app)

# Secrets
app.config['JWT_SECRET_KEY'] = os.getenv("JWT_SECRET_KEY", "dev-temp-key-please-change")
app.config['SECRET_KEY'] = os.getenv("SECRET_KEY", "dev-secret-key")
app.config['JWT_ACCESS_TOKEN_EXPIRES'] = timedelta(days=7)

jwt = JWTManager(app)
bcrypt = Bcrypt(app)

# --- DB helper ---
def get_db_connection():
    db_exists = os.path.exists(DB_FILE)
    conn = sqlite3.connect(DB_FILE, check_same_thread=False)
    conn.row_factory = sqlite3.Row

    if not db_exists:
        print(f"Creating new database at {DB_FILE}")
        with conn:
            conn.execute("""
                CREATE TABLE users (
                    usn TEXT PRIMARY KEY NOT NULL,
                    email TEXT NOT NULL UNIQUE,
                    password_hash TEXT NOT NULL,
                    role TEXT NOT NULL DEFAULT 'student',
                    created_at TEXT DEFAULT (datetime('now'))
                );
            """)
            conn.execute("""
                CREATE TABLE reports (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    student_usn TEXT NOT NULL,
                    category TEXT NOT NULL,
                    building TEXT,
                    floor TEXT,
                    room TEXT,
                    description TEXT,
                    image_url TEXT,
                    status TEXT DEFAULT 'Submitted',
                    assigned_to TEXT DEFAULT 'Unassigned',
                    created_at TEXT DEFAULT (datetime('now')),
                    FOREIGN KEY (student_usn) REFERENCES users (usn)
                );
            """)
    return conn

_conn = get_db_connection()
_conn.close()

def ensure_initial_admin():
    admin_usn = os.getenv("INITIAL_ADMIN_USN")
    admin_email = os.getenv("INITIAL_ADMIN_EMAIL")
    admin_password = os.getenv("INITIAL_ADMIN_PASSWORD")
    if admin_usn and admin_email and admin_password:
        conn = get_db_connection()
        existing = conn.execute('SELECT * FROM users WHERE usn = ?', (admin_usn,)).fetchone()
        if not existing:
            pw_hash = bcrypt.generate_password_hash(admin_password).decode('utf-8')
            with conn:
                conn.execute('INSERT INTO users (usn, email, password_hash, role) VALUES (?, ?, ?, ?)',
                             (admin_usn, admin_email, pw_hash, 'admin'))
            print("Created initial admin user from environment variables.")
        conn.close()

ensure_initial_admin()

# --- Helpers ---
def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def require_admin():
    try:
        verify_jwt_in_request()
    except Exception:
        abort(401, description="Missing or invalid token")
    
    claims = get_jwt() 
    
    if not claims.get('role') or claims.get('role') != 'admin':
        abort(403, description="Admin privileges required")

# --- AUTH ENDPOINTS ---
@app.route('/register', methods=['POST'])
def register():
    data = request.get_json() or {}
    usn = (data.get('usn') or "").strip()
    email = (data.get('email') or "").strip()
    password = data.get('password') or ""
    role = (data.get('role') or "student").strip().lower()
    if not usn or not email or not password:
        return jsonify({"msg": "Missing required fields"}), 400
    if role not in ('student', 'admin'):
        role = 'student'

    hashed_password = bcrypt.generate_password_hash(password).decode('utf-8')
    try:
        conn = get_db_connection()
        with conn:
            conn.execute('INSERT INTO users (usn, email, password_hash, role) VALUES (?, ?, ?, ?)',
                         (usn, email, hashed_password, role))
        conn.close()
    except sqlite3.IntegrityError:
        return jsonify({"msg": "USN or Email already exists"}), 409
    return jsonify({"msg": "User created successfully"}), 201

@app.route('/login', methods=['POST'])
def login():
    data = request.get_json() or {}
    usn = (data.get('usn') or "").strip()
    password = data.get('password') or ""
    if not usn or not password:
        return jsonify({"msg": "USN and password required"}), 400

    conn = get_db_connection()
    user_row = conn.execute('SELECT * FROM users WHERE usn = ?', (usn,)).fetchone()
    conn.close()
    if user_row and bcrypt.check_password_hash(user_row['password_hash'], password):
        
        identity = user_row['usn']
        additional_claims = {
            "role": user_row['role'],
            "email": user_row['email']
        }
        
        access_token = create_access_token(
            identity=identity, 
            additional_claims=additional_claims
        )
        return jsonify(access_token=access_token), 200
    else:
        return jsonify({"msg": "Bad USN or password"}), 401

# --- FILE UPLOAD ---
@app.route('/upload_image', methods=['POST'])
def upload_image():
    if 'file' not in request.files:
        return jsonify({"status": "error", "message": "No file part"}), 400
    file = request.files['file']
    if not file or file.filename == '':
        return jsonify({"status": "error", "message": "No selected file"}), 400
    if not allowed_file(file.filename):
        return jsonify({"status": "error", "message": "File type not allowed"}), 400

    filename = secure_filename(file.filename)
    ext = filename.rsplit('.', 1)[1].lower()
    unique_name = f"{uuid.uuid4().hex}.{ext}"
    filepath = os.path.join(UPLOAD_FOLDER, unique_name)
    file.save(filepath)
    image_url = f"/uploads/{unique_name}"
    return jsonify({"status": "success", "image_url": image_url}), 201

@app.route('/uploads/<path:filename>')
def send_uploaded_file(filename):
    return send_from_directory(UPLOAD_FOLDER, filename, as_attachment=False)

# --- REPORTS ---
@app.route('/add_report', methods=['POST'])
@jwt_required()
def add_report():
    usn = get_jwt_identity() 
    data = request.get_json() or {}
    category = (data.get('category') or "").strip()
    description = str(data.get('description') or "").strip()

    if not category:
        return jsonify({"msg": "Category is required"}), 400

    try:
        conn = get_db_connection()
        with conn:
            conn.execute(
                'INSERT INTO reports (student_usn, category, building, floor, room, description, image_url, status, assigned_to) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)',
                (usn, category, data.get('building', '').strip(), data.get('floor', '').strip(), data.get('room', '').strip(), description, data.get('image_url', ''), 'Submitted', 'Unassigned')
            )
        conn.close()
        return jsonify({"status": "success", "message": "Report added"}), 201
    except Exception as e:
        print(f"Error adding report: {e}")
        return jsonify({"status": "error", "msg": "Internal server error"}), 500

# ===================================================================
# NEW SECURE ENDPOINT FOR STUDENT'S OWN REPORTS
# ===================================================================
@app.route('/reports/my-reports', methods=['GET'])
@jwt_required()
def get_my_reports():
    usn = get_jwt_identity() # Get the logged-in student's USN
    
    conn = get_db_connection()
    reports_cursor = conn.execute(
        'SELECT id, category, building, floor, room, description, image_url, status, created_at FROM reports WHERE student_usn = ? ORDER BY id DESC', 
        (usn,)
    )
    reports = [dict(row) for row in reports_cursor.fetchall()]
    conn.close()
    return jsonify(reports)
# ===================================================================

# --- ADMIN ENDPOINTS (protected) ---
@app.route('/admin/all_reports', methods=['GET'])
def get_all_reports():
    try:
        require_admin()
    except Exception as e:
        return jsonify({"msg": str(e)}), getattr(e, 'code', 401)

    conn = get_db_connection()
    reports_cursor = conn.execute('SELECT r.*, u.email FROM reports r JOIN users u ON r.student_usn = u.usn ORDER BY r.id DESC')
    reports = [dict(row) for row in reports_cursor.fetchall()]
    conn.close()
    return jsonify(reports)

@app.route('/admin/update_report/<int:report_id>', methods=['POST'])
def update_report_status(report_id):
    try:
        require_admin()
    except Exception as e:
        return jsonify({"msg": str(e)}), getattr(e, 'code', 401)

    data = request.get_json() or {}
    new_status = data.get('status')
    new_assigned_to = data.get('assigned_to')
    try:
        conn = get_db_connection()
        with conn:
            if new_status:
                conn.execute('UPDATE reports SET status = ? WHERE id = ?', (new_status, report_id))
            if new_assigned_to:
                conn.execute('UPDATE reports SET assigned_to = ? WHERE id = ?', (new_assigned_to, report_id))
        conn.close()
        return jsonify({"status": "success", "message": "Report updated"})
    except Exception as e:
        print(f"Error: {e}")
        return jsonify({"status": "error", "message": "Internal server error"}), 500

# --- RUN ---
if __name__ == '__main__':
    print("Starting app. DB file:", DB_FILE)
    app.run(host='0.0.0.0', port=int(os.getenv("PORT", 5000)), debug=False)