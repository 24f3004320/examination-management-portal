
from multiprocessing.dummy import connection
from multiprocessing import connection
import sqlite3
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, session, flash
from database import DATABASE_PATH, initialize_database, hash_password, verify_password
from datetime import date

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

    statistics = {
        "total_courses": connection.execute(
            "SELECT COUNT(*) FROM courses"
        ).fetchone()[0],

        "total_examinations": connection.execute(
            "SELECT COUNT(*) FROM examinations"
        ).fetchone()[0],

        "total_examiners": connection.execute(
            "SELECT COUNT(*) FROM users WHERE role = 'examiner'"
        ).fetchone()[0],

        "total_students": connection.execute(
            "SELECT COUNT(*) FROM users WHERE role = 'student'"
        ).fetchone()[0],

        "total_slots": connection.execute(
            "SELECT COUNT(*) FROM exam_slots"
        ).fetchone()[0],

        "total_bookings": connection.execute(
            "SELECT COUNT(*) FROM bookings"
        ).fetchone()[0]
    }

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
        statistics=statistics,
        pending_examiners=pending_examiners
    )

@app.route("/admin/courses")
@role_required("admin")
def courses():
    connection = get_db_connection()

    all_courses = connection.execute(
        """
        SELECT * FROM courses
        ORDER BY course_id DESC
        """
    ).fetchall()

    connection.close()

    return render_template(
        "courses.html",
        courses=all_courses
    )


@app.route("/admin/examiner/<int:examiner_id>/<action>", methods=["POST"])
@role_required("admin")
def examiner_approval(examiner_id, action):

    status_actions = {
        "approve": "Approved",
        "reject": "Rejected",
        "deactivate": "Deactivated",
        "activate": "Approved"
    }

    if action not in status_actions:
        flash("Invalid action.", "error")
        return redirect(url_for("examiner_management"))

    status = status_actions[action]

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

    return redirect(url_for("examiner_management"))


# ==========================================
# EXAMINER MANAGEMENT
# ==========================================

@app.route("/admin/examiners")
@role_required("admin")
def examiner_management():

    connection = get_db_connection()

    all_examiners = connection.execute(
        """
        SELECT
            users.user_id,
            users.name,
            users.email,
            examiner_profiles.department,
            examiner_profiles.contact_details,
            examiner_profiles.status
        FROM users
        JOIN examiner_profiles
        ON users.user_id = examiner_profiles.examiner_id
        ORDER BY users.user_id DESC
        """
    ).fetchall()

    connection.close()

    return render_template(
        "examiner_management.html",
        examiners=all_examiners
    )

# ==========================================
# EXAMINER DASHBOARD
# ==========================================

@app.route("/examiner/dashboard")
@role_required("examiner")
def examiner_dashboard():

    examiner_id = session["user_id"]

    connection = get_db_connection()

    # Get examiner profile
    examiner = connection.execute(
        """
        SELECT
            u.name,
            u.email,
            ep.department,
            ep.contact_details,
            ep.status
        FROM users u
        JOIN examiner_profiles ep
            ON u.user_id = ep.examiner_id
        WHERE u.user_id = ?
        """,
        (examiner_id,)
    ).fetchone()

    # Get examinations assigned through examiner's slots
    assigned_examinations = connection.execute(
        """
        SELECT DISTINCT
            e.exam_id,
            e.exam_name,
            e.exam_type,
            c.course_code,
            c.course_name
        FROM exam_slots s
        JOIN examinations e
            ON s.examination_id = e.exam_id
        JOIN courses c
            ON e.course_id = c.course_id
        WHERE s.examiner_id = ?
        ORDER BY e.exam_id DESC
        """,
        (examiner_id,)
    ).fetchall()

    # Dashboard statistics
    statistics = {
        "total_examinations": connection.execute(
            """
            SELECT COUNT(DISTINCT examination_id)
            FROM exam_slots
            WHERE examiner_id = ?
            """,
            (examiner_id,)
        ).fetchone()[0],

        "total_slots": connection.execute(
            """
            SELECT COUNT(*)
            FROM exam_slots
            WHERE examiner_id = ?
            """,
            (examiner_id,)
        ).fetchone()[0],

        "total_students": connection.execute(
            """
            SELECT COUNT(*)
            FROM bookings b
            JOIN exam_slots s ON b.slot_id = s.slot_id
            WHERE s.examiner_id = ?
              AND b.status = 'Booked'
            """,
            (examiner_id,)
        ).fetchone()[0],

        "pending_evaluations": connection.execute(
            """
            SELECT COUNT(*)
            FROM bookings b
            JOIN exam_slots s ON b.slot_id = s.slot_id
            WHERE s.examiner_id = ?
              AND b.status = 'Booked'
              AND EXISTS (
                  SELECT 1
                  FROM exam_rubrics r
                  WHERE r.examination_id = s.examination_id
              )
              AND (
                  SELECT COUNT(DISTINCT es.rubric_id)
                  FROM evaluation_scores es
                  WHERE es.booking_id = b.booking_id
              ) < (
                  SELECT COUNT(*)
                  FROM exam_rubrics r
                  WHERE r.examination_id = s.examination_id
              )
            """,
            (examiner_id,)
        ).fetchone()[0]
    }

    connection.close()

    return render_template(
        "examiner_dashboard.html",
        examiner=examiner,
        statistics=statistics,
        examinations=assigned_examinations
    )


# ==========================================
# EXAMINER PROFILE UPDATE
# ==========================================

@app.route("/examiner/profile", methods=["GET", "POST"])
@role_required("examiner")
def examiner_profile():

    examiner_id = session["user_id"]
    connection = get_db_connection()

    examiner = connection.execute(
        """
        SELECT
            u.user_id,
            u.name,
            u.email,
            ep.department,
            ep.contact_details,
            ep.status
        FROM users u
        JOIN examiner_profiles ep
            ON u.user_id = ep.examiner_id
        WHERE u.user_id = ?
          AND u.role = 'examiner'
        """,
        (examiner_id,)
    ).fetchone()

    if examiner is None:
        connection.close()
        flash("Examiner profile not found.", "error")
        return redirect(url_for("logout"))

    if request.method == "POST":

        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        department = request.form.get("department", "").strip()
        contact_details = request.form.get("contact_details", "").strip()

        if not name or not email or not department:
            connection.close()
            flash(
                "Name, email and department are required.",
                "error"
            )
            return redirect(url_for("examiner_profile"))

        if "@" not in email or "." not in email.split("@")[-1]:
            connection.close()
            flash("Please enter a valid email address.", "error")
            return redirect(url_for("examiner_profile"))

        try:
            connection.execute(
                """
                UPDATE users
                SET name = ?, email = ?
                WHERE user_id = ? AND role = 'examiner'
                """,
                (name, email, examiner_id)
            )

            connection.execute(
                """
                UPDATE examiner_profiles
                SET department = ?, contact_details = ?
                WHERE examiner_id = ?
                """,
                (department, contact_details, examiner_id)
            )

            connection.commit()

            session["name"] = name

            flash("Examiner profile updated successfully!", "success")
            return redirect(url_for("examiner_profile"))

        except sqlite3.IntegrityError:
            connection.rollback()
            flash("This email address is already registered.", "error")

        except Exception:
            connection.rollback()
            app.logger.exception("Examiner profile update failed.")
            flash("Unable to update profile. Please try again.", "error")

    connection.close()

    return render_template(
        "examiner_profile.html",
        examiner=examiner
    )


