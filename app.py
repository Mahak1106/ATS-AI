
from flask import (
    Flask,
    render_template,
    request,
    redirect,
    url_for,
    session,
    flash,
    send_from_directory
)

import sqlite3
import os
import random

from werkzeug.utils import secure_filename

from database import init_db


# =========================================================
# APP CONFIGURATION
# =========================================================

app = Flask(__name__)
init_db()

app.secret_key = os.environ.get("SECRET_KEY", "dev-only-change-this")

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

DATABASE = os.path.join(BASE_DIR, "database.db")

UPLOAD_FOLDER = os.path.join(BASE_DIR, "uploads")

app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER

os.makedirs(UPLOAD_FOLDER, exist_ok=True)


# =========================================================
# DATABASE
# =========================================================

def get_db_connection():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn


# =========================================================
# HELPERS
# =========================================================

def login_required():
    return "user_id" in session


def recruiter_required():
    return (
        "user_id" in session
        and session.get("role") == "recruiter"
    )


def candidate_required():
    return (
        "user_id" in session
        and session.get("role") == "candidate"
    )


# =========================================================
# HOME
# =========================================================

@app.route("/")
def index():

    if "user_id" in session:

        if session.get("role") == "recruiter":
            return redirect(url_for("recruiter_dashboard"))

        return redirect(url_for("dashboard"))

    return render_template("index.html")


# =========================================================
# CANDIDATE DASHBOARD
# =========================================================

@app.route("/dashboard")
def dashboard():

    if not candidate_required():
        return redirect(url_for("login"))

    conn = get_db_connection()

    total_jobs = conn.execute(
        "SELECT COUNT(*) FROM jobs"
    ).fetchone()[0]

    total_applications = conn.execute(
        """
        SELECT COUNT(*)
        FROM applications
        WHERE applicant_name = ?
        """,
        (session["name"],)
    ).fetchone()[0]

    shortlisted = conn.execute(
        """
        SELECT COUNT(*)
        FROM applications
        WHERE applicant_name = ?
        AND status = 'Shortlisted'
        """,
        (session["name"],)
    ).fetchone()[0]

    selected = conn.execute(
        """
        SELECT COUNT(*)
        FROM applications
        WHERE applicant_name = ?
        AND status = 'Selected'
        """,
        (session["name"],)
    ).fetchone()[0]

    latest_jobs = conn.execute(
        """
        SELECT id, title, company, description
        FROM jobs
        ORDER BY id DESC
        LIMIT 5
        """
    ).fetchall()

    conn.close()

    return render_template(
        "dashboard.html",
        total_jobs=total_jobs,
        total_applications=total_applications,
        shortlisted=shortlisted,
        selected=selected,
        latest_jobs=latest_jobs
    )


# =========================================================
# REGISTER
# =========================================================

@app.route("/register", methods=["GET", "POST"])
def register():

    if request.method == "POST":

        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        role = request.form.get("role", "").strip().lower()

        if not name or not email or not password or not role:
            flash(
                "Please fill in all required fields.",
                "error"
            )
            return redirect(url_for("register"))

        if role not in ["candidate", "recruiter"]:
            flash(
                "Invalid account type.",
                "error"
            )
            return redirect(url_for("register"))

        conn = get_db_connection()

        existing_user = conn.execute(
            """
            SELECT id
            FROM users
            WHERE email = ?
            """,
            (email,)
        ).fetchone()

        if existing_user:

            conn.close()

            flash(
                "An account with this email already exists.",
                "error"
            )

            return redirect(url_for("login"))

        conn.execute(
            """
            INSERT INTO users
            (name, email, password, role)
            VALUES (?, ?, ?, ?)
            """,
            (
                name,
                email,
                password,
                role
            )
        )

        conn.commit()
        conn.close()

        flash(
            "Account created successfully. Please sign in.",
            "success"
        )

        return redirect(url_for("login"))

    return render_template("register.html")


# =========================================================
# LOGIN
# =========================================================

