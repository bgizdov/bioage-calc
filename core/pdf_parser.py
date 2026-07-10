import re
import os
from typing import Dict, Any, Optional, List
from pdfminer.high_level import extract_pages, extract_text
from pdfminer.layout import LTTextContainer

LayoutLine = List[Dict[str, Any]]

def _get_layout_lines(pdf_path: str) -> List[LayoutLine]:
    lines = []
    for page_layout in extract_pages(pdf_path):
        elements = []
        for element in page_layout:
            if isinstance(element, LTTextContainer):
                for text_line in element:
                    text = text_line.get_text().strip()
                    if text:
                        elements.append({
                            'text': text,
                            'x0': text_line.x0, 'y0': text_line.y0,
                        })
        elements.sort(key=lambda e: e['y0'], reverse=True)
        current_line = []
        last_y0 = None
        for el in elements:
            if last_y0 is None:
                current_line.append(el)
                last_y0 = el['y0']
            elif abs(el['y0'] - last_y0) < 5:
                current_line.append(el)
            else:
                current_line.sort(key=lambda e: e['x0'])
                lines.append(current_line)
                current_line = [el]
                last_y0 = el['y0']
        if current_line:
            current_line.sort(key=lambda e: e['x0'])
            lines.append(current_line)
    return lines

def _parse_date_from_line(text: str) -> Optional[str]:
    dt = re.search(r'(\d{2})\.(\d{2})\.(\d{4})', text)
    if dt:
        d, m, y = dt.groups()
        if 1 <= int(d) <= 31 and 1 <= int(m) <= 12:
            return f"{y}-{m}-{d}"
    dt = re.search(r'(\d{1,2})/(\d{1,2})/(\d{4})', text)
    if dt:
        m, d, y = dt.groups()
        if 1 <= int(m) <= 12 and 1 <= int(d) <= 31:
            return f"{y}-{m:0>2}-{d:0>2}"
    dt = re.search(r'(\d{2})\s+([A-Za-z]{3,9})\s+(\d{4})', text)
    if dt:
        from calendar import month_abbr
        day, mon_str, year = dt.groups()
        month_map = {m.lower(): i for i, m in enumerate(month_abbr) if m}
        mon = month_map.get(mon_str.lower()[:3])
        if mon and 1 <= int(day) <= 31:
            return f"{year}-{mon:02d}-{int(day):02d}"
    return None

def _detect_format(text: str) -> str:
    if "GENICA LAB" in text:
        return "C"
    if "Examination dates" in text and "Lab. Number" in text:
        return "A"
    if "JOYSTICK" in text or "Високочувствителен CRP" in text:
        return "B"
    if "DRLOGY" in text:
        return "D"
    if "**** HEMATOLOGY ****" in text and "****CHEMISTRY****" in text:
        return "E"
    if "University Medical Center" in text and "Complete Blood Count" in text:
        return "F"
    if "Labcorp" in text or "Laboratory Corporation" in text:
        return "G"
    return "A"

def _extract_from_format_a(pdf_path: str) -> Optional[Dict[str, Any]]:
    try:
        pages_reconstructed = [_get_layout_lines(pdf_path)]

        patient_name = None
        exam_date = None
        egn = None
        biomarkers = {}

        mapping = {
            'glucose': ['glucose', 'глюкоза'],
            'creatinine': ['creatinine', 'креатинин'],
            'alp': ['af', 'alp', 'alkaline phosphatase', 'алкална фосфатаза'],
            'wbc': ['wbc', 'white blood cell', 'левкоцити'],
            'lymph_percent': ['lymph%', 'lymph %', 'lymphocyte %', 'лимфоцити%'],
            'mcv': ['mcv', 'среден обем на еритроцитите'],
            'rdw': ['rdw-cv', 'rdw_cv', 'rdw', 'ширина на еритроцитното разпределение'],
            'crp': ['crp'],
        }

        for lines in pages_reconstructed:
            for line in lines:
                line_str = " ".join([e['text'] for e in line])
                ll = line_str.lower()

                if not patient_name and "patient:" in ll:
                    for el in line:
                        if "patient:" in el['text'].lower():
                            parts = el['text'].split(":", 1)
                            if len(parts) > 1 and parts[1].strip():
                                patient_name = parts[1].strip()
                                break

                if not exam_date:
                    dt = re.search(r'(\d{2})\.(\d{2})\.(\d{4})', line_str)
                    if dt:
                        day, month, year = dt.groups()
                        if 1 <= int(day) <= 31 and 1 <= int(month) <= 12:
                            exam_date = f"{year}-{month}-{day}"
                    if not exam_date:
                        dt = re.search(r'(\d{1,2})/(\d{1,2})/(\d{4})', line_str)
                        if dt and any(k in ll for k in ["examination date", "examination dates", "lab. number"]):
                            m, d, y = dt.groups()
                            if 1 <= int(m) <= 12 and 1 <= int(d) <= 31:
                                exam_date = f"{y}-{m:0>2}-{d:0>2}"

                if not egn:
                    eg = re.search(r'Personal No:\s*(\d{10})', line_str)
                    if eg:
                        egn = eg.group(1)

                if len(line) >= 2:
                    first_text = re.sub(r'^[\s\-\•\*\-\xa0]+', '', line[0]['text'].strip().lower())
                    for key, patterns in mapping.items():
                        if key in biomarkers:
                            continue
                        if any(pat == first_text or first_text.startswith(pat) for pat in patterns):
                            val_str = line[1]['text'].strip()
                            val_match = re.search(r'^\d+(\.\d+)?', val_str)
                            if val_match:
                                try:
                                    biomarkers[key] = float(val_match.group(0))
                                except ValueError:
                                    pass

        if "crp" in biomarkers:
            biomarkers["crp"] = round(biomarkers["crp"] / 10, 4)

        return {
            'patient_name': patient_name,
            'exam_date': exam_date,
            'biomarkers': biomarkers,
            'egn': egn,
            'dob': None,
            'age': None,
        }
    except Exception:
        return None