@app.route("/student/dashboard")
@role_required("student")
def student_dashboard():

    student_id = session["user_id"]
    today = date.today().isoformat()
    search_term = request.args.get("q", "").strip()
    exam_type_filter = request.args.get("exam_type", "").strip()
    date_filter = request.args.get("exam_date", "").strip()

    connection = get_db_connection()

    # Student profile
    student = connection.execute(
        """
        SELECT user_id, name, email
        FROM users
        WHERE user_id = ? AND role = 'student'
        """,
        (student_id,)
    ).fetchone()

    # Available examination slots during the booking period
    available_slots = connection.execute(
        """
        SELECT
            s.slot_id,
            s.slot_date,
            s.start_time,
            s.end_time,
            s.maximum_student_capacity,
            s.available_seats,
            e.exam_id,
            e.exam_name,
            e.exam_type,
            c.course_code,
            c.course_name,
            u.name AS examiner_name,
            t.booking_start_date,
            t.booking_end_date
        FROM exam_slots s
        JOIN examinations e ON s.examination_id = e.exam_id
        JOIN courses c ON e.course_id = c.course_id
        JOIN users u ON s.examiner_id = u.user_id
        JOIN examination_timelines t
            ON t.examination_id = e.exam_id
        WHERE e.status = 'Active'
          AND c.status = 'Active'
          AND s.available_seats > 0
          AND s.status = 'Available'
          AND t.booking_open = 1
          AND date(?) BETWEEN date(t.booking_start_date)
                          AND date(t.booking_end_date)
          AND date(s.slot_date) >= date(?)
          AND (
            e.exam_name LIKE ?
            OR c.course_code LIKE ?
            OR c.course_name LIKE ?
        )
AND (? = '' OR e.exam_type = ?)
AND (? = '' OR date(s.slot_date) = date(?))
        ORDER BY s.slot_date, s.start_time
        """,
        (
    today,
    today,
    f"%{search_term}%",
    f"%{search_term}%",
    f"%{search_term}%",
    exam_type_filter,
    exam_type_filter,
    date_filter,
    date_filter
)
    ).fetchall()

    # Student's upcoming confirmed bookings
    upcoming_bookings = connection.execute(
        """
        SELECT
            b.booking_id,
            b.booking_date,
            b.status,
            s.slot_id,
            s.slot_date,
            s.start_time,
            s.end_time,
            e.exam_name,
            c.course_code,
            t.booking_end_date,
            u.name AS examiner_name
        FROM bookings b
        JOIN exam_slots s ON b.slot_id = s.slot_id
        JOIN examinations e ON s.examination_id = e.exam_id
        JOIN courses c ON e.course_id = c.course_id
        JOIN users u ON s.examiner_id = u.user_id
        JOIN examination_timelines t
            ON t.examination_id = s.examination_id
        WHERE b.student_id = ?
          AND b.status = 'Booked'
          AND date(s.slot_date) >= date(?)
        ORDER BY s.slot_date, s.start_time
        """,
        (student_id, today)
    ).fetchall()

    connection.close()

    return render_template(
        "student_dashboard.html",
        student=student,
        available_slots=available_slots,
        upcoming_bookings=upcoming_bookings,
        search_term=search_term,
        today=today,
        exam_type_filter=exam_type_filter,
        date_filter=date_filter
    )

# ==========================================
# STUDENT EXAMINATION SLOT BOOKING
# ==========================================

@app.route("/student/book-slot/<int:slot_id>", methods=["POST"])
@role_required("student")
def book_exam_slot(slot_id):

    student_id = session["user_id"]
    today = date.today().isoformat()

    connection = get_db_connection()

    try:
        # Lock the database for this booking transaction
        connection.execute("BEGIN IMMEDIATE")

        slot = connection.execute(
            """
            SELECT
                s.slot_id,
                s.examination_id,
                s.available_seats,
                s.status,
                s.slot_date,
                e.exam_name,
                e.status AS exam_status,
                c.status AS course_status,
                t.booking_start_date,
                t.booking_end_date,
                t.booking_open
            FROM exam_slots s
            JOIN examinations e ON s.examination_id = e.exam_id
            JOIN courses c ON e.course_id = c.course_id
            JOIN examination_timelines t
                ON t.examination_id = e.exam_id
            WHERE s.slot_id = ?
            """,
            (slot_id,)
        ).fetchone()

        if slot is None:
            connection.rollback()
            flash("Examination slot not found.", "error")
            return redirect(url_for("student_dashboard"))

        # Check examination and course status
        if slot["exam_status"] != "Active" or slot["course_status"] != "Active":
            connection.rollback()
            flash("This examination is not currently active.", "error")
            return redirect(url_for("student_dashboard"))

        # Check booking period
        if (
            slot["booking_open"] != 1
            or not slot["booking_start_date"]
            or not slot["booking_end_date"]
            or not (
                slot["booking_start_date"] <= today
                <= slot["booking_end_date"]
            )
        ):
            connection.rollback()
            flash("The booking period for this examination is closed.", "error")
            return redirect(url_for("student_dashboard"))

        # Do not allow booking past examination dates
        if slot["slot_date"] < today:
            connection.rollback()
            flash("This examination date has already passed.", "error")
            return redirect(url_for("student_dashboard"))

        # Check slot capacity
        if slot["available_seats"] <= 0 or slot["status"] != "Available":
            connection.rollback()
            flash("This examination slot is already full.", "error")
            return redirect(url_for("student_dashboard"))

        # Prevent duplicate active bookings for the same examination
        existing_booking = connection.execute(
            """
            SELECT b.booking_id
            FROM bookings b
            JOIN exam_slots existing_slot
                ON b.slot_id = existing_slot.slot_id
            WHERE b.student_id = ?
              AND existing_slot.examination_id = ?
              AND b.status = 'Booked'
            """,
            (student_id, slot["examination_id"])
        ).fetchone()

        if existing_booking:
            connection.rollback()
            flash(
                "You already have a booking for this examination.",
                "error"
            )
            return redirect(url_for("student_dashboard"))

        # Create booking
        connection.execute(
            """
            INSERT INTO bookings (student_id, slot_id, status)
            VALUES (?, ?, 'Booked')
            """,
            (student_id, slot_id)
        )

        # Reduce available seats
        remaining_seats = slot["available_seats"] - 1

        new_status = "Full" if remaining_seats == 0 else "Available"

        connection.execute(
            """
            UPDATE exam_slots
            SET available_seats = ?,
                status = ?
            WHERE slot_id = ?
            """,
            (remaining_seats, new_status, slot_id)
        )

        connection.commit()

        flash(
            f"Successfully booked your slot for {slot['exam_name']}!",
            "success"
        )

    except sqlite3.IntegrityError:
        connection.rollback()
        flash("Unable to create this booking. Please try again.", "error")

    except Exception:
        connection.rollback()
        app.logger.exception("Error while booking examination slot.")
        flash("Something went wrong while booking. Please try again.", "error")

    finally:
        connection.close()

    return redirect(url_for("student_dashboard"))


# ==========================================
# CANCEL STUDENT EXAMINATION BOOKING
# ==========================================

