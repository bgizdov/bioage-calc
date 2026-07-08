import re
import os
from typing import Dict, Any, Optional
from pdfminer.high_level import extract_pages, extract_text
from pdfminer.layout import LTTextContainer

def _detect_format(text: str) -> str:
    if "GENICA LAB" in text:
        return "C"
    if "Examination dates" in text and "Lab. Number" in text:
        return "A"
    if "JOYSTICK" in text or "Високочувствителен CRP" in text:
        return "B"
    return "A"

def _extract_from_format_a(pdf_path: str) -> Optional[Dict[str, Any]]:
    try:
        pages_reconstructed = []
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
                                'x1': text_line.x1, 'y1': text_line.y1
                            })
            elements.sort(key=lambda e: e['y0'], reverse=True)
            lines = []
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
            pages_reconstructed.append(lines)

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
        else:
            return _extract_from_format_a(pdf_path)
    except Exception:
        return None
