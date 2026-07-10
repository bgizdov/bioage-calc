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
        tot_cholesterol REAL, hdl REAL, ldl REAL, triglycerides REAL,
        hba1c REAL, bun REAL, alt REAL, uric_acid REAL, cystatin_c REAL,
        sbp REAL, hemoglobin REAL, platelets REAL,
        chronological_age_at_exam REAL,
        calculated_phenoage REAL,
        mortality_risk REAL,
        age_acceleration REAL,
        kdm_age REAL, kdm_acceleration REAL,
        extended_age REAL, extended_acceleration REAL, extended_confidence REAL,
        created_at TEXT NOT NULL
    )
"""

NEW_COLUMNS_LAB_RESULTS_V6 = [
    "tot_cholesterol REAL", "hdl REAL", "ldl REAL", "triglycerides REAL",
    "hba1c REAL", "bun REAL", "alt REAL", "uric_acid REAL", "cystatin_c REAL",
    "sbp REAL", "hemoglobin REAL", "platelets REAL",
    "kdm_age REAL", "kdm_acceleration REAL",
    "extended_age REAL", "extended_acceleration REAL", "extended_confidence REAL",
]

SETTINGS_SCHEMA = """
    CREATE TABLE IF NOT EXISTS settings (
        key TEXT PRIMARY KEY,
        value TEXT NOT NULL
    )
"""

FUNCTIONAL_RESULTS_SCHEMA = """
    CREATE TABLE IF NOT EXISTS functional_age_results (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        test_date TEXT UNIQUE NOT NULL,
        sex TEXT NOT NULL,
        pushups INTEGER,
        pushups_age REAL,
        sit_rise_score REAL,
        sit_rise_age REAL,
        whtr REAL,
        whtr_age REAL,
        grip_strength REAL,
        grip_age REAL,
        sit_and_reach REAL,
        sit_reach_age REAL,
        one_leg_stand REAL,
        one_leg_age REAL,
        reaction_time REAL,
        reaction_age REAL,
        functional_age REAL,
        unit_system TEXT NOT NULL DEFAULT 'metric',
        created_at TEXT NOT NULL
    )
"""

SCHEMA_VERSION = 6

def init_db():
    with get_db_connection() as conn:
        conn.execute(SETTINGS_SCHEMA)
        cursor = conn.execute("SELECT value FROM settings WHERE key = 'schema_version'")
        row = cursor.fetchone()
        version = int(row["value"]) if row else 0

        if version < SCHEMA_VERSION:
            if version == 5:
                for col_def in NEW_COLUMNS_LAB_RESULTS_V6:
                    try:
                        conn.execute(f"ALTER TABLE lab_results ADD COLUMN {col_def}")
                    except Exception:
                        pass
                try:
                    conn.execute("ALTER TABLE functional_age_results ADD COLUMN unit_system TEXT NOT NULL DEFAULT 'metric'")
                except Exception:
                    pass
            else:
                conn.execute("DROP TABLE IF EXISTS lab_results")
                conn.execute(LAB_RESULTS_SCHEMA)
                try:
                    conn.execute("ALTER TABLE functional_age_results ADD COLUMN unit_system TEXT NOT NULL DEFAULT 'metric'")
                except Exception:
                    conn.execute("DROP TABLE IF EXISTS functional_age_results")
                    conn.execute(FUNCTIONAL_RESULTS_SCHEMA)
            conn.execute("INSERT OR REPLACE INTO settings (key, value) VALUES ('schema_version', ?)", (str(SCHEMA_VERSION),))
            conn.commit()
        else:
            conn.execute(FUNCTIONAL_RESULTS_SCHEMA)

def save_result(
    file_name: str,
    file_hash: Optional[str],
    exam_date: str,
    biomarkers: Dict[str, float],
    chronological_age_at_exam: float,
    calculated_phenoage: float,
    mortality_risk: float,
    age_acceleration: float,
    *,
    tot_cholesterol=None, hdl=None, ldl=None, triglycerides=None,
    hba1c=None, bun=None, alt=None, uric_acid=None, cystatin_c=None,
    sbp=None, hemoglobin=None, platelets=None,
    kdm_age=None, kdm_acceleration=None,
    extended_age=None, extended_acceleration=None, extended_confidence=None,
) -> int:
    created_at = datetime.now().isoformat()
    with get_db_connection() as conn:
        cursor = conn.cursor()
        try:
            cursor.execute("""
                INSERT INTO lab_results (
                    file_name, file_hash, exam_date,
                    glucose, creatinine, alp, wbc, lymph_percent, mcv, rdw, albumin, crp,
                    tot_cholesterol, hdl, ldl, triglycerides, hba1c, bun, alt, uric_acid, cystatin_c,
                    sbp, hemoglobin, platelets,
                    chronological_age_at_exam, calculated_phenoage, mortality_risk, age_acceleration,
                    kdm_age, kdm_acceleration,
                    extended_age, extended_acceleration, extended_confidence,
                    created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                file_name, file_hash, exam_date,
                biomarkers.get("glucose"), biomarkers.get("creatinine"), biomarkers.get("alp"),
                biomarkers.get("wbc"), biomarkers.get("lymph_percent"), biomarkers.get("mcv"),
                biomarkers.get("rdw"), biomarkers.get("albumin"), biomarkers.get("crp"),
                tot_cholesterol, hdl, ldl, triglycerides,
                hba1c, bun, alt, uric_acid, cystatin_c,
                sbp, hemoglobin, platelets,
                chronological_age_at_exam, calculated_phenoage, mortality_risk, age_acceleration,
                kdm_age, kdm_acceleration,
                extended_age, extended_acceleration, extended_confidence,
                created_at,
            ))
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