@app.route("/student/cancel-booking/<int:booking_id>", methods=["POST"])
@role_required("student")
def cancel_booking(booking_id):

    student_id = session["user_id"]
    today = date.today().isoformat()

    connection = get_db_connection()

    try:
        connection.execute("BEGIN IMMEDIATE")

        booking = connection.execute(
            """
            SELECT
                b.booking_id,
                b.status,
                s.slot_id,
                s.available_seats,
                s.maximum_student_capacity,
                t.booking_end_date
            FROM bookings b
            JOIN exam_slots s ON b.slot_id = s.slot_id
            JOIN examination_timelines t
                ON t.examination_id = s.examination_id
            WHERE b.booking_id = ?
              AND b.student_id = ?
            """,
            (booking_id, student_id)
        ).fetchone()

        if booking is None:
            connection.rollback()
            flash("Booking not found.", "error")
            return redirect(url_for("student_dashboard"))

        if booking["status"] != "Booked":
            connection.rollback()
            flash("This booking is already cancelled or completed.", "error")
            return redirect(url_for("student_dashboard"))

        if (
            not booking["booking_end_date"]
            or today > booking["booking_end_date"]
        ):
            connection.rollback()
            flash("The cancellation deadline has passed.", "error")
            return redirect(url_for("student_dashboard"))

        # Preserve the booking record and mark it as cancelled
        connection.execute(
            """
            UPDATE bookings
            SET status = 'Cancelled'
            WHERE booking_id = ? AND student_id = ?
            """,
            (booking_id, student_id)
        )

        # Restore the available seat
        restored_seats = min(
            booking["available_seats"] + 1,
            booking["maximum_student_capacity"]
        )

        connection.execute(
            """
            UPDATE exam_slots
            SET available_seats = ?,
                status = 'Available'
            WHERE slot_id = ?
            """,
            (restored_seats, booking["slot_id"])
        )

        connection.commit()
        flash("Your examination booking has been cancelled.", "success")

    except Exception:
        connection.rollback()
        app.logger.exception("Error while cancelling examination booking.")
        flash("Unable to cancel booking. Please try again.", "error")

    finally:
        connection.close()

    return redirect(url_for("student_dashboard"))


# ==========================================
# STUDENT BOOKING HISTORY AND RESULTS
# ==========================================

@app.route("/student/history")
@role_required("student")
def student_history():

    student_id = session["user_id"]
    connection = get_db_connection()

    history = connection.execute(
        """
        SELECT
            b.booking_id,
            b.booking_date,
            b.status,
            s.slot_date,
            s.start_time,
            s.end_time,
            e.exam_name,
            e.exam_type,
            c.course_code,
            u.name AS examiner_name,
            r.criterion_name,
            r.maximum_marks,
            es.marks_obtained,
            es.remarks,
            es.evaluated_at
        FROM bookings b
        JOIN exam_slots s ON b.slot_id = s.slot_id
        JOIN examinations e ON s.examination_id = e.exam_id
        JOIN courses c ON e.course_id = c.course_id
        JOIN users u ON s.examiner_id = u.user_id
        LEFT JOIN evaluation_scores es
            ON es.booking_id = b.booking_id
        LEFT JOIN exam_rubrics r
            ON r.rubric_id = es.rubric_id
        WHERE b.student_id = ?
        ORDER BY s.slot_date DESC, b.booking_id DESC, r.rubric_id
        """,
        (student_id,)
    ).fetchall()

    connection.close()

    return render_template(
        "student_history.html",
        history=history
    )


# ==========================================
# STUDENT PROFILE UPDATE
# ==========================================

@app.route("/student/profile", methods=["GET", "POST"])
@role_required("student")
def student_profile():

    student_id = session["user_id"]
    connection = get_db_connection()

    student = connection.execute(
        """
        SELECT user_id, name, email
        FROM users
        WHERE user_id = ? AND role = 'student'
        """,
        (student_id,)
    ).fetchone()

    if student is None:
        connection.close()
        flash("Student account not found.", "error")
        return redirect(url_for("logout"))

    if request.method == "POST":

        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()

        if not name or not email:
            connection.close()
            flash("Name and email are required.", "error")
            return redirect(url_for("student_profile"))

        try:
            connection.execute(
                """
                UPDATE users
                SET name = ?, email = ?
                WHERE user_id = ? AND role = 'student'
                """,
                (name, email, student_id)
            )

            connection.commit()

            # Update the name stored in the current session
            session["name"] = name

            connection.close()

            flash("Profile updated successfully!", "success")
            return redirect(url_for("student_profile"))

        except sqlite3.IntegrityError:
            connection.rollback()
            connection.close()
            flash("This email address is already registered.", "error")
            return redirect(url_for("student_profile"))

    connection.close()

    return render_template(
        "student_profile.html",
        student=student
    )

# ==========================================
# ADD COURSE
# ==========================================

@app.route("/admin/courses/add", methods=["GET", "POST"])
@role_required("admin")
def add_course():
    if request.method == "POST":
        course_code = request.form.get("course_code", "").strip().upper()
        course_name = request.form.get("course_name", "").strip()
        description = request.form.get("description", "").strip()

        if not course_code or not course_name:
            flash("Course code and course name are required.", "error")
            return redirect(url_for("add_course"))

        connection = get_db_connection()

        try:
            connection.execute(
                """
                INSERT INTO courses
                (course_code, course_name, description)
                VALUES (?, ?, ?)
                """,
                (course_code, course_name, description)
            )

            connection.commit()
            flash("Course added successfully!", "success")
            return redirect(url_for("courses"))

        except sqlite3.IntegrityError:
            flash("A course with this code already exists.", "error")
            return redirect(url_for("add_course"))

        finally:
            connection.close()

    return render_template("add_course.html")


# ==========================================
# EDIT COURSE
# ==========================================

@app.route("/admin/courses/edit/<int:course_id>", methods=["GET", "POST"])
@role_required("admin")
def edit_course(course_id):
    connection = get_db_connection()

    course = connection.execute(
        "SELECT * FROM courses WHERE course_id = ?",
        (course_id,)
    ).fetchone()

    if course is None:
        connection.close()
        flash("Course not found.", "error")
        return redirect(url_for("courses"))

    if request.method == "POST":
        course_code = request.form.get("course_code", "").strip().upper()
        course_name = request.form.get("course_name", "").strip()
        description = request.form.get("description", "").strip()
        status = request.form.get("status", "Active")

        if not course_code or not course_name:
            connection.close()
            flash("Course code and name are required.", "error")
            return redirect(url_for("edit_course", course_id=course_id))

        if status not in ["Active", "Inactive"]:
            connection.close()
            flash("Invalid course status.", "error")
            return redirect(url_for("edit_course", course_id=course_id))

        try:
            connection.execute(
                """
                UPDATE courses
                SET course_code = ?,
                    course_name = ?,
                    description = ?,
                    status = ?
                WHERE course_id = ?
                """,
                (course_code, course_name, description, status, course_id)
            )

            connection.commit()
            flash("Course updated successfully!", "success")
            return redirect(url_for("courses"))

        except sqlite3.IntegrityError:
            flash("This course code is already in use.", "error")
            return redirect(url_for("edit_course", course_id=course_id))

        finally:
            connection.close()

    connection.close()

    return render_template("edit_course.html", course=course)


# ==========================================
# DELETE COURSE
# ==========================================

@app.route("/admin/courses/delete/<int:course_id>", methods=["POST"])
@role_required("admin")
def delete_course(course_id):
    connection = get_db_connection()

    course = connection.execute(
        "SELECT course_id FROM courses WHERE course_id = ?",
        (course_id,)
    ).fetchone()

    if course is None:
        connection.close()
        flash("Course not found.", "error")
        return redirect(url_for("courses"))

    linked_examinations = connection.execute(
        """
        SELECT COUNT(*)
        FROM examinations
        WHERE course_id = ?
        """,
        (course_id,)
    ).fetchone()[0]

    if linked_examinations > 0:
        connection.close()
        flash(
            "Cannot delete this course because examinations are linked to it.",
            "error"
        )
        return redirect(url_for("courses"))

    connection.execute(
        "DELETE FROM courses WHERE course_id = ?",
        (course_id,)
    )

    connection.commit()
    connection.close()

    flash("Course deleted successfully!", "success")
    return redirect(url_for("courses"))


# ==========================================
# EXAMINATION MANAGEMENT
# ==========================================



