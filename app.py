
from flask import Flask, render_template, request, redirect, url_for, flash
import mysql.connector
from flask import session
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = "carepoint@123"

def get_db_connection():
    return mysql.connector.connect(
        host="localhost",
        user="root",
        password="QEdO3W@#!rG9ritQsraX",
        database="hospital_management"
    )

@app.route("/")
def home():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("SELECT * FROM doctors")
    doctors = cursor.fetchall()

    cursor.close()
    conn.close()

    return render_template("index.html", doctors=doctors)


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

    cursor.execute(
        """INSERT INTO patients (name, age, gender, phone, email)
           VALUES (%s, %s, %s, %s, %s)""",
        (name, age, gender, phone, email)
    )

    patient_id = cursor.lastrowid

    cursor.execute(
        """INSERT INTO appointments
           (patient_id, doctor_id, appointment_date, appointment_time)
           VALUES (%s, %s, %s, %s)""",
        (patient_id, doctor_id, date, time)
    )

    conn.commit()
    cursor.close()
    conn.close()

    flash("Appointment booked successfully!")
    return redirect(url_for("home"))



@app.route("/admin")
def admin():
    if "admin_id" not in session:
        return redirect(url_for("login"))

    # Keep your existing conn = get_db_connection() and queries below this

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

    



@app.route("/update_status/<int:appointment_id>/<status>", methods=["POST"])
def update_status(appointment_id, status):
    if "admin_id" not in session:
        return redirect(url_for("login"))

    if status not in ["Confirmed", "Cancelled"]:
        flash("Invalid appointment status.", "error")
        return redirect(url_for("admin"))


    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("UPDATE appointments SET status = %s WHERE appointment_id = %s", (status, appointment_id))
    conn.commit()
    cursor.close()
    conn.close()
    return redirect(url_for("admin"))
  
@app.route("/create-admin", methods=["GET", "POST"])
def create_admin():
    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]

        hashed_password = generate_password_hash(password)

        conn = get_db_connection()
        cursor = conn.cursor()

        cursor.execute(
            "INSERT INTO admins (username, password) VALUES (%s, %s)",
            (username, hashed_password)
        )

        conn.commit()
        cursor.close()
        conn.close()
        flash("Admin created!", "success")
        return redirect(url_for("login"))

    return render_template("create_admin.html")

   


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

        return "Invalid username or password"

    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))

if __name__ == "__main__":
    app.run(debug=True)
