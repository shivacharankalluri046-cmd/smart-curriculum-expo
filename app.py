
import os
import secrets
import hmac
import calendar as calendar_module
from datetime import date
from functools import wraps

import mysql.connector
from dotenv import load_dotenv
from flask import (
    Flask, render_template, request,
    redirect, url_for, flash, session, abort
)
from werkzeug.security import (
    generate_password_hash,
    check_password_hash
)

load_dotenv()

app = Flask(__name__)

# SECURITY CONFIGURATION
is_production = (
    os.getenv("FLASK_ENV", "").lower() == "production"
    or os.getenv("APP_ENV", "").lower() == "production"
)

secret_key = os.getenv("SECRET_KEY")

if is_production and not secret_key:
    raise RuntimeError("SECRET_KEY must be configured in production.")

app.secret_key = secret_key or "local-development-only-change-before-deployment"

app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=is_production,
)


# CSRF TOKEN GENERATION
@app.context_processor
def inject_csrf_token():
    if "_csrf_token" not in session:
        session["_csrf_token"] = secrets.token_urlsafe(32)

    return {"csrf_token": session["_csrf_token"]}


# CSRF VALIDATION FOR ALL POST REQUESTS
@app.before_request
def protect_post_requests():
    if request.method == "POST":
        expected_token = session.get("_csrf_token", "")
        supplied_token = request.form.get("csrf_token", "")

        if (
            not expected_token
            or not supplied_token
            or not hmac.compare_digest(
                expected_token,
                supplied_token
            )
        ):
            abort(400, description="Invalid or missing CSRF token.")


# DATABASE CONNECTION - LOCAL AND CLOUD MYSQL
def get_db_connection():
    db_config = {
        "host": os.getenv("DB_HOST", "127.0.0.1"),
        "port": int(os.getenv("DB_PORT", "3306")),
        "user": os.getenv("DB_USER", "root"),
        "password": os.getenv("DB_PASSWORD", ""),
        "database": os.getenv("DB_NAME", "smart_curriculum"),
        "connection_timeout": 15
    }

    ssl_ca = os.getenv("DB_SSL_CA")

    if ssl_ca:
        db_config["ssl_ca"] = ssl_ca
        db_config["ssl_verify_cert"] = True

    return mysql.connector.connect(**db_config)


# ADD PRIORITY COLUMN SAFELY
def ensure_priority_column(conn):
    cursor = conn.cursor()
    try:
        cursor.execute("""
            SELECT COUNT(*) FROM INFORMATION_SCHEMA.COLUMNS
            WHERE TABLE_SCHEMA = DATABASE()
              AND TABLE_NAME = 'assignments'
              AND COLUMN_NAME = 'priority'
        """)
        if cursor.fetchone()[0] == 0:
            cursor.execute("""
                ALTER TABLE assignments
                ADD COLUMN priority VARCHAR(10)
                NOT NULL DEFAULT 'Medium'
            """)
            conn.commit()
    finally:
        cursor.close()


# LOGIN REQUIRED
def login_required(function):
    @wraps(function)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            flash("Please login first.", "error")
            return redirect(url_for("login"))
        return function(*args, **kwargs)
    return wrapper


# DASHBOARD
@app.route("/")
@login_required
def home():
    conn = get_db_connection()
    ensure_priority_column(conn)
    cursor = conn.cursor(dictionary=True)

    search = request.args.get("q", "").strip()
    status_filter = request.args.get("status", "").strip()

    query = """
        SELECT a.id, a.title, a.description, a.status,
               a.due_date, a.priority, s.subject_name
        FROM assignments a
        LEFT JOIN subjects s ON a.subject_id = s.id
        WHERE a.user_id = %s
    """

    params = [session["user_id"]]

    if search:
        query += """
            AND (
                a.title LIKE %s
                OR a.description LIKE %s
                OR s.subject_name LIKE %s
            )
        """
        term = f"%{search}%"
        params.extend([term, term, term])

    if status_filter in ("Pending", "Completed"):
        query += " AND a.status = %s"
        params.append(status_filter)

    query += " ORDER BY (a.due_date IS NULL), a.due_date ASC"

    try:
        cursor.execute(query, tuple(params))
        activities = cursor.fetchall()
        today = date.today()

        total = len(activities)

        completed = sum(
            1 for a in activities
            if a["status"] == "Completed"
        )

        pending = sum(
            1 for a in activities
            if a["status"] == "Pending"
        )

        overdue = sum(
            1 for a in activities
            if a["due_date"]
            and a["due_date"] < today
            and a["status"] != "Completed"
        )

        due_today = sum(
            1 for a in activities
            if a["due_date"] == today
            and a["status"] != "Completed"
        )

        upcoming = sum(
            1 for a in activities
            if a["due_date"]
            and a["due_date"] > today
            and a["status"] != "Completed"
        )

        progress = round(completed / total * 100) if total else 0

        return render_template(
            "index.html",
            activities=activities,
            total_activities=total,
            completed_activities=completed,
            pending_activities=pending,
            overdue_activities=overdue,
            due_today=due_today,
            upcoming_activities=upcoming,
            progress=progress,
            search=search,
            status_filter=status_filter
        )
    finally:
        cursor.close()
        conn.close()


