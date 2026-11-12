
import sqlite3
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, session, flash
from database import DATABASE_PATH, initialize_database, hash_password, verify_password

app = Flask(__name__)
app.secret_key = "emp-development-secret-key"


def get_db_connection():
    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def login_required(function):
    @wraps(function)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            flash("Please log in first.", "error")
            return redirect(url_for("login"))
        return function(*args, **kwargs)
    return wrapper


def role_required(role):
    def decorator(function):
        @wraps(function)
        def wrapper(*args, **kwargs):
            if "user_id" not in session:
                flash("Please log in first.", "error")
                return redirect(url_for("login"))

            if session.get("role") != role:
                flash("You are not authorized to access this page.", "error")
                return redirect(url_for("login"))

            return function(*args, **kwargs)
        return wrapper
    return decorator


@app.route("/")
def home():
    return redirect(url_for("login"))


@app.route("/register/student", methods=["GET", "POST"])
def student_register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        if not name or not email or not password:
            flash("Please fill in all required fields.", "error")
            return redirect(url_for("student_register"))

        if password != confirm_password:
            flash("Passwords do not match.", "error")
            return redirect(url_for("student_register"))

        connection = get_db_connection()

        try:
            connection.execute(
                """
                INSERT INTO users (name, email, password_hash, role)
                VALUES (?, ?, ?, 'student')
                """,
                (name, email, hash_password(password))
            )
            connection.commit()
            flash("Student registration successful. Please log in.", "success")
            return redirect(url_for("login"))

        except sqlite3.IntegrityError:
            flash("An account with this email already exists.", "error")
            return redirect(url_for("student_register"))

        finally:
            connection.close()

    return render_template("student_register.html")


@app.route("/register/examiner", methods=["GET", "POST"])
def examiner_register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")
        contact_details = request.form.get("contact_details", "").strip()
        department = request.form.get("department", "").strip()

        if not name or not email or not password or not department:
            flash("Please fill in all required fields.", "error")
            return redirect(url_for("examiner_register"))

        if password != confirm_password:
            flash("Passwords do not match.", "error")
            return redirect(url_for("examiner_register"))

        connection = get_db_connection()

        try:
            cursor = connection.execute(
                """
                INSERT INTO users (name, email, password_hash, role)
                VALUES (?, ?, ?, 'examiner')
                """,
                (name, email, hash_password(password))
            )

            examiner_id = cursor.lastrowid

            connection.execute(
                """
                INSERT INTO examiner_profiles
                (examiner_id, contact_details, department, status)
                VALUES (?, ?, ?, 'Pending')
                """,
                (examiner_id, contact_details, department)
            )

            connection.commit()
            flash("Registration submitted. Please wait for admin approval.", "success")
            return redirect(url_for("login"))

        except sqlite3.IntegrityError:
            connection.rollback()
            flash("An account with this email already exists.", "error")
            return redirect(url_for("examiner_register"))

        finally:
            connection.close()

    return render_template("examiner_register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        connection = get_db_connection()

        user = connection.execute(
            "SELECT * FROM users WHERE email = ?",
            (email,)
        ).fetchone()

        if user is None or not verify_password(password, user["password_hash"]):
            connection.close()
            flash("Invalid email or password.", "error")
            return redirect(url_for("login"))

        if user["role"] == "examiner":
            examiner = connection.execute(
                "SELECT status FROM examiner_profiles WHERE examiner_id = ?",
                (user["user_id"],)
            ).fetchone()

            connection.close()

            if examiner is None or examiner["status"] != "Approved":
                flash("Your examiner account is awaiting admin approval.", "error")
                return redirect(url_for("login"))

        else:
            connection.close()

        session.clear()
        session["user_id"] = user["user_id"]
        session["name"] = user["name"]
        session["role"] = user["role"]

        if user["role"] == "admin":
            return redirect(url_for("admin_dashboard"))
        elif user["role"] == "examiner":
            return redirect(url_for("examiner_dashboard"))
        else:
            return redirect(url_for("student_dashboard"))

    return render_template("login.html")


@app.route("/logout")
@login_required
def logout():
    session.clear()
    flash("You have been logged out.", "success")
    return redirect(url_for("login"))


@app.route("/admin/dashboard")
@role_required("admin")
def admin_dashboard():
    connection = get_db_connection()

    pending_examiners = connection.execute(
        """
        SELECT users.user_id, users.name, users.email,
               examiner_profiles.department,
               examiner_profiles.contact_details
        FROM users
        JOIN examiner_profiles
        ON users.user_id = examiner_profiles.examiner_id
        WHERE examiner_profiles.status = 'Pending'
        """
    ).fetchall()

    connection.close()

    return render_template(
        "admin_dashboard.html",
        pending_examiners=pending_examiners
    )


@app.route("/admin/examiner/<int:examiner_id>/<action>", methods=["POST"])
@role_required("admin")
def examiner_approval(examiner_id, action):
    if action not in ["approve", "reject"]:
        flash("Invalid action.", "error")
        return redirect(url_for("admin_dashboard"))

    status = "Approved" if action == "approve" else "Rejected"

    connection = get_db_connection()

    cursor = connection.execute(
        """
        UPDATE examiner_profiles
        SET status = ?
        WHERE examiner_id = ?
        """,
        (status, examiner_id)
    )

    connection.commit()
    connection.close()

    if cursor.rowcount == 0:
        flash("Examiner account not found.", "error")
    else:
        flash(f"Examiner {status.lower()} successfully.", "success")

    return redirect(url_for("admin_dashboard"))


@app.route("/examiner/dashboard")
@role_required("examiner")
def examiner_dashboard():
    return render_template("examiner_dashboard.html")


@app.route("/student/dashboard")
@role_required("student")
def student_dashboard():
    return render_template("student_dashboard.html")


if __name__ == "__main__":
    initialize_database()
    app.run(debug=True)