def _extract_from_format_b(pdf_path: str) -> Optional[Dict[str, Any]]:
    try:
        text = extract_text(pdf_path)
        lines = [l.strip() for l in text.split('\n') if l.strip()]

        patient_name = None
        egn = None
        age = None
        exam_date = None
        biomarkers = {}

        exclude_keywords = ["резултат", "единици", "бележка", "дата", "изследвал"]
        for i, line in enumerate(lines[:5]):
            if not patient_name:
                ll = line.lower()
                if any(k in ll for k in exclude_keywords):
                    continue
                cleaned = re.sub(r'^\d{2}\.\d{2}\.\d{4}\s*', '', line)
                if len(cleaned) > 10 and not re.match(r'^[\d\s\.\-:]+$', cleaned):
                    patient_name = cleaned
            if not egn:
                eg = re.search(r'ЕГН:\s*(\d{10})', line)
                if eg:
                    egn = eg.group(1)
            if not age:
                ag = re.search(r'Год:\s*(\d+)', line)
                if ag:
                    age = int(ag.group(1))
            if not exam_date:
                dt = re.search(r'(\d{2})\.(\d{2})\.(\d{4})', line)
                if dt and i < 3:
                    d, m, y = dt.groups()
                    exam_date = f"{y}-{m}-{d}"

        for i, line in enumerate(lines):
            ll = line.lower()
            if any(k in ll for k in ["високочувствителен crp", "hs crp", "hscrp", "crp (hs"]):
                for j in range(i + 1, min(i + 15, len(lines))):
                    if "mg/l" in lines[j].lower():
                        for k in range(max(i + 1, j - 3), j):
                            raw = lines[k].replace('\u25bc', '').replace('\u25b2', '').strip()
                            if re.match(r'^\d+(\.\d+)?$', raw):
                                biomarkers["crp"] = float(raw)
                                break
                        break

        if "crp" in biomarkers:
            biomarkers["crp"] = round(biomarkers["crp"] / 10, 4)

        return {
            'patient_name': patient_name,
            'exam_date': exam_date,
            'biomarkers': biomarkers,
            'egn': egn,
            'dob': None,
            'age': age,
        }
    except Exception:
        return None

