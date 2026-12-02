
import sqlite3
import os

# ============================================================
# DATABASE CONFIGURATION
# ============================================================

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATABASE = os.path.join(BASE_DIR, "database.db")


# ============================================================
# DATABASE CONNECTION
# ============================================================

def get_db_connection():
    """
    Create and return a connection to the SQLite database.
    Row factory allows access using column names as well as indexes.
    """
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn


# ============================================================
# CREATE DATABASE TABLES
# ============================================================

def init_db():
    """
    Create all required tables if they do not already exist.
    """

    conn = get_db_connection()

    # --------------------------------------------------------
    # USERS TABLE
    # --------------------------------------------------------
    conn.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            password TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'candidate'
        )
    """)

    # --------------------------------------------------------
    # JOBS TABLE
    # --------------------------------------------------------
    conn.execute("""
        CREATE TABLE IF NOT EXISTS jobs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            company TEXT NOT NULL,
            description TEXT NOT NULL
        )
    """)

    # --------------------------------------------------------
    # APPLICATIONS TABLE
    # --------------------------------------------------------
    conn.execute("""
        CREATE TABLE IF NOT EXISTS applications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            applicant_name TEXT NOT NULL,
            job_title TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'Pending'
        )
    """)

    # --------------------------------------------------------
    # RESUMES TABLE
    # --------------------------------------------------------
    conn.execute("""
        CREATE TABLE IF NOT EXISTS resumes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            applicant_name TEXT NOT NULL,
            filename TEXT NOT NULL,
            score INTEGER NOT NULL DEFAULT 0
        )
    """)

    # --------------------------------------------------------
    # INTERVIEWS TABLE
    # --------------------------------------------------------
    conn.execute("""
        CREATE TABLE IF NOT EXISTS interviews (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            candidate_name TEXT NOT NULL,
            job_title TEXT NOT NULL,
            interview_date TEXT NOT NULL,
            interview_time TEXT NOT NULL,
            interview_mode TEXT NOT NULL
        )
    """)

    conn.commit()
    conn.close()


# ============================================================
# INITIALIZE DATABASE
# ============================================================

if __name__ == "__main__":
    init_db()
    print("======================================")
    print(" ATS.AI DATABASE INITIALIZED")
    print("======================================")
    print(f"Database: {DATABASE}")
    print("Tables created:")
    print(" - users")
    print(" - jobs")
    print(" - applications")
    print(" - resumes")
    print(" - interviews")
    print("======================================")