# View all examinations with lifecycle status
@app.route("/admin/examinations")
@role_required("admin")
def examinations():
    today = date.today().isoformat()
    connection = get_db_connection()

    all_examinations = connection.execute(
        """
        SELECT
            e.*,
            c.course_code,
            c.course_name,
            t.slot_creation_start_date,
            t.slot_creation_end_date,
            t.booking_start_date,
            t.booking_end_date,
            t.slot_creation_open,
            t.booking_open,
            COUNT(DISTINCT s.slot_id) AS total_slots,
            COUNT(DISTINCT CASE
                WHEN b.status = 'Booked' THEN b.booking_id
            END) AS active_bookings,
            COUNT(DISTINCT CASE
                WHEN b.status = 'Completed' THEN b.booking_id
            END) AS completed_bookings,
            COUNT(DISTINCT b.booking_id) AS total_bookings
        FROM examinations e
        JOIN courses c ON e.course_id = c.course_id
        LEFT JOIN examination_timelines t
            ON e.exam_id = t.examination_id
        LEFT JOIN exam_slots s
            ON e.exam_id = s.examination_id
        LEFT JOIN bookings b
            ON s.slot_id = b.slot_id
        GROUP BY e.exam_id
        ORDER BY e.exam_id DESC
        """
    ).fetchall()

    # Fetch slot dates before closing the connection
    all_slots = connection.execute(
        """
        SELECT examination_id, slot_date
        FROM exam_slots
        """
    ).fetchall()

    connection.close()

    slots_by_exam = {}

    for slot in all_slots:
        slots_by_exam.setdefault(
            slot["examination_id"], []
        ).append(slot["slot_date"])

    examinations_with_status = []

    for row in all_examinations:
        exam = dict(row)

        if not exam["slot_creation_start_date"]:
            lifecycle_status = "Draft"

        elif (
            exam["booking_open"] == 1
            and exam["booking_start_date"] <= today
            and today <= exam["booking_end_date"]
        ):
            lifecycle_status = "Booking Open"

        elif (
            exam["slot_creation_open"] == 1
            and exam["slot_creation_start_date"] <= today
            and today <= exam["slot_creation_end_date"]
        ):
            lifecycle_status = "Slot Creation"

        elif (
            slots_by_exam.get(exam["exam_id"])
            and all(
                slot_date < today
                for slot_date in slots_by_exam[exam["exam_id"]]
            )
            and exam["active_bookings"] == 0
            and (
                exam["completed_bookings"] > 0
                or exam["total_bookings"] == 0
            )
        ):
            lifecycle_status = "Completed"

        else:
            lifecycle_status = "Closed"

        exam["lifecycle_status"] = lifecycle_status
        examinations_with_status.append(exam)

    return render_template(
        "examinations.html",
        examinations=examinations_with_status
    )

# Add a new examination
@app.route("/admin/examinations/add", methods=["GET", "POST"])
@role_required("admin")
def add_examination():
    connection = get_db_connection()

    available_courses = connection.execute(
        "SELECT * FROM courses WHERE status = 'Active' ORDER BY course_code"
    ).fetchall()

    if request.method == "POST":
        course_id = request.form.get("course_id")
        exam_name = request.form.get("exam_name", "").strip()
        exam_type = request.form.get("exam_type", "").strip()
        description = request.form.get("description", "").strip()

        if not course_id or not exam_name or not exam_type:
            connection.close()
            flash("Please fill in all required fields.", "error")
            return redirect(url_for("add_examination"))

        selected_course = connection.execute(
            "SELECT course_id FROM courses WHERE course_id = ? AND status = 'Active'",
            (course_id,)
        ).fetchone()

        if selected_course is None:
            connection.close()
            flash("Please select a valid active course.", "error")
            return redirect(url_for("add_examination"))

        connection.execute(
            """
            INSERT INTO examinations
            (course_id, exam_name, exam_type, description)
            VALUES (?, ?, ?, ?)
            """,
            (course_id, exam_name, exam_type, description)
        )

        connection.commit()
        connection.close()

        flash("Examination added successfully!", "success")
        return redirect(url_for("examinations"))

    connection.close()

    return render_template(
        "add_examination.html",
        courses=available_courses
    )


# Edit an examination
@app.route("/admin/examinations/edit/<int:exam_id>", methods=["GET", "POST"])
@role_required("admin")
def edit_examination(exam_id):
    connection = get_db_connection()

    examination = connection.execute(
        "SELECT * FROM examinations WHERE exam_id = ?",
        (exam_id,)
    ).fetchone()

    if examination is None:
        connection.close()
        flash("Examination not found.", "error")
        return redirect(url_for("examinations"))

    available_courses = connection.execute(
        "SELECT * FROM courses WHERE status = 'Active' ORDER BY course_code"
    ).fetchall()

    if request.method == "POST":
        course_id = request.form.get("course_id")
        exam_name = request.form.get("exam_name", "").strip()
        exam_type = request.form.get("exam_type", "").strip()
        description = request.form.get("description", "").strip()
        status = request.form.get("status", "Active")

        if not course_id or not exam_name or not exam_type:
            connection.close()
            flash("Please fill in all required fields.", "error")
            return redirect(url_for("edit_examination", exam_id=exam_id))

        if status not in ["Active", "Inactive"]:
            connection.close()
            flash("Invalid examination status.", "error")
            return redirect(url_for("edit_examination", exam_id=exam_id))

        selected_course = connection.execute(
            "SELECT course_id FROM courses WHERE course_id = ?",
            (course_id,)
        ).fetchone()

        if selected_course is None:
            connection.close()
            flash("Please select a valid course.", "error")
            return redirect(url_for("edit_examination", exam_id=exam_id))

        connection.execute(
            """
            UPDATE examinations
            SET course_id = ?,
                exam_name = ?,
                exam_type = ?,
                description = ?,
                status = ?
            WHERE exam_id = ?
            """,
            (course_id, exam_name, exam_type, description, status, exam_id)
        )

        connection.commit()
        connection.close()

        flash("Examination updated successfully!", "success")
        return redirect(url_for("examinations"))

    connection.close()

    return render_template(
        "edit_examination.html",
        examination=examination,
        courses=available_courses
    )


# Delete an examination
@app.route("/admin/examinations/delete/<int:exam_id>", methods=["POST"])
@role_required("admin")
def delete_examination(exam_id):
    connection = get_db_connection()

    examination = connection.execute(
        "SELECT exam_id FROM examinations WHERE exam_id = ?",
        (exam_id,)
    ).fetchone()

    if examination is None:
        connection.close()
        flash("Examination not found.", "error")
        return redirect(url_for("examinations"))

    # Protect examinations that already have slots or bookings
    linked_slots = connection.execute(
        """
        SELECT COUNT(*)
        FROM exam_slots
        WHERE examination_id = ?
        """,
        (exam_id,)
    ).fetchone()[0]

    if linked_slots > 0:
        connection.close()
        flash(
            "Cannot delete this examination because examination slots are linked to it.",
            "error"
        )
        return redirect(url_for("examinations"))

    connection.execute(
        "DELETE FROM examinations WHERE exam_id = ?",
        (exam_id,)
    )

    connection.commit()
    connection.close()

    flash("Examination deleted successfully!", "success")
    return redirect(url_for("examinations"))


# ==========================================
# EXAMINATION RUBRIC MANAGEMENT
# ==========================================

# View rubrics for an examination
@app.route("/admin/examinations/<int:exam_id>/rubrics")
@role_required("admin")
def rubrics(exam_id):
    connection = get_db_connection()

    examination = connection.execute(
        "SELECT * FROM examinations WHERE exam_id = ?",
        (exam_id,)
    ).fetchone()

    if examination is None:
        connection.close()
        flash("Examination not found.", "error")
        return redirect(url_for("examinations"))

    all_rubrics = connection.execute(
        """
        SELECT * FROM exam_rubrics
        WHERE examination_id = ?
        ORDER BY rubric_id
        """,
        (exam_id,)
    ).fetchall()

    connection.close()

    return render_template(
        "rubrics.html",
        examination=examination,
        rubrics=all_rubrics
    )