def save_functional_result(
    test_date: str, sex: str,
    pushups=None, pushups_age=None,
    sit_rise_score=None, sit_rise_age=None,
    whtr=None, whtr_age=None,
    grip_strength=None, grip_age=None,
    sit_and_reach=None, sit_reach_age=None,
    one_leg_stand=None, one_leg_age=None,
    reaction_time=None, reaction_age=None,
    functional_age=None,
    unit_system="metric",
) -> int:
    created_at = datetime.now().isoformat()
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            """INSERT INTO functional_age_results (
                test_date, sex,
                pushups, pushups_age,
                sit_rise_score, sit_rise_age,
                whtr, whtr_age,
                grip_strength, grip_age,
                sit_and_reach, sit_reach_age,
                one_leg_stand, one_leg_age,
                reaction_time, reaction_age,
                functional_age, unit_system, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(test_date) DO UPDATE SET
                sex=excluded.sex,
                pushups=excluded.pushups, pushups_age=excluded.pushups_age,
                sit_rise_score=excluded.sit_rise_score, sit_rise_age=excluded.sit_rise_age,
                whtr=excluded.whtr, whtr_age=excluded.whtr_age,
                grip_strength=excluded.grip_strength, grip_age=excluded.grip_age,
                sit_and_reach=excluded.sit_and_reach, sit_reach_age=excluded.sit_reach_age,
                one_leg_stand=excluded.one_leg_stand, one_leg_age=excluded.one_leg_age,
                reaction_time=excluded.reaction_time, reaction_age=excluded.reaction_age,
                functional_age=excluded.functional_age,
                unit_system=excluded.unit_system,
                created_at=excluded.created_at""",
            (
                test_date, sex,
                pushups, pushups_age,
                sit_rise_score, sit_rise_age,
                whtr, whtr_age,
                grip_strength, grip_age,
                sit_and_reach, sit_reach_age,
                one_leg_stand, one_leg_age,
                reaction_time, reaction_age,
                functional_age, unit_system, created_at,
            )
        )
        conn.commit()
        return 1


def get_functional_all() -> List[Dict[str, Any]]:
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM functional_age_results ORDER BY test_date DESC")
        return [dict(row) for row in cursor.fetchall()]


def get_functional_latest() -> Optional[Dict[str, Any]]:
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM functional_age_results ORDER BY test_date DESC LIMIT 1")
        row = cursor.fetchone()
        return dict(row) if row else None