# SMART STUDY CALENDAR
@app.route("/calendar")
@login_required
def study_calendar():
    today = date.today()

    try:
        year = int(request.args.get("year", today.year))
        month = int(request.args.get("month", today.month))

        if month < 1 or month > 12 or year < 2000 or year > 2100:
            raise ValueError

    except (TypeError, ValueError):
        year, month = today.year, today.month

    conn = get_db_connection()
    ensure_priority_column(conn)
    cursor = conn.cursor(dictionary=True)

    try:
        cursor.execute("""
            SELECT a.id, a.title, a.status, a.due_date,
                   s.subject_name
            FROM assignments a
            LEFT JOIN subjects s ON a.subject_id = s.id
            WHERE a.user_id = %s
              AND a.due_date IS NOT NULL
            ORDER BY a.due_date ASC
        """, (session["user_id"],))

        activities = cursor.fetchall()

    finally:
        cursor.close()
        conn.close()

    events_by_day = {}

    for activity in activities:
        due = activity["due_date"]

        if hasattr(due, "date"):
            due = due.date()

        if isinstance(due, str):
            try:
                due = date.fromisoformat(due)
            except ValueError:
                continue

        if (
            isinstance(due, date)
            and due.year == year
            and due.month == month
        ):
            events_by_day.setdefault(due.day, []).append(activity)

    month_weeks = calendar_module.monthcalendar(year, month)

    previous_month = month - 1 if month > 1 else 12
    previous_year = year if month > 1 else year - 1

    next_month = month + 1 if month < 12 else 1
    next_year = year if month < 12 else year + 1

    return render_template(
        "calendar.html",
        year=year,
        month=month,
        month_name=calendar_module.month_name[month],
        month_weeks=month_weeks,
        events_by_day=events_by_day,
        today=today,
        previous_month=previous_month,
        previous_year=previous_year,
        next_month=next_month,
        next_year=next_year
    )


# WEEKLY STUDY PLANNER
@app.route("/planner")
@login_required
def study_planner():
    conn = get_db_connection()
    ensure_priority_column(conn)
    cursor = conn.cursor(dictionary=True)

    try:
        cursor.execute("""
            SELECT a.id, a.title, a.description, a.status,
                   a.due_date, a.priority, s.subject_name
            FROM assignments a
            LEFT JOIN subjects s ON a.subject_id = s.id
            WHERE a.user_id = %s
              AND a.status != 'Completed'
            ORDER BY (a.due_date IS NULL),
                     a.due_date ASC,
                     FIELD(a.priority, 'High', 'Medium', 'Low')
        """, (session["user_id"],))

        tasks = cursor.fetchall()

        return render_template("planner.html", tasks=tasks)

    finally:
        cursor.close()
        conn.close()