@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        email = request.form.get(
            "email",
            ""
        ).strip().lower()

        password = request.form.get(
            "password",
            ""
        )

        if not email or not password:

            flash(
                "Please enter your email and password.",
                "error"
            )

            return redirect(url_for("login"))

        conn = get_db_connection()

        user = conn.execute(
            """
            SELECT
                id,
                name,
                email,
                role
            FROM users
            WHERE email = ?
            AND password = ?
            """,
            (
                email,
                password
            )
        ).fetchone()

        conn.close()

        if user:

            session.clear()

            session["user_id"] = user["id"]
            session["name"] = user["name"]
            session["email"] = user["email"]
            session["role"] = user["role"]

            flash(
                f"Welcome back, {user['name']}.",
                "success"
            )

            if user["role"] == "recruiter":
                return redirect(
                    url_for("recruiter_dashboard")
                )

            return redirect(
                url_for("dashboard")
            )

        flash(
            "Invalid email or password.",
            "error"
        )

    return render_template("login.html")


# =========================================================
# LOGOUT
# =========================================================

@app.route("/logout")
def logout():

    session.clear()

    flash(
        "You have been signed out.",
        "success"
    )

    return redirect(url_for("index"))


# =========================================================
# JOBS
# =========================================================

@app.route("/jobs")
def jobs():

    search = request.args.get(
        "search",
        ""
    ).strip()

    conn = get_db_connection()

    if search:

        jobs_data = conn.execute(
            """
            SELECT
                id,
                title,
                company,
                description
            FROM jobs
            WHERE title LIKE ?
               OR company LIKE ?
               OR description LIKE ?
            ORDER BY id DESC
            """,
            (
                f"%{search}%",
                f"%{search}%",
                f"%{search}%"
            )
        ).fetchall()

    else:

        jobs_data = conn.execute(
            """
            SELECT
                id,
                title,
                company,
                description
            FROM jobs
            ORDER BY id DESC
            """
        ).fetchall()

    conn.close()

    return render_template(
        "jobs.html",
        jobs=jobs_data,
        search=search
    )


# =========================================================
# JOB DETAILS
# =========================================================

@app.route("/job_details/<int:job_id>")
def job_details(job_id):

    conn = get_db_connection()

    job = conn.execute(
        """
        SELECT
            id,
            title,
            company,
            description
        FROM jobs
        WHERE id = ?
        """,
        (job_id,)
    ).fetchone()

    conn.close()

    if not job:

        flash(
            "The requested job could not be found.",
            "error"
        )

        return redirect(
            url_for("jobs")
        )

    return render_template(
        "job_details.html",
        job=job
    )


# =========================================================
# ADD JOB
# =========================================================

@app.route("/add_job", methods=["GET", "POST"])
def add_job():

    if not recruiter_required():
        return redirect(url_for("login"))

    if request.method == "POST":

        title = request.form.get(
            "title",
            ""
        ).strip()

        company = request.form.get(
            "company",
            ""
        ).strip()

        description = request.form.get(
            "description",
            ""
        ).strip()

        if not title or not company or not description:

            flash(
                "Please complete all job fields.",
                "error"
            )

            return redirect(
                url_for("add_job")
            )

        conn = get_db_connection()

        conn.execute(
            """
            INSERT INTO jobs
            (title, company, description)
            VALUES (?, ?, ?)
            """,
            (
                title,
                company,
                description
            )
        )

        conn.commit()
        conn.close()

        flash(
            "Job created successfully.",
            "success"
        )

        return redirect(
            url_for("jobs")
        )

    return render_template(
        "add_job.html"
    )


# =========================================================
# APPLY FOR JOB
# =========================================================

@app.route("/apply/<int:job_id>", methods=["GET", "POST"])
def apply(job_id):

    if not candidate_required():
        return redirect(url_for("login"))

    conn = get_db_connection()

    job = conn.execute(
        """
        SELECT
            id,
            title,
            company,
            description
        FROM jobs
        WHERE id = ?
        """,
        (job_id,)
    ).fetchone()

    if not job:

        conn.close()

        flash(
            "Job not found.",
            "error"
        )

        return redirect(
            url_for("jobs")
        )

    if request.method == "POST":

        existing_application = conn.execute(
            """
            SELECT id
            FROM applications
            WHERE applicant_name = ?
            AND job_title = ?
            """,
            (
                session["name"],
                job["title"]
            )
        ).fetchone()

        if existing_application:

            conn.close()

            flash(
                "You have already applied for this job.",
                "error"
            )

            return redirect(
                url_for(
                    "job_details",
                    job_id=job_id
                )
            )

        conn.execute(
            """
            INSERT INTO applications
            (
                applicant_name,
                job_title,
                status
            )
            VALUES (?, ?, ?)
            """,
            (
                session["name"],
                job["title"],
                "Pending"
            )
        )

        conn.commit()
        conn.close()

        flash(
            "Application submitted successfully.",
            "success"
        )

        return redirect(
            url_for("applications")
        )

    conn.close()

    return render_template(
        "apply.html",
        job=job
    )