# Add a rubric
@app.route(
    "/admin/examinations/<int:exam_id>/rubrics/add",
    methods=["GET", "POST"]
)
@role_required("admin")
def add_rubric(exam_id):
    connection = get_db_connection()

    examination = connection.execute(
        "SELECT * FROM examinations WHERE exam_id = ?",
        (exam_id,)
    ).fetchone()

    if examination is None:
        connection.close()
        flash("Examination not found.", "error")
        return redirect(url_for("examinations"))

    if request.method == "POST":
        criterion_name = request.form.get(
            "criterion_name", ""
        ).strip()

        description = request.form.get(
            "description", ""
        ).strip()

        try:
            maximum_marks = float(request.form.get("maximum_marks", ""))
            weightage = float(request.form.get("weightage", ""))
        except ValueError:
            connection.close()
            flash("Enter valid numerical values.", "error")
            return redirect(url_for("add_rubric", exam_id=exam_id))

        if (
            not criterion_name
            or maximum_marks <= 0
            or weightage <= 0
            or weightage > 100
        ):
            connection.close()
            flash(
                "Enter a criterion, positive maximum marks, and weightage between 0 and 100.",
                "error"
            )
            return redirect(url_for("add_rubric", exam_id=exam_id))

        connection.execute(
            """
            INSERT INTO exam_rubrics
            (examination_id, criterion_name, maximum_marks,
             weightage, description)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                exam_id,
                criterion_name,
                maximum_marks,
                weightage,
                description
            )
        )

        connection.commit()
        connection.close()

        flash("Rubric added successfully!", "success")
        return redirect(url_for("rubrics", exam_id=exam_id))

    connection.close()

    return render_template(
        "add_rubric.html",
        examination=examination
    )


# Edit a rubric
@app.route(
    "/admin/rubrics/edit/<int:rubric_id>",
    methods=["GET", "POST"]
)
@role_required("admin")
def edit_rubric(rubric_id):
    connection = get_db_connection()

    rubric = connection.execute(
        "SELECT * FROM exam_rubrics WHERE rubric_id = ?",
        (rubric_id,)
    ).fetchone()

    if rubric is None:
        connection.close()
        flash("Rubric not found.", "error")
        return redirect(url_for("examinations"))

    if request.method == "POST":
        criterion_name = request.form.get(
            "criterion_name", ""
        ).strip()

        description = request.form.get(
            "description", ""
        ).strip()

        try:
            maximum_marks = float(request.form.get("maximum_marks", ""))
            weightage = float(request.form.get("weightage", ""))
        except ValueError:
            connection.close()
            flash("Enter valid numerical values.", "error")
            return redirect(url_for("edit_rubric", rubric_id=rubric_id))

        if (
            not criterion_name
            or maximum_marks <= 0
            or weightage <= 0
            or weightage > 100
        ):
            connection.close()
            flash("Invalid rubric details.", "error")
            return redirect(url_for("edit_rubric", rubric_id=rubric_id))

        connection.execute(
            """
            UPDATE exam_rubrics
            SET criterion_name = ?,
                maximum_marks = ?,
                weightage = ?,
                description = ?
            WHERE rubric_id = ?
            """,
            (
                criterion_name,
                maximum_marks,
                weightage,
                description,
                rubric_id
            )
        )

        connection.commit()
        exam_id = rubric["examination_id"]
        connection.close()

        flash("Rubric updated successfully!", "success")
        return redirect(url_for("rubrics", exam_id=exam_id))

    connection.close()

    return render_template("edit_rubric.html", rubric=rubric)


# Delete a rubric
@app.route(
    "/admin/rubrics/delete/<int:rubric_id>",
    methods=["POST"]
)
@role_required("admin")
def delete_rubric(rubric_id):
    connection = get_db_connection()

    rubric = connection.execute(
        "SELECT * FROM exam_rubrics WHERE rubric_id = ?",
        (rubric_id,)
    ).fetchone()

    if rubric is None:
        connection.close()
        flash("Rubric not found.", "error")
        return redirect(url_for("examinations"))

    exam_id = rubric["examination_id"]

    connection.execute(
        "DELETE FROM exam_rubrics WHERE rubric_id = ?",
        (rubric_id,)
    )

    connection.commit()
    connection.close()

    flash("Rubric deleted successfully!", "success")
    return redirect(url_for("rubrics", exam_id=exam_id))


# ==========================================
# EXAMINATION TIMELINE MANAGEMENT
# ==========================================

# View timelines for all examinations
@app.route("/admin/timelines")
@role_required("admin")
def examination_timelines():

    connection = get_db_connection()

    all_examinations = connection.execute(
        """
        SELECT
            examinations.exam_id,
            examinations.exam_name,
            courses.course_code,
            examination_timelines.timeline_id,
            examination_timelines.slot_creation_start_date,
            examination_timelines.slot_creation_end_date,
            examination_timelines.booking_start_date,
            examination_timelines.booking_end_date,
            examination_timelines.slot_creation_open,
            examination_timelines.booking_open
        FROM examinations
        JOIN courses
            ON examinations.course_id = courses.course_id
        LEFT JOIN examination_timelines
            ON examinations.exam_id =
               examination_timelines.examination_id
        ORDER BY examinations.exam_id DESC
        """
    ).fetchall()

    connection.close()

    return render_template(
        "examination_timelines.html",
        examinations=all_examinations
    )


# Configure or update a timeline
@app.route(
    "/admin/timelines/<int:exam_id>",
    methods=["GET", "POST"]
)
@role_required("admin")
def configure_timeline(exam_id):

    connection = get_db_connection()

    examination = connection.execute(
        """
        SELECT * FROM examinations
        WHERE exam_id = ?
        """,
        (exam_id,)
    ).fetchone()

    if examination is None:
        connection.close()
        flash("Examination not found.", "error")
        return redirect(url_for("examination_timelines"))

    timeline = connection.execute(
        """
        SELECT * FROM examination_timelines
        WHERE examination_id = ?
        """,
        (exam_id,)
    ).fetchone()

    if request.method == "POST":

        slot_start = request.form.get("slot_creation_start_date")
        slot_end = request.form.get("slot_creation_end_date")
        booking_start = request.form.get("booking_start_date")
        booking_end = request.form.get("booking_end_date")

        if not all([slot_start, slot_end, booking_start, booking_end]):
            connection.close()
            flash("Please fill in all timeline dates.", "error")
            return redirect(
                url_for("configure_timeline", exam_id=exam_id)
            )

        if slot_start > slot_end or booking_start > booking_end:
            connection.close()
            flash("End dates must be on or after start dates.", "error")
            return redirect(
                url_for("configure_timeline", exam_id=exam_id)
            )

        if timeline is None:
            connection.execute(
                """
                INSERT INTO examination_timelines (
                    examination_id,
                    slot_creation_start_date,
                    slot_creation_end_date,
                    booking_start_date,
                    booking_end_date
                )
                VALUES (?, ?, ?, ?, ?)
                """,
                (exam_id, slot_start, slot_end, booking_start, booking_end)
            )
        else:
            connection.execute(
                """
                UPDATE examination_timelines
                SET slot_creation_start_date = ?,
                    slot_creation_end_date = ?,
                    booking_start_date = ?,
                    booking_end_date = ?
                WHERE examination_id = ?
                """,
                (slot_start, slot_end, booking_start, booking_end, exam_id)
            )

        connection.commit()
        connection.close()

        flash("Examination timeline saved successfully!", "success")
        return redirect(url_for("examination_timelines"))

    connection.close()

    return render_template(
        "configure_timeline.html",
        examination=examination,
        timeline=timeline
    )


# ==========================================
# OPEN / CLOSE TIMELINE ACTIVITIES
# ==========================================

@app.route(
    "/admin/timelines/<int:exam_id>/<action>",
    methods=["POST"]
)
@role_required("admin")
def toggle_timeline(exam_id, action):

    if action not in ["slot_creation", "booking"]:
        flash("Invalid timeline action.", "error")
        return redirect(url_for("examination_timelines"))

    connection = get_db_connection()

    timeline = connection.execute(
        """
        SELECT * FROM examination_timelines
        WHERE examination_id = ?
        """,
        (exam_id,)
    ).fetchone()

    if timeline is None:
        connection.close()
        flash("Please configure the timeline dates first.", "error")
        return redirect(url_for("examination_timelines"))

    if action == "slot_creation":
        column = "slot_creation_open"
        start_date = timeline["slot_creation_start_date"]
        end_date = timeline["slot_creation_end_date"]
        activity = "Examiner slot creation"
    else:
        column = "booking_open"
        start_date = timeline["booking_start_date"]
        end_date = timeline["booking_end_date"]
        activity = "Student booking"

    if not start_date or not end_date:
        connection.close()
        flash("Please configure the dates first.", "error")
        return redirect(url_for("examination_timelines"))

    new_status = 0 if timeline[column] else 1

    connection.execute(
        f"""
        UPDATE examination_timelines
        SET {column} = ?
        WHERE examination_id = ?
        """,
        (new_status, exam_id)
    )

    connection.commit()
    connection.close()

    status_message = "opened" if new_status else "closed"

    flash(
        f"{activity} {status_message} successfully.",
        "success"
    )

    return redirect(url_for("examination_timelines"))


# ==========================================
# ADMIN RECORDS, SLOTS AND BOOKINGS
# ==========================================

# View and search all records
@app.route("/admin/records")
@role_required("admin")
def admin_records():

    search = request.args.get("q", "").strip()
    pattern = f"%{search}%"

    connection = get_db_connection()

    courses = connection.execute(
        """
        SELECT * FROM courses
        WHERE course_code LIKE ? OR course_name LIKE ?
        OR CAST(course_id AS TEXT) LIKE ?
        ORDER BY course_id DESC
        """, (pattern, pattern, pattern)
    ).fetchall()

    exams = connection.execute(
        """
        SELECT e.*, c.course_code
        FROM examinations e
        JOIN courses c ON e.course_id = c.course_id
        WHERE e.exam_name LIKE ? OR c.course_code LIKE ?
        OR CAST(e.exam_id AS TEXT) LIKE ?
        ORDER BY e.exam_id DESC
        """, (pattern, pattern, pattern)
    ).fetchall()

    students = connection.execute(
        """
        SELECT * FROM users
        WHERE role = 'student'
        AND (name LIKE ? OR email LIKE ?
        OR CAST(user_id AS TEXT) LIKE ?)
        ORDER BY user_id DESC
        """, (pattern, pattern, pattern)
    ).fetchall()

    examiners = connection.execute(
        """
        SELECT u.user_id, u.name, u.email,
               ep.department, ep.status
        FROM users u
        JOIN examiner_profiles ep ON u.user_id = ep.examiner_id
        WHERE u.name LIKE ? OR u.email LIKE ?
        OR CAST(u.user_id AS TEXT) LIKE ?
        ORDER BY u.user_id DESC
        """, (pattern, pattern, pattern)
    ).fetchall()

    connection.close()

    return render_template(
        "admin_records.html",
        courses=courses,
        exams=exams,
        students=students,
        examiners=examiners,
        search=search
    )


# View all examination slots
@app.route("/admin/slots")
@role_required("admin")
def admin_slots():

    connection = get_db_connection()

    slots = connection.execute(
        """
        SELECT
            s.*,
            e.exam_name,
            c.course_code,
            u.name AS examiner_name
        FROM exam_slots s
        JOIN examinations e ON s.examination_id = e.exam_id
        JOIN courses c ON e.course_id = c.course_id
        JOIN users u ON s.examiner_id = u.user_id
        ORDER BY s.slot_date, s.start_time
        """
    ).fetchall()

    connection.close()

    return render_template("admin_slots.html", slots=slots)



# View and search all bookings
@app.route("/admin/bookings")
@role_required("admin")
def admin_bookings():

    connection = get_db_connection()

    # Get search input
    search = request.args.get("q", "").strip()
    search_value = f"%{search}%"

    bookings = connection.execute(
        """
        SELECT
            b.booking_id,
            b.booking_date,
            b.status AS booking_status,
            student.name AS student_name,
            student.user_id AS student_id,
            s.slot_id,
            s.examination_id,
            s.slot_date,
            s.start_time,
            s.end_time,
            s.available_seats,
            e.exam_name,
            c.course_code,
            examiner.name AS examiner_name,
            examiner.user_id AS examiner_id
        FROM bookings b
        JOIN users student ON b.student_id = student.user_id
        JOIN exam_slots s ON b.slot_id = s.slot_id
        JOIN examinations e ON s.examination_id = e.exam_id
        JOIN courses c ON e.course_id = c.course_id
        JOIN users examiner ON s.examiner_id = examiner.user_id
        WHERE
            student.name LIKE ?
            OR CAST(student.user_id AS TEXT) LIKE ?
            OR CAST(b.booking_id AS TEXT) LIKE ?
        ORDER BY b.booking_id DESC
        """,
        (search_value, search_value, search_value)
    ).fetchall()

    examiners = connection.execute(
        """
        SELECT u.user_id, u.name
        FROM users u
        JOIN examiner_profiles ep ON u.user_id = ep.examiner_id
        WHERE ep.status = 'Approved'
        ORDER BY u.name
        """
    ).fetchall()

    available_slots = connection.execute(
        """
        SELECT s.*, e.exam_name
        FROM exam_slots s
        JOIN examinations e ON s.examination_id = e.exam_id
        WHERE s.available_seats > 0
          AND s.status = 'Available'
        ORDER BY s.slot_date, s.start_time
        """
    ).fetchall()

    connection.close()

    return render_template(
        "admin_bookings.html",
        bookings=bookings,
        examiners=examiners,
        available_slots=available_slots,
        search=search
    )


# Reschedule a booking
@app.route(
    "/admin/bookings/reschedule/<int:booking_id>",
    methods=["POST"]
)
@role_required("admin")
def reschedule_booking(booking_id):

    new_slot_id = request.form.get("new_slot_id")

    if not new_slot_id:
        flash("Please select a new slot.", "error")
        return redirect(url_for("admin_bookings"))

    connection = get_db_connection()

    booking = connection.execute(
        "SELECT * FROM bookings WHERE booking_id = ?",
        (booking_id,)
    ).fetchone()

    new_slot = connection.execute(
        "SELECT * FROM exam_slots WHERE slot_id = ?",
        (new_slot_id,)
    ).fetchone()

    if booking is None or new_slot is None:
        connection.close()
        flash("Booking or selected slot not found.", "error")
        return redirect(url_for("admin_bookings"))

    old_slot = connection.execute(
        "SELECT * FROM exam_slots WHERE slot_id = ?",
        (booking["slot_id"],)
    ).fetchone()

    if booking["status"] != "Booked":
        connection.close()
        flash("Only booked examinations can be rescheduled.", "error")
        return redirect(url_for("admin_bookings"))

    if old_slot["examination_id"] != new_slot["examination_id"]:
        connection.close()
        flash("A booking can only be moved to a slot for the same examination.", "error")
        return redirect(url_for("admin_bookings"))

    if new_slot["slot_id"] == old_slot["slot_id"]:
        connection.close()
        flash("This is already the assigned slot.", "error")
        return redirect(url_for("admin_bookings"))

    if new_slot["available_seats"] <= 0:
        connection.close()
        flash("The selected slot has no available seats.", "error")
        return redirect(url_for("admin_bookings"))

    if new_slot["status"] != "Available":
        connection.close()
        flash("The selected slot is not available.", "error")
        return redirect(url_for("admin_bookings"))

    connection.execute(
        "UPDATE exam_slots SET available_seats = available_seats + 1 WHERE slot_id = ?",
        (old_slot["slot_id"],)
    )

    connection.execute(
        "UPDATE exam_slots SET available_seats = available_seats - 1 WHERE slot_id = ?",
        (new_slot["slot_id"],)
    )

    connection.execute(
        "UPDATE bookings SET slot_id = ? WHERE booking_id = ?",
        (new_slot_id, booking_id)
    )

    connection.commit()
    connection.close()

    flash("Booking rescheduled successfully.", "success")
    return redirect(url_for("admin_bookings"))


# Change the examiner assigned to a booking's slot
@app.route(
    "/admin/bookings/change-examiner/<int:booking_id>",
    methods=["POST"]
)
@role_required("admin")
def change_booking_examiner(booking_id):

    examiner_id = request.form.get("examiner_id")

    connection = get_db_connection()

    booking = connection.execute(
        "SELECT * FROM bookings WHERE booking_id = ?",
        (booking_id,)
    ).fetchone()

    examiner = connection.execute(
        """
        SELECT u.user_id
        FROM users u
        JOIN examiner_profiles ep ON u.user_id = ep.examiner_id
        WHERE u.user_id = ? AND ep.status = 'Approved'
        """,
        (examiner_id,)
    ).fetchone()

    if booking is None or examiner is None:
        connection.close()
        flash("Invalid booking or examiner.", "error")
        return redirect(url_for("admin_bookings"))

    if booking["status"] != "Booked":
        connection.close()
        flash("Only active bookings can have their examiner changed.", "error")
        return redirect(url_for("admin_bookings"))

    connection.execute(
        """
        UPDATE exam_slots
        SET examiner_id = ?
        WHERE slot_id = ?
        """,
        (examiner_id, booking["slot_id"])
    )

    connection.commit()
    connection.close()

    flash("Assigned examiner changed successfully.", "success")
    return redirect(url_for("admin_bookings"))

# ==========================================
# EXAMINER SLOT MANAGEMENT
# ==========================================

# View examiner's own slots
@app.route("/examiner/slots")
@role_required("examiner")
def examiner_slots():

    examiner_id = session["user_id"]
    connection = get_db_connection()

    slots = connection.execute(
        """
        SELECT
            s.*,
            e.exam_name,
            c.course_code
        FROM exam_slots s
        JOIN examinations e ON s.examination_id = e.exam_id
        JOIN courses c ON e.course_id = c.course_id
        WHERE s.examiner_id = ?
        ORDER BY s.slot_date, s.start_time
        """,
        (examiner_id,)
    ).fetchall()

    connection.close()

    return render_template("examiner_slots.html", slots=slots)


# Create an examination slot
@app.route("/examiner/slots/add", methods=["GET", "POST"])
@role_required("examiner")
def create_exam_slot():

    examiner_id = session["user_id"]
    connection = get_db_connection()

    today = date.today().isoformat()

    eligible_examinations = connection.execute(
        """
        SELECT
            e.exam_id,
            e.exam_name,
            c.course_code
        FROM examinations e
        JOIN courses c ON e.course_id = c.course_id
        JOIN examination_timelines t
            ON e.exam_id = t.examination_id
        WHERE e.status = 'Active'
          AND t.slot_creation_open = 1
          AND date(?) BETWEEN date(t.slot_creation_start_date)
                          AND date(t.slot_creation_end_date)
        ORDER BY e.exam_name
        """,
        (today,)
    ).fetchall()

    if request.method == "POST":

        examination_id = request.form.get("examination_id")
        slot_date = request.form.get("slot_date")
        start_time = request.form.get("start_time")
        end_time = request.form.get("end_time")
        capacity_input = request.form.get("maximum_student_capacity")

        try:
            capacity = int(capacity_input)
        except (ValueError, TypeError):
            connection.close()
            flash("Enter a valid student capacity.", "error")
            return redirect(url_for("create_exam_slot"))

        examination = connection.execute(
            """
            SELECT e.exam_id
            FROM examinations e
            JOIN examination_timelines t
                ON e.exam_id = t.examination_id
            WHERE e.exam_id = ?
              AND e.status = 'Active'
              AND t.slot_creation_open = 1
              AND date(?) BETWEEN date(t.slot_creation_start_date)
                              AND date(t.slot_creation_end_date)
            """,
            (examination_id, today)
        ).fetchone()

        if examination is None:
            connection.close()
            flash("This examination is not currently open for slot creation.", "error")
            return redirect(url_for("create_exam_slot"))

        if not slot_date or not start_time or not end_time:
            connection.close()
            flash("Please fill in all slot details.", "error")
            return redirect(url_for("create_exam_slot"))

        if start_time >= end_time:
            connection.close()
            flash("End time must be later than start time.", "error")
            return redirect(url_for("create_exam_slot"))

        if slot_date < today:
            connection.close()
            flash("You cannot create a slot in the past.", "error")
            return redirect(url_for("create_exam_slot"))

        if capacity <= 0:
            connection.close()
            flash("Capacity must be greater than zero.", "error")
            return redirect(url_for("create_exam_slot"))

        connection.execute(
            """
            INSERT INTO exam_slots (
                examination_id,
                examiner_id,
                slot_date,
                start_time,
                end_time,
                maximum_student_capacity,
                available_seats,
                status
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, 'Available')
            """,
            (
                examination_id,
                examiner_id,
                slot_date,
                start_time,
                end_time,
                capacity,
                capacity
            )
        )

        connection.commit()
        connection.close()

        flash("Examination slot created successfully!", "success")
        return redirect(url_for("examiner_slots"))

    connection.close()

    return render_template(
        "create_exam_slot.html",
        examinations=eligible_examinations
    )


# Edit an examiner's own slot
@app.route(
    "/examiner/slots/edit/<int:slot_id>",
    methods=["GET", "POST"]
)

@role_required("examiner")
def edit_exam_slot(slot_id):

    examiner_id = session["user_id"]
    connection = get_db_connection()

    slot = connection.execute(
        """
        SELECT *
        FROM exam_slots
        WHERE slot_id = ? AND examiner_id = ?
        """,
        (slot_id, examiner_id)
    ).fetchone()

    if slot is None:
        connection.close()
        flash("Slot not found or not assigned to you.", "error")
        return redirect(url_for("examiner_slots"))

    timeline = connection.execute(
        """
        SELECT *
        FROM examination_timelines
        WHERE examination_id = ?
        """,
        (slot["examination_id"],)
    ).fetchone()

    today = date.today().isoformat()

    if (
        timeline is None
        or timeline["booking_open"] == 1
        or today >= timeline["booking_start_date"]
    ):
        connection.close()
        flash(
            "Slots cannot be edited once student booking starts.",
            "error"
        )
        return redirect(url_for("examiner_slots"))

    if request.method == "POST":

        slot_date = request.form.get("slot_date")
        start_time = request.form.get("start_time")
        end_time = request.form.get("end_time")

        try:
            capacity = int(
                request.form.get("maximum_student_capacity", "")
            )
        except (ValueError, TypeError):
            connection.close()
            flash("Enter a valid capacity.", "error")
            return redirect(url_for("edit_exam_slot", slot_id=slot_id))

        booked_students = (
            slot["maximum_student_capacity"] - slot["available_seats"]
        )

        if (
            not slot_date
            or not start_time
            or not end_time
            or start_time >= end_time
            or capacity <= 0
            or capacity < booked_students
            or slot_date < today
        ):
            connection.close()
            flash(
                "Invalid slot details or capacity is below existing bookings.",
                "error"
            )
            return redirect(url_for("edit_exam_slot", slot_id=slot_id))

        connection.execute(
            """
            UPDATE exam_slots
            SET slot_date = ?,
                start_time = ?,
                end_time = ?,
                maximum_student_capacity = ?,
                available_seats = ?
            WHERE slot_id = ? AND examiner_id = ?
            """,
            (
                slot_date,
                start_time,
                end_time,
                capacity,
                capacity - booked_students,
                slot_id,
                examiner_id
            )
        )

        connection.commit()
        connection.close()

        flash("Examination slot updated successfully!", "success")
        return redirect(url_for("examiner_slots"))

    connection.close()

    return render_template("edit_exam_slot.html", slot=slot)

# Delete an examiner's own slot
@app.route(
    "/examiner/slots/delete/<int:slot_id>",
    methods=["POST"]
)

@role_required("examiner")
def delete_exam_slot(slot_id):

    examiner_id = session["user_id"]
    connection = get_db_connection()

    slot = connection.execute(
        """
        SELECT *
        FROM exam_slots
        WHERE slot_id = ? AND examiner_id = ?
        """,
        (slot_id, examiner_id)
    ).fetchone()

    if slot is None:
        connection.close()
        flash("Slot not found or not assigned to you.", "error")
        return redirect(url_for("examiner_slots"))

    timeline = connection.execute(
        """
        SELECT *
        FROM examination_timelines
        WHERE examination_id = ?
        """,
        (slot["examination_id"],)
    ).fetchone()

    booking_count = connection.execute(
        """
        SELECT COUNT(*)
        FROM bookings
        WHERE slot_id = ?
        """,
        (slot_id,)
    ).fetchone()[0]

    today = date.today().isoformat()

    if (
        timeline is None
        or timeline["booking_open"] == 1
        or today >= timeline["booking_start_date"]
        or booking_count > 0
    ):
        connection.close()
        flash(
            "This slot cannot be deleted because booking has started "
            "or students are booked.",
            "error"
        )
        return redirect(url_for("examiner_slots"))

    connection.execute(
        """
        DELETE FROM exam_slots
        WHERE slot_id = ? AND examiner_id = ?
        """,
        (slot_id, examiner_id)
    )

    connection.commit()
    connection.close()

    flash("Examination slot deleted successfully!", "success")
    return redirect(url_for("examiner_slots"))



# ==========================================
# VIEW STUDENTS BOOKED INTO EXAMINER SLOTS
# ==========================================

@app.route("/examiner/slots/<int:slot_id>/students")
@role_required("examiner")
def examiner_slot_students(slot_id):

    examiner_id = session["user_id"]
    connection = get_db_connection()

    slot = connection.execute(
        """
        SELECT s.*, e.exam_name, c.course_code
        FROM exam_slots s
        JOIN examinations e ON s.examination_id = e.exam_id
        JOIN courses c ON e.course_id = c.course_id
        WHERE s.slot_id = ? AND s.examiner_id = ?
        """,
        (slot_id, examiner_id)
    ).fetchone()

    if slot is None:
        connection.close()
        flash("Slot not found or not assigned to you.", "error")
        return redirect(url_for("examiner_slots"))

    students = connection.execute(
        """
        SELECT
            b.booking_id,
            b.booking_date,
            b.status,
            u.user_id AS student_id,
            u.name AS student_name,
            u.email AS student_email,

            (
                SELECT COUNT(DISTINCT es.rubric_id)
                FROM evaluation_scores es
                WHERE es.booking_id = b.booking_id
            ) AS evaluated_rubrics,

            (
                SELECT COUNT(*)
                FROM exam_rubrics r
                WHERE r.examination_id = s.examination_id
            ) AS total_rubrics

        FROM bookings b
        JOIN users u ON b.student_id = u.user_id
        JOIN exam_slots s ON b.slot_id = s.slot_id
        WHERE b.slot_id = ?
        ORDER BY b.booking_id
        """,
        (slot_id,)
    ).fetchall()

    connection.close()

    return render_template(
        "examiner_slot_students.html",
        slot=slot,
        students=students
    )
# ==========================================
# STUDENT EVALUATION
# ==========================================

@app.route(
    "/examiner/bookings/<int:booking_id>/evaluate",
    methods=["GET", "POST"]
)
@role_required("examiner")
def evaluate_student(booking_id):

    examiner_id = session["user_id"]
    connection = get_db_connection()

    # Verify that this booking belongs to a slot assigned to this examiner
    booking = connection.execute(
        """
        SELECT
            b.booking_id,
            b.status,
            u.name AS student_name,
            u.user_id AS student_id,
            s.slot_id,
            s.examination_id,
            s.slot_date,
            e.exam_name
        FROM bookings b
        JOIN users u ON b.student_id = u.user_id
        JOIN exam_slots s ON b.slot_id = s.slot_id
        JOIN examinations e ON s.examination_id = e.exam_id
        WHERE b.booking_id = ?
          AND s.examiner_id = ?
        """,
        (booking_id, examiner_id)
    ).fetchone()

    if booking is None:
        connection.close()
        flash("Booking not found or not assigned to you.", "error")
        return redirect(url_for("examiner_dashboard"))

    if booking["status"] != "Booked":
        connection.close()
        flash("This booking is not available for evaluation.", "error")
        return redirect(
            url_for("examiner_slot_students", slot_id=booking["slot_id"])
        )

    # Get examination rubrics
    rubrics = connection.execute(
        """
        SELECT *
        FROM exam_rubrics
        WHERE examination_id = ?
        ORDER BY rubric_id
        """,
        (booking["examination_id"],)
    ).fetchall()

    if not rubrics:
        connection.close()
        flash("No rubrics have been created for this examination.", "error")
        return redirect(
            url_for("examiner_slot_students", slot_id=booking["slot_id"])
        )

    if request.method == "POST":

        for rubric in rubrics:

            marks_input = request.form.get(
                f"marks_{rubric['rubric_id']}", ""
            ).strip()

            remarks = request.form.get(
                f"remarks_{rubric['rubric_id']}", ""
            ).strip()

            try:
                marks = float(marks_input)
            except ValueError:
                connection.close()
                flash("Please enter valid marks for every criterion.", "error")
                return redirect(
                    url_for("evaluate_student", booking_id=booking_id)
                )

            if marks < 0 or marks > rubric["maximum_marks"]:
                connection.close()
                flash(
                    f"Marks for {rubric['criterion_name']} must be between 0 and {rubric['maximum_marks']}.",
                    "error"
                )
                return redirect(
                    url_for("evaluate_student", booking_id=booking_id)
                )

            connection.execute(
                """
                INSERT INTO evaluation_scores
                    (booking_id, rubric_id, marks_obtained, remarks)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(booking_id, rubric_id)
                DO UPDATE SET
                    marks_obtained = excluded.marks_obtained,
                    remarks = excluded.remarks,
                    evaluated_at = CURRENT_TIMESTAMP
                """,
                (booking_id, rubric["rubric_id"], marks, remarks)
            )

                # Mark the booking as completed after all rubric evaluations
        connection.execute(
            """
            UPDATE bookings
            SET status = 'Completed'
            WHERE booking_id = ?
            """,
            (booking_id,)
        )

        connection.commit()
        connection.close()

        flash(
            "Student evaluation saved successfully! "
            "Booking marked as Completed.",
            "success"
        )
        return redirect(
            url_for("examiner_slot_students", slot_id=booking["slot_id"])
        )

    # Retrieve previously saved evaluation scores
    existing_scores = connection.execute(
        """
        SELECT *
        FROM evaluation_scores
        WHERE booking_id = ?
        """,
        (booking_id,)
    ).fetchall()

    scores = {
        score["rubric_id"]: score
        for score in existing_scores
    }

    connection.close()

    return render_template(
        "evaluate_student.html",
        booking=booking,
        rubrics=rubrics,
        scores=scores
    )

if __name__ == "__main__":
    initialize_database()
    app.run(debug=True)