# STUDY REMINDERS
@app.route("/reminders")
@login_required
def reminders():
    today = date.today()

    conn = get_db_connection()
    ensure_priority_column(conn)
    cursor = conn.cursor(dictionary=True)

    try:
        cursor.execute("""
            SELECT a.id, a.title, a.description,
                   a.due_date, a.priority, s.subject_name
            FROM assignments a
            LEFT JOIN subjects s ON a.subject_id = s.id
            WHERE a.user_id = %s
              AND a.status = 'Pending'
              AND a.due_date IS NOT NULL
            ORDER BY a.due_date ASC,
                     FIELD(a.priority, 'High', 'Medium', 'Low')
        """, (session["user_id"],))

        rows = cursor.fetchall()

    finally:
        cursor.close()
        conn.close()

    reminder_items = []

    for item in rows:
        due = item["due_date"]

        if hasattr(due, "date"):
            due = due.date()

        elif isinstance(due, str):
            try:
                due = date.fromisoformat(due)
            except ValueError:
                continue

        if not isinstance(due, date):
            continue

        days_left = (due - today).days

        if days_left < 0:
            reminder_type = "Overdue"
            message = f"Overdue by {abs(days_left)} day(s)"

        elif days_left == 0:
            reminder_type = "Due today"
            message = "This activity is due today"

        elif days_left <= 7:
            reminder_type = "Coming up"
            message = f"Due in {days_left} day(s)"

        else:
            reminder_type = "Later"
            message = f"Due in {days_left} days"

        item["days_left"] = days_left
        item["reminder_type"] = reminder_type
        item["reminder_message"] = message

        reminder_items.append(item)

    return render_template(
        "reminders.html",
        reminders=reminder_items,
        overdue_count=sum(
            1 for x in reminder_items if x["days_left"] < 0
        ),
        due_today_count=sum(
            1 for x in reminder_items if x["days_left"] == 0
        ),
        upcoming_count=sum(
            1 for x in reminder_items
            if 0 < x["days_left"] <= 7
        )
    )


# SUBJECT OVERVIEW
@app.route("/subjects")
@login_required
def subjects():
    conn = get_db_connection()
    ensure_priority_column(conn)
    cursor = conn.cursor(dictionary=True)

    try:
        cursor.execute("""
            SELECT s.subject_name,
                   COUNT(a.id) AS activity_count,
                   SUM(
                       CASE
                           WHEN a.status = 'Completed' THEN 1
                           ELSE 0
                       END
                   ) AS completed_count
            FROM assignments a
            JOIN subjects s ON a.subject_id = s.id
            WHERE a.user_id = %s
            GROUP BY s.id, s.subject_name
            ORDER BY s.subject_name
        """, (session["user_id"],))

        subject_rows = cursor.fetchall()

        return render_template(
            "subjects.html",
            subjects=subject_rows
        )

    finally:
        cursor.close()
        conn.close()


# REGISTER
@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "")

        if not name or not email or not password:
            flash("Please fill all fields.", "error")
            return redirect(url_for("register"))

        if len(password) < 8:
            flash(
                "Password must contain at least 8 characters.",
                "error"
            )
            return redirect(url_for("register"))

        conn = get_db_connection()
        ensure_priority_column(conn)
        cursor = conn.cursor()

        try:
            cursor.execute(
                "SELECT id FROM users WHERE email = %s",
                (email,)
            )

            if cursor.fetchone():
                flash("Email already registered.", "error")
                return redirect(url_for("register"))

            hashed_password = generate_password_hash(password)

            cursor.execute("""
                INSERT INTO users (name, email, password, role)
                VALUES (%s, %s, %s, 'Student')
            """, (name, email, hashed_password))

            conn.commit()

            flash(
                "Registration successful. Please login.",
                "success"
            )

            return redirect(url_for("login"))

        finally:
            cursor.close()
            conn.close()

    return render_template("register.html")


# LOGIN
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "")

        conn = get_db_connection()
        ensure_priority_column(conn)
        cursor = conn.cursor(dictionary=True)

        try:
            cursor.execute("""
                SELECT id, name, email, password, role
                FROM users
                WHERE email = %s
            """, (email,))

            user = cursor.fetchone()

        finally:
            cursor.close()
            conn.close()

        if user and check_password_hash(user["password"], password):
            session.clear()

            session["user_id"] = user["id"]
            session["user_name"] = user["name"]
            session["role"] = user["role"]

            return redirect(url_for("home"))

        flash("Invalid email or password.", "error")

    return render_template("login.html")


# LOGOUT - POST ONLY
@app.route("/logout", methods=["POST"])
def logout():
    session.clear()
    flash("Logged out successfully.", "success")
    return redirect(url_for("login"))


