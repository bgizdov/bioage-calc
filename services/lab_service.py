from datetime import datetime, date
from typing import Dict, Any, Optional, List
from phenoage_calc.db import save_result, get_all, get_latest, get_setting, set_setting, check_file_processed

class LabService:
    def save(
        self,
        file_name: str,
        exam_date: str,
        biomarkers: Dict[str, float],
        chronological_age_at_exam: float,
        calculated_phenoage: float,
        mortality_risk: float,
        age_acceleration: float,
    ) -> int:
        return save_result(
            file_name, exam_date, biomarkers, chronological_age_at_exam,
            calculated_phenoage, mortality_risk, age_acceleration
        )

    def get_all(self) -> List[Dict[str, Any]]:
        return get_all()

    def get_latest(self) -> Optional[Dict[str, Any]]:
        return get_latest()

    def check_processed(self, file_name: str) -> bool:
        return check_file_processed(file_name)

    def get_or_init_dob(self, parsed: Dict[str, Any]) -> Optional[str]:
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

    def calculate_age_at(self, dob: str, target_date: str) -> float:
        birth = date.fromisoformat(dob)
        target = date.fromisoformat(target_date)
        years = target.year - birth.year
        birthday_this_year = birth.replace(year=target.year)
        if target < birthday_this_year:
            years -= 1
        if years > 0:
            next_birthday = birthday_this_year.replace(year=target.year + 1) if target < birthday_this_year else birthday_this_year
            prev_birthday = birthday_this_year.replace(year=target.year - 1) if target < birthday_this_year else birthday_this_year.replace(year=birth.year + years)
            delta_full = (next_birthday - prev_birthday).days
            delta_elapsed = (target - prev_birthday).days
            if delta_full > 0:
                years += delta_elapsed / delta_full
        return round(years, 4)