def _extract_from_format_c(pdf_path: str) -> Optional[Dict[str, Any]]:
    try:
        text = extract_text(pdf_path)
        lines = [l.strip() for l in text.split('\n') if l.strip()]

        patient_name = None
        exam_date = None
        dob = None
        age = None
        biomarkers = {}

        for i, line in enumerate(lines):
            ll = line.lower()
            if not patient_name and ll == "пациент" and i + 1 < len(lines):
                patient_name = lines[i + 1]
            if not exam_date:
                dt = re.search(r'(\d{2})\.(\d{2})\.(\d{4})', line)
                if dt and "дата на резултат" in ll:
                    d, m, y = dt.groups()
                    exam_date = f"{y}-{m}-{d}"
            if not dob:
                dt = re.search(r'(\d{2})\.(\d{2})\.(\d{4})', line)
                if dt and "дата на раждане" in ll:
                    d, m, y = dt.groups()
                    dob = f"{y}-{m}-{d}"
            if not age:
                if "възраст" in ll and i + 1 < len(lines):
                    ag = re.search(r'(\d+)', lines[i + 1])
                    if ag:
                        age = int(ag.group(1))

        for i, line in enumerate(lines):
            ll = line.lower()
            if "глюкоза" in ll and "glucose" in ll:
                for j in range(i + 1, min(i + 20, len(lines))):
                    if re.match(r'^\d+(\.\d+)?$', lines[j]):
                        val = float(lines[j])
                        if 3 <= val <= 10:
                            biomarkers["glucose"] = val
                            break
            elif "албумин" in ll and "albumin" in ll:
                for j in range(i + 1, min(i + 20, len(lines))):
                    if re.match(r'^\d+(\.\d+)?$', lines[j]):
                        val = float(lines[j])
                        if 20 <= val <= 60:
                            biomarkers["albumin"] = val
                            break
            elif "алкална фосфатаза" in ll:
                for j in range(i + 1, min(i + 20, len(lines))):
                    if re.match(r'^\d+(\.\d+)?$', lines[j]):
                        val = float(lines[j])
                        if 20 <= val <= 200:
                            biomarkers["alp"] = val
                            break
            elif "hscrp" in ll or "високочувствителен" in ll:
                for j in range(i + 1, min(i + 20, len(lines))):
                    if "mg/l" in lines[j].lower():
                        for k in range(max(i + 1, j - 3), j):
                            if re.match(r'^\d+(\.\d+)?$', lines[k]):
                                val = float(lines[k])
                                if 0 < val <= 20:
                                    biomarkers["crp"] = round(val / 10, 4)
                                    break
                        break

        return {
            'patient_name': patient_name,
            'exam_date': exam_date,
            'biomarkers': biomarkers,
            'egn': None,
            'dob': dob,
            'age': age,
        }
    except Exception:
        return None

def _extract_from_drlogy(pdf_path: str) -> Optional[Dict[str, Any]]:
    try:
        lines = _get_layout_lines(pdf_path)

        patient_name = None
        exam_date = None
        biomarkers = {}

        for i, line in enumerate(lines):
            line_str = " ".join(e['text'] for e in line)
            ll = line_str.lower()

            if not exam_date:
                d = _parse_date_from_line(line_str)
                if d and ("collected on" in ll or "reported on" in ll):
                    exam_date = d

            if not patient_name and "age :" in ll:
                prev = lines[i - 1] if i > 0 else None
                if prev and prev[0]['text'].strip() not in ("", "www.drlogy.com"):
                    patient_name = prev[0]['text'].strip()

        is_cbc = False
        for line in lines:
            line_str = " ".join(e['text'] for e in line)
            if "complete blood count (cbc)" in line_str.lower():
                is_cbc = True
                break

        is_cmp = False
        for line in lines:
            line_str = " ".join(e['text'] for e in line)
            if "comprehensive metabolic panel (cmp)" in line_str.lower():
                is_cmp = True
                break

        if is_cbc:
            cbc_mapping = {
                'wbc': [r'Total WBC count\s+(\d+)'],
                'mcv': [r'Mean Corpuscular Volume \(MCV\)\s+(\d+\.?\d*)'],
                'rdw': [r'RDW\s+(\d+\.?\d*)'],
                'lymph_percent': [r'Lymphocytes\s+(\d+)'],
            }
            for line in lines:
                line_str = " ".join(e['text'] for e in line)
                for key, patterns in cbc_mapping.items():
                    if key in biomarkers:
                        continue
                    for pat in patterns:
                        m = re.search(pat, line_str)
                        if m:
                            biomarkers[key] = float(m.group(1))
                            break

            if "wbc" in biomarkers:
                biomarkers["wbc"] = round(biomarkers["wbc"] / 1000, 2)

        if is_cmp:
            for i, line in enumerate(lines):
                line_str = " ".join(e['text'] for e in line)
                ll = line_str.lower()

                if "albumin" in ll and "albumin" not in biomarkers:
                    for j in range(i, min(i + 3, len(lines))):
                        nxt = " ".join(e['text'] for e in lines[j])
                        m = re.search(r'(\d+\.?\d*)', nxt)
                        if m:
                            val = float(m.group(1))
                            if 1 <= val <= 6:
                                biomarkers["albumin"] = round(val * 10, 1)
                                break

                if "glucose" in ll and "glucose" not in biomarkers:
                    for j in range(i, min(i + 3, len(lines))):
                        nxt = " ".join(e['text'] for e in lines[j])
                        m = re.search(r'(\d+\.?\d*)', nxt)
                        if m:
                            val = float(m.group(1))
                            if 50 <= val <= 400:
                                biomarkers["glucose"] = round(val / 18, 2)
                                break

                if ("alkaline phosphatase" in ll or "alk.phosphatase" in ll) and "alp" not in biomarkers:
                    for j in range(i, min(i + 3, len(lines))):
                        nxt = " ".join(e['text'] for e in lines[j])
                        m = re.search(r'(\d+\.?\d*)', nxt)
                        if m:
                            val = float(m.group(1))
                            if 5 <= val <= 200:
                                biomarkers["alp"] = val
                                break

                if "creatinine" in ll and "creatinine" not in biomarkers:
                    for j in range(i, min(i + 3, len(lines))):
                        nxt = " ".join(e['text'] for e in lines[j])
                        m = re.search(r'(\d+\.?\d*)', nxt)
                        if m:
                            val = float(m.group(1))
                            if 0.2 <= val <= 3.0:
                                biomarkers["creatinine"] = round(val * 88.4, 1)
                                break

        return {
            'patient_name': patient_name,
            'exam_date': exam_date,
            'biomarkers': biomarkers,
            'egn': None,
            'dob': None,
            'age': None,
        }
    except Exception:
        return None