# ADD ACTIVITY
@app.route("/add", methods=["POST"])
@login_required
def add_activity():
    title = request.form.get("title", "").strip()
    subject = request.form.get("subject", "").strip()
    description = request.form.get("description", "").strip()
    due_date = request.form.get("deadline") or None

    priority = request.form.get("priority", "Medium")

    if priority not in ("High", "Medium", "Low"):
        priority = "Medium"

    if due_date:
        try:
            date.fromisoformat(due_date)
        except ValueError:
            flash("Please enter a valid deadline.", "error")
            return redirect(url_for("home"))

    if not title or not subject:
        flash("Title and subject are required.", "error")
        return redirect(url_for("home"))

    conn = get_db_connection()
    ensure_priority_column(conn)
    cursor = conn.cursor()

    try:
        cursor.execute(
            "SELECT id FROM subjects WHERE subject_name = %s",
            (subject,)
        )

        result = cursor.fetchone()

        if result:
            subject_id = result[0]

        else:
            cursor.execute(
                "INSERT INTO subjects (subject_name) VALUES (%s)",
                (subject,)
            )
            subject_id = cursor.lastrowid

        cursor.execute("""
            INSERT INTO assignments
            (
                user_id, title, description,
                subject_id, status, due_date, priority
            )
            VALUES (%s, %s, %s, %s, 'Pending', %s, %s)
        """, (
            session["user_id"],
            title,
            description,
            subject_id,
            due_date,
            priority
        ))

        conn.commit()

        flash("Activity added successfully.", "success")

    finally:
        cursor.close()
        conn.close()

    return redirect(url_for("home"))


# EDIT ACTIVITY
@app.route("/edit/<int:id>", methods=["GET", "POST"])
@login_required
def edit_activity(id):
    conn = get_db_connection()
    ensure_priority_column(conn)
    cursor = conn.cursor(dictionary=True)

    try:
        cursor.execute("""
            SELECT a.*, s.subject_name
            FROM assignments a
            LEFT JOIN subjects s ON a.subject_id = s.id
            WHERE a.id = %s AND a.user_id = %s
        """, (id, session["user_id"]))

        activity = cursor.fetchone()

        if not activity:
            flash("Activity not found.", "error")
            return redirect(url_for("home"))

        if request.method == "POST":
            title = request.form.get("title", "").strip()
            subject = request.form.get("subject", "").strip()
            description = request.form.get("description", "").strip()
            due_date = request.form.get("deadline") or None

            priority = request.form.get("priority", "Medium")

            if priority not in ("High", "Medium", "Low"):
                priority = "Medium"

            if due_date:
                try:
                    date.fromisoformat(due_date)
                except ValueError:
                    flash("Please enter a valid deadline.", "error")
                    return redirect(url_for("edit_activity", id=id))

            if not title or not subject:
                flash("Title and subject are required.", "error")
                return redirect(url_for("edit_activity", id=id))

            cursor.execute(
                "SELECT id FROM subjects WHERE subject_name = %s",
                (subject,)
            )

            result = cursor.fetchone()

            if result:
                subject_id = result["id"]

            else:
                cursor.execute(
                    "INSERT INTO subjects (subject_name) VALUES (%s)",
                    (subject,)
                )
                subject_id = cursor.lastrowid

            cursor.execute("""
                UPDATE assignments
                SET title=%s, description=%s,
                    subject_id=%s, due_date=%s, priority=%s
                WHERE id=%s AND user_id=%s
            """, (
                title,
                description,
                subject_id,
                due_date,
                priority,
                id,
                session["user_id"]
            ))

            conn.commit()

            flash("Activity updated successfully.", "success")

            return redirect(url_for("home"))

        return render_template("edit.html", activity=activity)

    finally:
        cursor.close()
        conn.close()


# DELETE ACTIVITY
@app.route("/delete/<int:id>", methods=["POST"])
@login_required
def delete_activity(id):
    conn = get_db_connection()
    ensure_priority_column(conn)
    cursor = conn.cursor()

    try:
        cursor.execute("""
            DELETE FROM results
            WHERE assignment_id = %s AND user_id = %s
        """, (id, session["user_id"]))

        cursor.execute("""
            DELETE FROM assignments
            WHERE id = %s AND user_id = %s
        """, (id, session["user_id"]))

        conn.commit()

        if cursor.rowcount:
            flash("Activity deleted successfully.", "success")
        else:
            flash("Activity not found.", "error")

    finally:
        cursor.close()
        conn.close()

    return redirect(url_for("home"))


