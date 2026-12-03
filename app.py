import os
import mysql.connector

from flask import (
    Flask, render_template, request, redirect,
    url_for, flash, session, jsonify
)

from werkzeug.security import generate_password_hash, check_password_hash
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables
env_path = Path(__file__).resolve().parent / ".env"
load_dotenv(dotenv_path=env_path)

# Flask configuration
app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY")



if not app.secret_key:
    raise RuntimeError("SECRET_KEY is missing from .env")


# Database connection
def get_db_connection():
    return mysql.connector.connect(
        host=os.getenv("//pythonanywhere-services.com"),
        user=os.getenv("ManyaShetty"),
        password=os.getenv("QEdO3W@#!rG9ritQsraX"),
        database=os.getenv("ManyaShetty$hospital_management")
    )


# ---------------- HOME PAGE ----------------

@app.route("/")
def home():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("""
        SELECT doctor_id, name, specialization, phone
        FROM doctors
        ORDER BY doctor_id
    """)

    doctors = cursor.fetchall()

    cursor.close()
    conn.close()

    return render_template("index.html", doctors=doctors)


# ---------------- BOOK APPOINTMENT ----------------

@app.route("/book", methods=["POST"])
def book():
    name = request.form["name"]
    age = request.form["age"]
    gender = request.form["gender"]
    phone = request.form["phone"]
    email = request.form["email"]
    doctor_id = request.form["doctor_id"]
    date = request.form["date"]
    time = request.form["time"]

    conn = get_db_connection()
    cursor = conn.cursor()

    try:
        cursor.execute(
            """
            INSERT INTO patients (name, age, gender, phone, email)
            VALUES (%s, %s, %s, %s, %s)
            """,
            (name, age, gender, phone, email)
        )

        patient_id = cursor.lastrowid

        cursor.execute(
            """
            INSERT INTO appointments
            (patient_id, doctor_id, appointment_date, appointment_time)
            VALUES (%s, %s, %s, %s)
            """,
            (patient_id, doctor_id, date, time)
        )

        conn.commit()
        flash("Appointment booked successfully!", "success")

    except Exception:
        conn.rollback()
        flash("Unable to book appointment. Please try again.", "error")

    finally:
        cursor.close()
        conn.close()

    return redirect(url_for("home"))


# ---------------- LIVE DOCTORS API ----------------

@app.route("/api/doctors")
def api_doctors():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("""
        SELECT doctor_id, name, specialization, phone
        FROM doctors
        ORDER BY doctor_id
    """)

    doctors = cursor.fetchall()

    cursor.close()
    conn.close()

    return jsonify(doctors)


# ---------------- ADMIN DASHBOARD ----------------

@app.route("/admin")
def admin():

    if "admin_id" not in session:
        return redirect(url_for("login"))

    search = request.args.get("search", "").strip()
    status = request.args.get("status", "").strip()
    date = request.args.get("date", "").strip()

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    # Dashboard statistics
    cursor.execute("SELECT COUNT(*) AS total FROM patients")
    total_patients = cursor.fetchone()["total"]

    cursor.execute("SELECT COUNT(*) AS total FROM doctors")
    total_doctors = cursor.fetchone()["total"]

    cursor.execute("SELECT COUNT(*) AS total FROM appointments")
    total_appointments = cursor.fetchone()["total"]

    cursor.execute("""
        SELECT status, COUNT(*) AS total
        FROM appointments
        GROUP BY status
    """)

    status_rows = cursor.fetchall()

    status_counts = {
        "Pending": 0,
        "Confirmed": 0,
        "Cancelled": 0
    }

    for row in status_rows:
        if row["status"] in status_counts:
            status_counts[row["status"]] = row["total"]

    # Appointment search and filters
    query = """
        SELECT a.appointment_id,
               p.name AS patient_name,
               p.phone,
               d.name AS doctor_name,
               d.specialization,
               a.appointment_date,
               a.appointment_time,
               a.status
        FROM appointments a
        JOIN patients p ON a.patient_id = p.patient_id
        JOIN doctors d ON a.doctor_id = d.doctor_id
        WHERE 1=1
    """

    values = []

    if search:
        query += " AND p.name LIKE %s"
        values.append("%" + search + "%")

    if status in ["Pending", "Confirmed", "Cancelled"]:
        query += " AND a.status = %s"
        values.append(status)

    if date:
        query += " AND a.appointment_date = %s"
        values.append(date)

    query += " ORDER BY a.appointment_date, a.appointment_time"

    cursor.execute(query, tuple(values))
    appointments = cursor.fetchall()

    cursor.close()
    conn.close()

    return render_template(
        "admin.html",
        appointments=appointments,
        total_patients=total_patients,
        total_doctors=total_doctors,
        total_appointments=total_appointments,
        pending=status_counts["Pending"],
        confirmed=status_counts["Confirmed"],
        cancelled=status_counts["Cancelled"],
        search=search,
        selected_status=status,
        selected_date=date
    )


# ---------------- UPDATE APPOINTMENT STATUS ----------------