def _extract_from_ec3(pdf_path: str) -> Optional[Dict[str, Any]]:
    try:
        lines = _get_layout_lines(pdf_path)

        exam_date = None
        biomarkers = {}

        for line in lines:
            line_str = " ".join(e['text'] for e in line)

            if not exam_date:
                d = _parse_date_from_line(line_str)
                if d:
                    exam_date = d

        in_hematology = False
        in_chemistry = False

        for line in lines:
            line_str = " ".join(e['text'] for e in line)
            ll = line_str.lower()

            if "**** hematology ****" in ll:
                in_hematology = True
                in_chemistry = False
                continue
            if "****chemistry****" in ll:
                in_hematology = False
                in_chemistry = True
                continue

            if len(line) >= 2:
                first = line[0]['text'].strip()
                second = line[1]['text'].strip()

                if in_hematology:
                    if first == "WBC" and "wbc" not in biomarkers:
                        m = re.search(r'(\d+\.?\d*)', second)
                        if m:
                            biomarkers["wbc"] = float(m.group(1))
                    elif first == "MCV" and "mcv" not in biomarkers:
                        m = re.search(r'(\d+\.?\d*)', second)
                        if m:
                            biomarkers["mcv"] = float(m.group(1))
                    elif first == "RDW" and "rdw" not in biomarkers:
                        m = re.search(r'(\d+\.?\d*)', second)
                        if m:
                            biomarkers["rdw"] = float(m.group(1))
                    elif "LYMPHOCYTES %" in line_str and "lymph_percent" not in biomarkers:
                        m = re.search(r'(\d+\.?\d*)', second)
                        if m:
                            biomarkers["lymph_percent"] = float(m.group(1))

                if in_chemistry:
                    if first == "ALBUMIN" and "albumin" not in biomarkers:
                        m = re.search(r'(\d+\.?\d*)', second)
                        if m:
                            val = float(m.group(1))
                            if 2 <= val <= 6:
                                biomarkers["albumin"] = round(val * 10, 1)
                    elif first == "GLUCOSE" and "glucose" not in biomarkers:
                        m = re.search(r'(\d+\.?\d*)', second)
                        if m:
                            val = float(m.group(1))
                            if 50 <= val <= 400:
                                biomarkers["glucose"] = round(val / 18, 2)
                    elif first in ("CREATININE SERUM", "CREATININE") and "creatinine" not in biomarkers:
                        m = re.search(r'(\d+\.?\d*)', second)
                        if m:
                            val = float(m.group(1))
                            if 0.2 <= val <= 3.0:
                                biomarkers["creatinine"] = round(val * 88.4, 1)
                    elif first == "ALK.PHOSPHATASE" and "alp" not in biomarkers:
                        m = re.search(r'(\d+\.?\d*)', second)
                        if m:
                            val = float(m.group(1))
                            if 5 <= val <= 200:
                                biomarkers["alp"] = val

        return {
            'patient_name': None,
            'exam_date': exam_date,
            'biomarkers': biomarkers,
            'egn': None,
            'dob': None,
            'age': None,
        }
    except Exception:
        return None


