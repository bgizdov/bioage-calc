import re
import os
from typing import Dict, Any, Optional
from pdfminer.high_level import extract_pages
from pdfminer.layout import LTTextContainer

def parse_pdf_results(pdf_path: str) -> Optional[Dict[str, Any]]:
    """
    Parses lab results PDF using coordinate-based layout reconstruction.
    Returns:
        A dict with keys: 'patient_name', 'exam_date', 'biomarkers' (dict of found values).
        Or None if the file could not be parsed.
    """
    if not os.path.exists(pdf_path):
        return None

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
                                'x0': text_line.x0,
                                'y0': text_line.y0,
                                'x1': text_line.x1,
                                'y1': text_line.y1
                            })
            
            # Group by y-coordinate (tolerance of 5 points)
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
        biomarkers = {}
        
        # Analyte mapping configurations
        mapping = {
            'glucose': ['glucose', 'глюкоза', 'fasting glucose', 'fasting_glucose'],
            'creatinine': ['creatinine', 'креатинин'],
            'alp': ['af', 'alp', 'alkaline phosphatase', 'alkalinephosphatase', 'алкална фосфатаза', 'алкалнафосфатаза'],
            'wbc': ['wbc', 'wbc count', 'white blood cell', 'white blood cells', 'левкоцити'],
            'lymph_percent': ['lymph%', 'lymph %', 'lymphocyte %', 'lymphocytes %', 'лимфоцити%', 'лимфоцити %'],
            'mcv': ['mcv', 'среден обем на еритроцитите', 'среден обем'],
            'rdw': ['rdw-cv', 'rdw_cv', 'rdw', 'ширина на еритроцитното разпределение']
        }
        
        for lines in pages_reconstructed:
            for line in lines:
                line_str = " ".join([e['text'] for e in line])
                
                # Extract patient name
                if not patient_name and "patient:" in line_str.lower():
                    for el in line:
                        if "patient:" in el['text'].lower():
                            parts = el['text'].split(":", 1)
                            if len(parts) > 1 and parts[1].strip():
                                patient_name = parts[1].strip()
                                break
                    if not patient_name:
                        parts = line_str.split(":", 1)
                        if len(parts) > 1:
                            patient_name = parts[1].strip()
                            
                # Extract exam date
                if not exam_date and any(keyword in line_str.lower() for keyword in ["examination date", "examination dates", "lab. number"]):
                    date_match = re.search(r'(\d{2})\.(\d{2})\.(\d{4})', line_str)
                    if date_match:
                        day, month, year = date_match.groups()
                        exam_date = f"{year}-{month}-{day}"
                
                # Extract biomarkers from rows
                if len(line) >= 2:
                    first_text = line[0]['text'].strip().lower()
                    # Remove leading bullet points/dashes/spaces
                    first_text = re.sub(r'^[\s\-\•\*\-\xa0]+', '', first_text)
                    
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
                                    
        return {
            'patient_name': patient_name,
            'exam_date': exam_date,
            'biomarkers': biomarkers
        }
    except Exception:
        return None