# COMPLETE ACTIVITY
@app.route("/complete/<int:id>", methods=["POST"])
@login_required
def complete_activity(id):
    conn = get_db_connection()
    ensure_priority_column(conn)
    cursor = conn.cursor()

    try:
        cursor.execute("""
            UPDATE assignments
            SET status = 'Completed'
            WHERE id = %s AND user_id = %s
        """, (id, session["user_id"]))

        conn.commit()

        if cursor.rowcount:
            flash("Activity completed successfully.", "success")
        else:
            flash("Activity not found.", "error")

    finally:
        cursor.close()
        conn.close()

    return redirect(url_for("home"))


# PROFILE
@app.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    conn = get_db_connection()
    ensure_priority_column(conn)
    cursor = conn.cursor(dictionary=True)

    try:
        cursor.execute("""
            SELECT id, name, email, role, password
            FROM users
            WHERE id = %s
        """, (session["user_id"],))

        user = cursor.fetchone()

        if not user:
            session.clear()
            return redirect(url_for("login"))

        if request.method == "POST":
            name = request.form.get("name", "").strip()
            email = request.form.get("email", "").strip()

            current_password = request.form.get(
                "current_password", ""
            )

            new_password = request.form.get(
                "new_password", ""
            )

            if not name or not email:
                flash("Name and email are required.", "error")
                return redirect(url_for("profile"))

            cursor.execute("""
                SELECT id FROM users
                WHERE email = %s AND id != %s
            """, (email, session["user_id"]))

            if cursor.fetchone():
                flash("Email already in use.", "error")
                return redirect(url_for("profile"))

            if new_password:
                if not check_password_hash(
                    user["password"],
                    current_password
                ):
                    flash(
                        "Current password is incorrect.",
                        "error"
                    )
                    return redirect(url_for("profile"))

                if len(new_password) < 8:
                    flash(
                        "New password must be at least 8 characters.",
                        "error"
                    )
                    return redirect(url_for("profile"))

                hashed_password = generate_password_hash(new_password)

                cursor.execute("""
                    UPDATE users
                    SET name=%s, email=%s, password=%s
                    WHERE id=%s
                """, (
                    name,
                    email,
                    hashed_password,
                    session["user_id"]
                ))

            else:
                cursor.execute("""
                    UPDATE users
                    SET name=%s, email=%s
                    WHERE id=%s
                """, (
                    name,
                    email,
                    session["user_id"]
                ))

            conn.commit()

            session["user_name"] = name

            flash("Profile updated successfully.", "success")

            return redirect(url_for("profile"))

        return render_template("profile.html", user=user)

    finally:
        cursor.close()
        conn.close()


# REPORT
@app.route("/report")
@login_required
def report():
    conn = get_db_connection()
    ensure_priority_column(conn)
    cursor = conn.cursor(dictionary=True)

    try:
        cursor.execute("""
            SELECT a.title, a.description, a.status,
                   a.due_date, s.subject_name
            FROM assignments a
            LEFT JOIN subjects s ON a.subject_id = s.id
            WHERE a.user_id = %s
            ORDER BY a.due_date ASC
        """, (session["user_id"],))

        activities = cursor.fetchall()

        total = len(activities)

        completed = sum(
            1 for a in activities
            if a["status"] == "Completed"
        )

        pending = sum(
            1 for a in activities
            if a["status"] == "Pending"
        )

        progress = round(completed / total * 100) if total else 0

        return render_template(
            "report.html",
            activities=activities,
            total=total,
            completed=completed,
            pending=pending,
            progress=progress
        )

    finally:
        cursor.close()
        conn.close()


# RUN APPLICATION
if __name__ == "__main__":
    app.run(
        host="0.0.0.0" if is_production else "127.0.0.1",
        port=int(os.getenv("PORT", "5001")),
        debug=False,
        use_reloader=False
    )
