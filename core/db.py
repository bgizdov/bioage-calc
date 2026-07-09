import sqlite3
import os
from datetime import date, datetime
from typing import Optional, List, Dict, Any

DB_PATH = "phenoage.db"

def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

LAB_RESULTS_SCHEMA = """
    CREATE TABLE IF NOT EXISTS lab_results (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        file_name TEXT NOT NULL,
        file_hash TEXT,
        exam_date TEXT UNIQUE NOT NULL,
        glucose REAL, creatinine REAL, alp REAL, wbc REAL,
        lymph_percent REAL, mcv REAL, rdw REAL, albumin REAL, crp REAL,
        chronological_age_at_exam REAL,
        calculated_phenoage REAL,
        mortality_risk REAL,
        age_acceleration REAL,
        created_at TEXT NOT NULL
    )
"""

SETTINGS_SCHEMA = """
    CREATE TABLE IF NOT EXISTS settings (
        key TEXT PRIMARY KEY,
        value TEXT NOT NULL
    )
"""

SCHEMA_VERSION = 3

def init_db():
    with get_db_connection() as conn:
        conn.execute(SETTINGS_SCHEMA)
        cursor = conn.execute("SELECT value FROM settings WHERE key = 'schema_version'")
        row = cursor.fetchone()
        version = int(row["value"]) if row else 0

        if version < SCHEMA_VERSION:
            conn.execute("DROP TABLE IF EXISTS lab_results")
            conn.execute(LAB_RESULTS_SCHEMA)
            conn.execute("INSERT OR REPLACE INTO settings (key, value) VALUES ('schema_version', ?)", (str(SCHEMA_VERSION),))
            conn.commit()

def save_result(
    file_name: str,
    file_hash: Optional[str],
    exam_date: str,
    biomarkers: Dict[str, float],
    chronological_age_at_exam: float,
    calculated_phenoage: float,
    mortality_risk: float,
    age_acceleration: float,
) -> int:
    created_at = datetime.now().isoformat()
    with get_db_connection() as conn:
        cursor = conn.cursor()
        try:
            cursor.execute(
                """
                INSERT INTO lab_results (
                    file_name, file_hash, exam_date,
                    glucose, creatinine, alp, wbc, lymph_percent, mcv, rdw, albumin, crp,
                    chronological_age_at_exam, calculated_phenoage, mortality_risk, age_acceleration, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    file_name, file_hash, exam_date,
                    biomarkers["glucose"], biomarkers["creatinine"], biomarkers["alp"],
                    biomarkers["wbc"], biomarkers["lymph_percent"], biomarkers["mcv"],
                    biomarkers["rdw"], biomarkers["albumin"], biomarkers["crp"],
                    chronological_age_at_exam, calculated_phenoage, mortality_risk, age_acceleration, created_at
                )
            )
            conn.commit()
            return cursor.lastrowid
        except sqlite3.IntegrityError:
            return -1

def get_all() -> List[Dict[str, Any]]:
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM lab_results ORDER BY exam_date DESC")
        return [dict(row) for row in cursor.fetchall()]

def get_latest() -> Optional[Dict[str, Any]]:
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM lab_results ORDER BY exam_date DESC LIMIT 1")
        row = cursor.fetchone()
        return dict(row) if row else None

def get_setting(key: str) -> Optional[str]:
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT value FROM settings WHERE key = ?", (key,))
        row = cursor.fetchone()
        return row["value"] if row else None

def set_setting(key: str, value: str):
    with get_db_connection() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)",
            (key, value)
        )
        conn.commit()

def get_or_init_dob(parsed: Dict[str, Any]) -> Optional[str]:
    stored = get_setting("date_of_birth")
    if stored:
        return stored
    egn = parsed.get("egn")
    if egn and len(egn) >= 6:
        try:
            yy = int(egn[0:2])
            mm = int(egn[2:4])
            dd = int(egn[4:6])
            yyyy = 1900 + yy if yy > 25 else 2000 + yy
            dob = f"{yyyy:04d}-{mm:02d}-{dd:02d}"
            date.fromisoformat(dob)
            set_setting("date_of_birth", dob)
            return dob
        except (ValueError, IndexError):
            pass
    dob = parsed.get("dob")
    if dob:
        try:
            date.fromisoformat(dob)
            set_setting("date_of_birth", dob)
            return dob
        except ValueError:
            pass
    return None