# =========================================================
# CANDIDATE APPLICATIONS
# =========================================================

@app.route("/applications")
def applications():

    if not candidate_required():
        return redirect(url_for("login"))

    conn = get_db_connection()

    applications_data = conn.execute(
        """
        SELECT
            id,
            applicant_name,
            job_title,
            status
        FROM applications
        WHERE applicant_name = ?
        ORDER BY id DESC
        """,
        (session["name"],)
    ).fetchall()

    conn.close()

    return render_template(
        "applications.html",
        applications=applications_data,
        recruiter_view=False
    )


# =========================================================
# RECRUITER APPLICATIONS
# =========================================================

@app.route("/recruiter_applications")
def recruiter_applications():

    if not recruiter_required():
        return redirect(url_for("login"))

    search = request.args.get(
        "search",
        ""
    ).strip()

    status_filter = request.args.get(
        "status",
        "all"
    ).strip()

    conn = get_db_connection()

    query = """
        SELECT
            id,
            applicant_name,
            job_title,
            status
        FROM applications
        WHERE 1 = 1
    """

    params = []

    if search:

        query += """
            AND (
                applicant_name LIKE ?
                OR job_title LIKE ?
            )
        """

        params.extend([
            f"%{search}%",
            f"%{search}%"
        ])

    if status_filter != "all":

        query += """
            AND status = ?
        """

        params.append(status_filter)

    query += """
        ORDER BY id DESC
    """

    applications_data = conn.execute(
        query,
        params
    ).fetchall()

    conn.close()

    return render_template(
        "applications.html",
        applications=applications_data,
        recruiter_view=True,
        search=search,
        status_filter=status_filter
    )


# =========================================================
# RESUME UPLOAD
# =========================================================

@app.route("/upload_resume", methods=["GET", "POST"])
def upload_resume():

    if not candidate_required():
        return redirect(url_for("login"))

    if request.method == "POST":

        file = request.files.get(
            "resume"
        )

        if not file or not file.filename:

            flash(
                "Please select a resume file.",
                "error"
            )

            return redirect(
                url_for("upload_resume")
            )

        filename = secure_filename(
            file.filename
        )

        if not filename:

            flash(
                "Invalid filename.",
                "error"
            )

            return redirect(
                url_for("upload_resume")
            )

        allowed_extensions = {
            "pdf",
            "doc",
            "docx"
        }

        extension = (
            filename.rsplit(".", 1)[-1].lower()
            if "." in filename
            else ""
        )

        if extension not in allowed_extensions:

            flash(
                "Please upload a PDF, DOC, or DOCX resume.",
                "error"
            )

            return redirect(
                url_for("upload_resume")
            )

        # -------------------------------------------------
        # Prevent duplicate filename overwrite
        # -------------------------------------------------

        base, ext = os.path.splitext(
            filename
        )

        counter = 1
        final_filename = filename

        while os.path.exists(
            os.path.join(
                app.config["UPLOAD_FOLDER"],
                final_filename
            )
        ):

            final_filename = (
                f"{base}_{counter}{ext}"
            )

            counter += 1

        file.save(
            os.path.join(
                app.config["UPLOAD_FOLDER"],
                final_filename
            )
        )

        # -------------------------------------------------
        # Simulated AI score
        # -------------------------------------------------

        score = random.randint(
            70,
            98
        )

        conn = get_db_connection()

        conn.execute(
            """
            INSERT INTO resumes
            (
                applicant_name,
                filename,
                score
            )
            VALUES (?, ?, ?)
            """,
            (
                session["name"],
                final_filename,
                score
            )
        )

        conn.commit()
        conn.close()

        flash(
            "Resume uploaded and screened successfully.",
            "success"
        )

        return redirect(
            url_for("upload_resume")
        )

    conn = get_db_connection()

    resume = conn.execute(
        """
        SELECT
            id,
            applicant_name,
            filename,
            score
        FROM resumes
        WHERE applicant_name = ?
        ORDER BY id DESC
        LIMIT 1
        """,
        (session["name"],)
    ).fetchone()

    conn.close()

    return render_template(
        "upload_resume.html",
        resume=resume
    )