def _extract_from_umc(pdf_path: str) -> Optional[Dict[str, Any]]:
    try:
        lines = _get_layout_lines(pdf_path)

        patient_name = None
        exam_date = None
        biomarkers = {}

        for line in lines:
            line_str = " ".join(e['text'] for e in line)
            ll = line_str.lower()

            if not patient_name and "name:" in ll:
                for idx, el in enumerate(line):
                    if patient_name:
                        break
                    t = el['text'].strip()
                    if t.lower().startswith("name:"):
                        parts = t.split(":", 1)
                        if len(parts) > 1 and parts[1].strip():
                            patient_name = parts[1].strip()
                        elif idx + 1 < len(line):
                            val = line[idx + 1]['text'].strip()
                            if val and not val.startswith(("DOB", "Age", "Patient")):
                                patient_name = val

            if not exam_date:
                d = _parse_date_from_line(line_str)
                if d:
                    exam_date = d

        for line in lines:
            if len(line) >= 2:
                first = line[0]['text'].strip()
                second = line[1]['text'].strip()
                ll = first.lower()

                if "white blood cell" in ll and "wbc" not in biomarkers:
                    m = re.search(r'(\d+\.?\d*)', second)
                    if m:
                        biomarkers["wbc"] = float(m.group(1))
                elif "mean cell volume" in ll and "mcv" not in biomarkers:
                    m = re.search(r'(\d+\.?\d*)', second)
                    if m:
                        biomarkers["mcv"] = float(m.group(1))
                elif "red cell dist width" in ll and "rdw" not in biomarkers:
                    m = re.search(r'(\d+\.?\d*)', second)
                    if m:
                        biomarkers["rdw"] = float(m.group(1))
                elif "lymphocyte" in ll and "lymph" in ll and "lymph_percent" not in biomarkers:
                    m = re.search(r'(\d+\.?\d*)', second)
                    if m:
                        val = float(m.group(1))
                        if val <= 100:
                            biomarkers["lymph_percent"] = val

        return {
            'patient_name': patient_name,
            'exam_date': exam_date,
            'biomarkers': biomarkers,
            'egn': None,
            'dob': None,
            'age': None,
        }
    except Exception:
        return None


def _extract_from_labcorp(pdf_path: str) -> Optional[Dict[str, Any]]:
    try:
        lines = _get_layout_lines(pdf_path)

        patient_name = None
        exam_date = None
        biomarkers = {}

        for line in lines:
            line_str = " ".join(e['text'] for e in line)
            ll = line_str.lower()

            if not exam_date:
                d = _parse_date_from_line(line_str)
                if d and ("collected" in ll or "reported" in ll or "received" in ll):
                    exam_date = d

        if not exam_date:
            for line in lines:
                line_str = " ".join(e['text'] for e in line)
                d = _parse_date_from_line(line_str)
                if d:
                    exam_date = d
                    break

        for line in lines:
            line_str = " ".join(e['text'] for e in line)
            if len(line) >= 2:
                first = line[0]['text'].strip()
                second = line[1]['text'].strip()
                first_lower = first.lower()

                if "wbc" in first_lower and "wbc" not in biomarkers and "immature" not in first_lower:
                    m = re.search(r'(\d+\.?\d*)', second)
                    if m:
                        biomarkers["wbc"] = float(m.group(1))
                elif "mcv" in first_lower and "mcv" not in biomarkers:
                    m = re.search(r'(\d+\.?\d*)', second)
                    if m:
                        biomarkers["mcv"] = float(m.group(1))
                elif "rdw" in first_lower and "rdw" not in biomarkers:
                    m = re.search(r'(\d+\.?\d*)', second)
                    if m:
                        biomarkers["rdw"] = float(m.group(1))
                elif "lymphs" in first_lower and "lymph_percent" not in biomarkers:
                    m = re.search(r'(\d+\.?\d*)', second)
                    if m:
                        val = float(m.group(1))
                        if val <= 100:
                            biomarkers["lymph_percent"] = val

        return {
            'patient_name': patient_name,
            'exam_date': exam_date,
            'biomarkers': biomarkers,
            'egn': None,
            'dob': None,
            'age': None,
        }
    except Exception:
        return None


def parse_pdf_results(pdf_path: str) -> Optional[Dict[str, Any]]:
    if not os.path.exists(pdf_path):
        return None
    try:
        text = extract_text(pdf_path)
        fmt = _detect_format(text)
        if fmt == "B":
            return _extract_from_format_b(pdf_path)
        elif fmt == "C":
            return _extract_from_format_c(pdf_path)
        elif fmt == "D":
            return _extract_from_drlogy(pdf_path)
        elif fmt == "E":
            return _extract_from_ec3(pdf_path)
        elif fmt == "F":
            return _extract_from_umc(pdf_path)
        elif fmt == "G":
            return _extract_from_labcorp(pdf_path)
        else:
            return _extract_from_format_a(pdf_path)
    except Exception:
        return None
