import sqlite3
import os
from datetime import datetime
from typing import Optional, List, Dict, Any

DB_PATH = "phenoage.db"

def get_db_connection():
    """Returns a connection to the SQLite database."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    """Initializes the database schema if it doesn't already exist."""
    schema_patients = """
    CREATE TABLE IF NOT EXISTS patients (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL UNIQUE,
        gender TEXT NOT NULL
    );
    """
    
    schema_lab_results = """
    CREATE TABLE IF NOT EXISTS lab_results (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        patient_id INTEGER NOT NULL,
        file_name TEXT NOT NULL,
        exam_date TEXT NOT NULL,
        glucose REAL NOT NULL,
        creatinine REAL NOT NULL,
        alp REAL NOT NULL,
        wbc REAL NOT NULL,
        lymph_percent REAL NOT NULL,
        mcv REAL NOT NULL,
        rdw REAL NOT NULL,
        albumin REAL NOT NULL,
        crp REAL NOT NULL,
        chronological_age REAL NOT NULL,
        calculated_phenoage REAL NOT NULL,
        age_acceleration REAL NOT NULL,
        created_at TEXT NOT NULL,
        FOREIGN KEY (patient_id) REFERENCES patients(id),
        UNIQUE(patient_id, exam_date)
    );
    """
    
    with get_db_connection() as conn:
        conn.execute(schema_patients)
        conn.execute(schema_lab_results)
        conn.commit()

def get_patient_by_name(name: str) -> Optional[Dict[str, Any]]:
    """Retrieves patient details by name."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM patients WHERE name = ?", (name,))
        row = cursor.fetchone()
        return dict(row) if row else None

def create_patient(name: str, gender: str) -> int:
    """Creates a new patient and returns their ID."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO patients (name, gender) VALUES (?, ?)",
            (name, gender)
        )
        conn.commit()
        return cursor.lastrowid

def check_file_processed(file_name: str) -> bool:
    """Checks if a PDF file has already been parsed and saved."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT 1 FROM lab_results WHERE file_name = ?", (file_name,))
        return cursor.fetchone() is not None

def save_lab_result(
    patient_id: int,
    file_name: str,
    exam_date: str,
    biomarkers: Dict[str, float],
    chronological_age: float,
    calculated_phenoage: float,
    age_acceleration: float
) -> int:
    """Saves a lab result entry in the database."""
    created_at = datetime.now().isoformat()
    with get_db_connection() as conn:
        cursor = conn.cursor()
        try:
            cursor.execute(
                """
                INSERT INTO lab_results (
                    patient_id, file_name, exam_date,
                    glucose, creatinine, alp, wbc, lymph_percent, mcv, rdw, albumin, crp,
                    chronological_age, calculated_phenoage, age_acceleration, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    patient_id,
                    file_name,
                    exam_date,
                    biomarkers["glucose"],
                    biomarkers["creatinine"],
                    biomarkers["alp"],
                    biomarkers["wbc"],
                    biomarkers["lymph_percent"],
                    biomarkers["mcv"],
                    biomarkers["rdw"],
                    biomarkers["albumin"],
                    biomarkers["crp"],
                    chronological_age,
                    calculated_phenoage,
                    age_acceleration,
                    created_at
                )
            )
            conn.commit()
            return cursor.lastrowid
        except sqlite3.IntegrityError:
            # Entry already exists for patient_id and exam_date
            return -1

def get_lab_results_for_patient(patient_id: int) -> List[Dict[str, Any]]:
    """Retrieves all lab results for a specific patient, ordered by exam date."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT * FROM lab_results WHERE patient_id = ? ORDER BY exam_date ASC",
            (patient_id,)
        )
        return [dict(row) for row in cursor.fetchall()]

def get_all_lab_results_with_patient_info() -> List[Dict[str, Any]]:
    """Retrieves all lab results combined with patient info."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT lr.*, p.name as patient_name, p.gender as patient_gender
            FROM lab_results lr
            JOIN patients p ON lr.patient_id = p.id
            ORDER BY lr.exam_date DESC, p.name ASC
            """
        )
        return [dict(row) for row in cursor.fetchall()]