@app.route(
    "/update_status/<int:appointment_id>/<status>",
    methods=["POST"]
)
def update_status(appointment_id, status):

    if "admin_id" not in session:
        return redirect(url_for("login"))

    if status not in ["Confirmed", "Cancelled"]:
        flash("Invalid appointment status.", "error")
        return redirect(url_for("admin"))

    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute(
        """
        UPDATE appointments
        SET status = %s
        WHERE appointment_id = %s
        """,
        (status, appointment_id)
    )

    conn.commit()

    cursor.close()
    conn.close()

    flash("Appointment status updated successfully!", "success")

    return redirect(url_for("admin"))


# ---------------- CREATE ADMIN ----------------

@app.route("/create-admin", methods=["GET", "POST"])
def create_admin():

    # After creating your first admin, disable public registration.
    if request.method == "POST":

        username = request.form["username"]
        password = request.form["password"]

        hashed_password = generate_password_hash(password)

        conn = get_db_connection()
        cursor = conn.cursor()

        cursor.execute(
            """
            INSERT INTO admins (username, password)
            VALUES (%s, %s)
            """,
            (username, hashed_password)
        )

        conn.commit()

        cursor.close()
        conn.close()

        flash("Admin created successfully!", "success")

        return redirect(url_for("login"))

    return render_template("create_admin.html")


# ---------------- ADMIN LOGIN ----------------

@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        username = request.form["username"]
        password = request.form["password"]

        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)

        cursor.execute(
            "SELECT * FROM admins WHERE username = %s",
            (username,)
        )

        admin = cursor.fetchone()

        cursor.close()
        conn.close()

        if admin and check_password_hash(admin["password"], password):

            session["admin_id"] = admin["admin_id"]
            session["admin_username"] = admin["username"]

            return redirect(url_for("admin"))

        flash("Invalid username or password.", "error")

    return render_template("login.html")


# ---------------- ADMIN LOGOUT ----------------

@app.route("/logout")
def logout():

    session.clear()

    return redirect(url_for("login"))


# ---------------- LIVE ADMIN DASHBOARD API ----------------

@app.route("/api/admin/dashboard")
def api_admin_dashboard():

    if "admin_id" not in session:
        return jsonify({"error": "Unauthorized"}), 401

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    try:
        # 1. Dashboard statistics
        cursor.execute("SELECT COUNT(*) AS total FROM patients")
        total_patients = cursor.fetchone()["total"]

        cursor.execute("SELECT COUNT(*) AS total FROM doctors")
        total_doctors = cursor.fetchone()["total"]

        cursor.execute("SELECT COUNT(*) AS total FROM appointments")
        total_appointments = cursor.fetchone()["total"]

        cursor.execute("""
            SELECT status, COUNT(*) AS total
            FROM appointments
            GROUP BY status
        """)

        status_rows = cursor.fetchall()

        status_counts = {
            "Pending": 0,
            "Confirmed": 0,
            "Cancelled": 0
        }

        for row in status_rows:
            if row["status"] in status_counts:
                status_counts[row["status"]] = row["total"]

        # 2. Read search and filter values
        search = request.args.get("search", "").strip()
        status = request.args.get("status", "").strip()
        date = request.args.get("date", "").strip()

        # 3. Get appointments
        query = """
            SELECT a.appointment_id,
                   p.name AS patient_name,
                   p.phone,
                   d.name AS doctor_name,
                   d.specialization,
                   DATE_FORMAT(a.appointment_date, '%Y-%m-%d')
                       AS appointment_date,
                   TIME_FORMAT(a.appointment_time, '%H:%i')
                       AS appointment_time,
                   a.status
            FROM appointments a
            JOIN patients p ON a.patient_id = p.patient_id
            JOIN doctors d ON a.doctor_id = d.doctor_id
            WHERE 1=1
        """

        values = []

        if search:
            query += " AND p.name LIKE %s"
            values.append("%" + search + "%")

        if status in ["Pending", "Confirmed", "Cancelled"]:
            query += " AND a.status = %s"
            values.append(status)

        if date:
            query += " AND a.appointment_date = %s"
            values.append(date)

        query += " ORDER BY a.appointment_date, a.appointment_time"

        cursor.execute(query, tuple(values))
        appointments = cursor.fetchall()

        # 4. Get patient records
        cursor.execute("""
            SELECT patient_id, name, age, gender, phone, email
            FROM patients
            ORDER BY patient_id DESC
        """)

        patients = cursor.fetchall()

        # 5. Return all dashboard information
        return jsonify({
            "appointments": appointments,
            "patients": patients,
            "total_patients": total_patients,
            "total_doctors": total_doctors,
            "total_appointments": total_appointments,
            "pending": status_counts["Pending"],
            "confirmed": status_counts["Confirmed"],
            "cancelled": status_counts["Cancelled"]
        })

    finally:
        cursor.close()
        conn.close()


# ---------------- RUN APPLICATION ----------------

if __name__ == "__main__":
    app.run(debug=True)