# =========================================================
# RECRUITER DASHBOARD
# =========================================================

@app.route("/recruiter_dashboard")
def recruiter_dashboard():

    if not recruiter_required():
        return redirect(url_for("login"))

    search = request.args.get(
        "search",
        ""
    ).strip()

    conn = get_db_connection()

    total_jobs = conn.execute(
        "SELECT COUNT(*) FROM jobs"
    ).fetchone()[0]

    total_applications = conn.execute(
        "SELECT COUNT(*) FROM applications"
    ).fetchone()[0]

    total_candidates = conn.execute(
        """
        SELECT COUNT(*)
        FROM users
        WHERE role = 'candidate'
        """
    ).fetchone()[0]

    shortlisted = conn.execute(
        """
        SELECT COUNT(*)
        FROM applications
        WHERE status = 'Shortlisted'
        """
    ).fetchone()[0]

    interviewed = conn.execute(
        """
        SELECT COUNT(*)
        FROM applications
        WHERE status = 'Interviewed'
        """
    ).fetchone()[0]

    selected = conn.execute(
        """
        SELECT COUNT(*)
        FROM applications
        WHERE status = 'Selected'
        """
    ).fetchone()[0]

    if search:

        recent_applications = conn.execute(
            """
            SELECT
                id,
                applicant_name,
                job_title,
                status
            FROM applications
            WHERE applicant_name LIKE ?
               OR job_title LIKE ?
            ORDER BY id DESC
            LIMIT 10
            """,
            (
                f"%{search}%",
                f"%{search}%"
            )
        ).fetchall()

    else:

        recent_applications = conn.execute(
            """
            SELECT
                id,
                applicant_name,
                job_title,
                status
            FROM applications
            ORDER BY id DESC
            LIMIT 10
            """
        ).fetchall()

    conn.close()

    return render_template(
        "recruiter_dashboard.html",
        total_jobs=total_jobs,
        total_applications=total_applications,
        total_candidates=total_candidates,
        shortlisted=shortlisted,
        interviewed=interviewed,
        selected=selected,
        recent_applications=recent_applications,
        search=search
    )


# =========================================================
# UPDATE APPLICATION STATUS
# =========================================================

@app.route(
    "/update_status/<int:app_id>/<status>",
    methods=["GET", "POST"]
)
def update_status(app_id, status):

    if not recruiter_required():
        return redirect(url_for("login"))

    allowed_statuses = {
        "Pending",
        "Shortlisted",
        "Rejected",
        "Interviewed",
        "Selected"
    }

    if status not in allowed_statuses:

        flash(
            "Invalid application status.",
            "error"
        )

        return redirect(
            url_for("recruiter_applications")
        )

    conn = get_db_connection()

    application = conn.execute(
        """
        SELECT
            id,
            applicant_name,
            job_title,
            status
        FROM applications
        WHERE id = ?
        """,
        (app_id,)
    ).fetchone()

    if not application:

        conn.close()

        flash(
            "Application not found.",
            "error"
        )

        return redirect(
            url_for("recruiter_applications")
        )

    conn.execute(
        """
        UPDATE applications
        SET status = ?
        WHERE id = ?
        """,
        (
            status,
            app_id
        )
    )

    conn.commit()
    conn.close()

    flash(
        f"Application moved to {status}.",
        "success"
    )

    return redirect(
        url_for("recruiter_applications")
    )


# =========================================================
# AI RANKING
# =========================================================

@app.route("/ai_ranking")
def ai_ranking():

    if not recruiter_required():
        return redirect(url_for("login"))

    conn = get_db_connection()

    resumes = conn.execute(
        """
        SELECT
            applicant_name,
            filename,
            score
        FROM resumes
        ORDER BY score DESC
        """
    ).fetchall()

    conn.close()

    return render_template(
        "ai_ranking.html",
        resumes=resumes
    )


# =========================================================
# VIEW RESUMES
# =========================================================

