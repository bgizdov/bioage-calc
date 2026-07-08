import sqlite3
import os
from datetime import datetime
from typing import Optional, List, Dict, Any

DB_PATH = "phenoage.db"

def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    schema_lab_results = """
    CREATE TABLE IF NOT EXISTS lab_results (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        file_name TEXT NOT NULL,
        exam_date TEXT NOT NULL UNIQUE,
        glucose REAL NOT NULL,
        creatinine REAL NOT NULL,
        alp REAL NOT NULL,
        wbc REAL NOT NULL,
        lymph_percent REAL NOT NULL,
        mcv REAL NOT NULL,
        rdw REAL NOT NULL,
        albumin REAL NOT NULL,
        crp REAL NOT NULL,
        chronological_age_at_exam REAL NOT NULL,
        calculated_phenoage REAL NOT NULL,
        mortality_risk REAL NOT NULL,
        age_acceleration REAL NOT NULL,
        created_at TEXT NOT NULL
    );
    """
    schema_settings = """
    CREATE TABLE IF NOT EXISTS settings (
        key TEXT PRIMARY KEY,
        value TEXT NOT NULL
    );
    """
    with get_db_connection() as conn:
        conn.execute(schema_lab_results)
        conn.execute(schema_settings)
        conn.commit()

def save_result(
    file_name: str,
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
                    file_name, exam_date,
                    glucose, creatinine, alp, wbc, lymph_percent, mcv, rdw, albumin, crp,
                    chronological_age_at_exam, calculated_phenoage, mortality_risk, age_acceleration, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    file_name, exam_date,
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

def check_file_processed(file_name: str) -> bool:
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT 1 FROM lab_results WHERE file_name = ?", (file_name,))
        return cursor.fetchone() is not None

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