@app.route("/view_resumes")
def view_resumes():

    if not recruiter_required():
        return redirect(url_for("login"))

    conn = get_db_connection()

    resumes = conn.execute(
        """
        SELECT
            applicant_name,
            filename,
            score
        FROM resumes
        ORDER BY score DESC
        """
    ).fetchall()

    conn.close()

    return render_template(
        "view_resumes.html",
        resumes=resumes
    )


# =========================================================
# VIEW RESUME FILE
# =========================================================

@app.route("/view_resume/<filename>")
def view_resume(filename):

    if not login_required():
        return redirect(url_for("login"))

    safe_filename = secure_filename(
        filename
    )

    return send_from_directory(
        app.config["UPLOAD_FOLDER"],
        safe_filename
    )


# =========================================================
# DOWNLOAD RESUME
# =========================================================

@app.route("/download_resume/<filename>")
def download_resume(filename):

    if not recruiter_required():
        return redirect(url_for("login"))

    safe_filename = secure_filename(
        filename
    )

    return send_from_directory(
        app.config["UPLOAD_FOLDER"],
        safe_filename,
        as_attachment=True
    )


# =========================================================
# SCHEDULE INTERVIEW
# =========================================================

@app.route(
    "/schedule_interview/<int:app_id>",
    methods=["GET", "POST"]
)
def schedule_interview(app_id):

    if not recruiter_required():
        return redirect(url_for("login"))

    conn = get_db_connection()

    application = conn.execute(
        """
        SELECT
            id,
            applicant_name,
            job_title,
            status
        FROM applications
        WHERE id = ?
        """,
        (app_id,)
    ).fetchone()

    if not application:

        conn.close()

        flash(
            "Application not found.",
            "error"
        )

        return redirect(
            url_for("recruiter_applications")
        )

    if request.method == "POST":

        interview_date = request.form.get(
            "interview_date",
            ""
        ).strip()

        interview_time = request.form.get(
            "interview_time",
            ""
        ).strip()

        interview_mode = request.form.get(
            "interview_mode",
            ""
        ).strip()

        if (
            not interview_date
            or not interview_time
            or not interview_mode
        ):

            conn.close()

            flash(
                "Please complete all interview details.",
                "error"
            )

            return redirect(
                url_for(
                    "schedule_interview",
                    app_id=app_id
                )
            )

        conn.execute(
            """
            INSERT INTO interviews
            (
                candidate_name,
                job_title,
                interview_date,
                interview_time,
                interview_mode
            )
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                application["applicant_name"],
                application["job_title"],
                interview_date,
                interview_time,
                interview_mode
            )
        )

        conn.execute(
            """
            UPDATE applications
            SET status = 'Interviewed'
            WHERE id = ?
            """,
            (app_id,)
        )

        conn.commit()
        conn.close()

        flash(
            "Interview scheduled successfully.",
            "success"
        )

        return redirect(
            url_for("interviews")
        )

    conn.close()

    return render_template(
        "schedule_interview.html",
        application=application,
        app_id=app_id
    )


# =========================================================
# INTERVIEWS
# =========================================================

@app.route("/interviews")
def interviews():

    if not login_required():
        return redirect(url_for("login"))

    conn = get_db_connection()

    if session.get("role") == "candidate":

        interviews_data = conn.execute(
            """
            SELECT
                candidate_name,
                job_title,
                interview_date,
                interview_time,
                interview_mode
            FROM interviews
            WHERE candidate_name = ?
            ORDER BY interview_date, interview_time
            """,
            (session["name"],)
        ).fetchall()

    else:

        interviews_data = conn.execute(
            """
            SELECT
                candidate_name,
                job_title,
                interview_date,
                interview_time,
                interview_mode
            FROM interviews
            ORDER BY interview_date, interview_time
            """
        ).fetchall()

    conn.close()

    return render_template(
        "interviews.html",
        interviews=interviews_data
    )


# =========================================================
# START APPLICATION
# =========================================================

if __name__ == "__main__":

    # Automatically create the database and tables
    # before Flask starts.
    init_db()

    print()
    print("========================================")
    print("        ATS.AI APPLICATION")
    print("========================================")
    print(f"Database : {DATABASE}")
    print(f"Uploads  : {UPLOAD_FOLDER}")
    print("Server   : http://127.0.0.1:5000")
    print("========================================")
    print()

    app.run(
        debug=True
    )

