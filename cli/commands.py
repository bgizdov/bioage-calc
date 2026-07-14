import os
import glob
import hashlib
import click
from datetime import datetime, date
from rich.console import Console
from rich.prompt import Prompt, FloatPrompt, Confirm
from rich.panel import Panel
from rich.table import Table

from core.db import init_db, get_setting, set_setting, get_or_init_dob, save_result, get_all, get_latest, save_functional_result, get_functional_all, get_functional_latest
from core.pdf_parser import parse_pdf_results
from core.calculator import calculate_phenoage, expected_death_age, calculate_age_at
from core.functional_age import calculate_functional_age
from core.biological_age.coordinator import create_default_coordinator

console = Console()

PUBMED_LINK = "https://pubmed.ncbi.nlm.nih.gov/29676998/"

KDM_PUBMED_LINK = "https://pubmed.ncbi.nlm.nih.gov/16318865/"
FUNCTIONAL_REF_LINK = "https://blueprint.bryanjohnson.com/blogs/news/test-your-biological-age-for-0"

DISCLAIMER_TEXT = (
    "[bold yellow]DISCLAIMER:[/bold yellow] This tool is for educational and research purposes "
    "only. It is NOT intended to provide medical advice, diagnosis, or treatment.\n\n"
    f"PhenoAge Reference: [link={PUBMED_LINK}]{PUBMED_LINK}[/link]\n"
    f"KDM Reference: [link={KDM_PUBMED_LINK}]{KDM_PUBMED_LINK}[/link]\n"
    f"Functional Age Reference: [link={FUNCTIONAL_REF_LINK}]{FUNCTIONAL_REF_LINK}[/link]"
)

INFO_TEXT = (
    "[bold cyan]What is PhenoAge?[/bold cyan]\n\n"
    "PhenoAge is a biological age measure developed by Dr. Morgan Levine and colleagues (2018). "
    "Unlike chronological age, PhenoAge estimates physiological age based on clinical biomarkers.\n\n"
    "[bold cyan]Required Inputs (Levine 2018 paper units):[/bold cyan]\n"
    "\u2022 Albumin (g/L)  \u2022 Creatinine (umol/L)  \u2022 Glucose (mmol/L)\n"
    "\u2022 CRP (mg/dL)  \u2022 Lymphocyte %  \u2022 MCV (fL)\n"
    "\u2022 RDW (%)  \u2022 ALP (U/L)  \u2022 WBC (10\u00b3/\u00b5L)\n\n"
    "[bold cyan]Interpretation:[/bold cyan]\n"
    "\u2022 [green]PhenoAge < Chronological Age:[/green] Younger biological profile\n"
    "\u2022 [red]PhenoAge > Chronological Age:[/red] Accelerated physiological aging\n"
    "\u2022 [white]PhenoAge Acceleration:[/white] Difference (PhenoAge - Chronological Age)"
)


@click.group()
def main():
    """BioAge Calculator CLI — Parse lab reports, store results, and calculate biological and functional age."""
    init_db()


@main.command()
@click.argument('directory', default='./input', type=click.Path(exists=True, file_okay=False, dir_okay=True))
def scan(directory):
    """Scan a directory for lab result PDFs and calculate all biological age models."""
    console.print(Panel.fit("[bold green]Starting Input Directory Scan[/bold green]", subtitle="BioAge CLI"))

    pdf_pattern = os.path.join(directory, "*.pdf")
    pdf_files = glob.glob(pdf_pattern)

    if not pdf_files:
        console.print(f"[bold red]No PDF files found in:[/bold red] {directory}")
        return

    console.print(f"Found [bold cyan]{len(pdf_files)}[/bold cyan] PDF file(s).")

    dob = get_setting("date_of_birth")

    biomarker_handlers = [
        ("glucose", "Glucose (mmol/L)", 5.5),
        ("creatinine", "Creatinine (umol/L)", 80.0),
        ("alp", "ALP (U/L)", 70.0),
        ("wbc", "WBC (10\u00b3/\u00b5L)", 5.5),
        ("lymph_percent", "Lymphocyte %", 30.0),
        ("mcv", "MCV (fL)", 90.0),
        ("rdw", "RDW (%)", 13.0),
        ("albumin", "Albumin (g/L)", 45.0),
        ("crp", "CRP (mg/dL)", 0.1),
    ]
    handler_map = {k: (l, d) for k, l, d in biomarker_handlers}

    parsed = []
    file_hashes = {}
    for pdf_path in pdf_files:
        file_name = os.path.basename(pdf_path)
        with open(pdf_path, "rb") as f:
            file_hashes[file_name] = hashlib.sha256(f.read()).hexdigest()
        console.print(f"\n[bold magenta]==================================================")
        console.print(f"Scanning: [bold white]{file_name}[/bold white]")

        res = parse_pdf_results(pdf_path)
        if not res:
            console.print(f"[red]Failed to parse '{file_name}'.[/red]")
            continue

        console.print(f"  Patient: [bold cyan]{res.get('patient_name', 'Unknown')}[/bold cyan]")
        console.print(f"  Date:    [bold cyan]{res.get('exam_date', 'None')}[/bold cyan]")

        pdf_biomarkers = res.get("biomarkers", {})
        found_keys = list(pdf_biomarkers.keys())
        console.print(f"  Found:   {', '.join(found_keys) if found_keys else '[yellow]none[/yellow]'}")

        if not dob:
            dob = get_or_init_dob(res)

        parsed.append({"file_name": file_name, "exam_date": res.get("exam_date"), "biomarkers": pdf_biomarkers})

    if not parsed:
        console.print("[bold red]No PDFs could be parsed.[/bold red]")
        return

    if not dob:
        dob_str = Prompt.ask("Enter date of birth (YYYY-MM-DD)")
        try:
            date.fromisoformat(dob_str)
            set_setting("date_of_birth", dob_str)
            dob = dob_str
        except ValueError:
            console.print("[red]Invalid date format.[/red]")
            return

    from collections import defaultdict
    import re

    groups = defaultdict(list)
    for entry in parsed:
        d = entry["exam_date"]
        if not d:
            m = re.search(r'(\d{2})\.(\d{2})\.(\d{4})', entry["file_name"])
            if m:
                d = f"{m.group(3)}-{m.group(2)}-{m.group(1)}"
        groups[d].append(entry)

    console.print(f"\n[bold cyan]Found {len(groups)} exam date(s):[/bold cyan]")
    sorted_dates = sorted(groups, key=lambda x: x or "0000")
    for g in sorted_dates:
        if g:
            console.print(f"  [cyan]{g}[/cyan] — {len(groups[g])} PDF(s)")
        else:
            console.print(f"  [yellow]Unknown[/yellow] — {len(groups[g])} PDF(s)")
            for e in groups[g]:
                console.print(f"    [dim]{e['file_name']}[/dim]")

    pool = {}
    for d in sorted(groups, key=lambda x: x or "0000", reverse=True):
        for e in groups[d]:
            for key, val in e["biomarkers"].items():
                if key in handler_map and key not in pool:
                    pool[key] = val

    sbp_val = None
    if "sbp" not in pool:
        sbp_val = FloatPrompt.ask("  SBP - Systolic BP (mmHg)", default=120.0)
        pool["sbp"] = sbp_val

    for exam_date in sorted_dates:
        entries = groups[exam_date]
        if not exam_date:
            exam_date = Prompt.ask(f"Enter exam date (YYYY-MM-DD)", default=datetime.today().strftime("%Y-%m-%d"))

        console.print(f"\n[bold magenta]--- Exam: {exam_date} ---[/bold magenta]")

        bm = {}
        for e in entries:
            for key, val in e["biomarkers"].items():
                if key not in bm:
                    bm[key] = val

        for key in handler_map:
            if key not in bm and key in pool:
                bm[key] = pool[key]

        if sbp_val is not None and "sbp" not in bm:
            bm["sbp"] = sbp_val

        console.print(f"[bold cyan]Biomarkers:[/bold cyan]")
        parsed_keys = {k for e in entries for k in e["biomarkers"]}
        for key, val in bm.items():
            if key in handler_map:
                label, _ = handler_map[key]
            else:
                label = key.replace("_", " ").title()
            mark = "[green]\u2713[/green]" if key in parsed_keys else "[yellow]~[/yellow]"
            console.print(f"  {mark} {label}: {val}")

        missing = [item for item in biomarker_handlers if item[0] not in bm]
        if missing:
            console.print(f"[bold yellow]Enter missing values:[/bold yellow]")
            for key, label, default in missing:
                bm[key] = FloatPrompt.ask(f"  {label}", default=default)

        chronological_age = calculate_age_at(dob, exam_date)
        console.print(f"Chronological Age: [bold cyan]{chronological_age:.2f}[/bold cyan] years")

        calc = calculate_phenoage(chronological_age, bm)

        coordinator = create_default_coordinator()
        all_results = coordinator.run_all(chronological_age, bm)

        date_hash = hashlib.sha256("".join(sorted(
            file_hashes[e["file_name"]] for e in entries
        )).encode()).hexdigest()
        kdm_res = all_results.get("KDM", {})
        ext_res = all_results.get("Extended", {})
        extra_keys = ["tot_cholesterol","hdl","ldl","triglycerides","hba1c","bun","alt","uric_acid","cystatin_c","sbp","hemoglobin","platelets"]
        saved = save_result(
            f"scan_{exam_date}", date_hash, exam_date, bm,
            chronological_age, calc["phenoage"], calc["mortality_risk"], calc["age_acceleration"],
            **{k: bm.get(k) for k in extra_keys},
            kdm_age=kdm_res.get("kdm_age") if not kdm_res.get("skipped") else None,
            kdm_acceleration=kdm_res.get("age_acceleration") if not kdm_res.get("skipped") else None,
            extended_age=ext_res.get("extended_age") if not ext_res.get("skipped") and ext_res.get("extended_age") is not None else None,
            extended_acceleration=ext_res.get("age_acceleration") if not ext_res.get("skipped") and ext_res.get("extended_age") is not None else None,
            extended_confidence=ext_res.get("confidence") if not ext_res.get("skipped") and ext_res.get("extended_age") is not None else None,
        )
        if saved == -1:
            console.print(f"[yellow]Already recorded. Skipped.[/yellow]")
        else:
            model_lines = []
            for model_name in coordinator.model_names:
                mr = all_results[model_name]
                if mr["skipped"]:
                    model_lines.append(f"{model_name}:    [dim]{mr['skip_reason']}[/dim]")
                else:
                    if model_name == "PhenoAge":
                        model_lines.append(f"PhenoAge:     {mr['phenoage']:.2f}y  (accel: {mr['age_acceleration']:+.2f}y,  mort: {mr['mortality_risk']*100:.2f}%)")
                    elif model_name == "KDM":
                        warn = " [yellow]⚠ not all needed data provided[/yellow]" if mr.get("confidence", 1.0) < 1.0 else ""
                        model_lines.append(f"KDM:          {mr['kdm_age']:.2f}y  (accel: {mr['age_acceleration']:+.2f}y{warn})")
                    elif model_name == "Extended":
                        if mr["extended_age"] is not None:
                            model_lines.append(f"Extended:     {mr['extended_age']:.2f}y  (accel: {mr['age_acceleration']:+.2f}y,  conf: {mr['confidence']:.2f})")
                        else:
                            model_lines.append(f"Extended:     [dim]{mr['skip_reason']}[/dim]")

            model_text = "\n".join(model_lines)
            result_text = (
                f"Exam Date:    {exam_date}\n"
                f"Chron. Age:   {chronological_age:.2f} years\n"
                f"\n{model_text}\n"
            )
            console.print(Panel(result_text, title=f"[bold green]Biological Age Results ({exam_date})[/bold green]"))

    console.print("\n[bold green]Scan complete![/bold green] Use [bold yellow]report[/bold yellow] to view history.")


@main.command()
def report():
    """Display report of all lab results."""
    results = get_all()
    latest = get_latest()
    dob = get_setting("date_of_birth")

    coordinator = create_default_coordinator()

    extra_bm_keys = ["tot_cholesterol","hdl","ldl","triglycerides","hba1c","bun","alt","uric_acid","cystatin_c","sbp","hemoglobin","platelets"]
    all_bm_keys = ["albumin","creatinine","glucose","crp","lymph_percent","mcv","rdw","alp","wbc"] + extra_bm_keys

    def _get_bm(row):
        bm = {
            "albumin": row["albumin"], "creatinine": row["creatinine"],
            "glucose": row["glucose"], "crp": row["crp"],
            "lymph_percent": row["lymph_percent"], "mcv": row["mcv"],
            "rdw": row["rdw"], "alp": row["alp"], "wbc": row["wbc"],
        }
        for k in extra_bm_keys:
            v = row.get(k)
            if v is not None:
                bm[k] = v
        return bm

    def _run_coordinator(age, bm):
        return coordinator.run_all(age, bm)

    today_age = None
    current = None
    current_models = {}
    future = None
    future_models = {}
    future_age = None
    future20 = None
    future20_models = {}
    future20_age = None
    death_age = None

    merged_bm = {}
    if results:
        for e in sorted(results, key=lambda x: x["exam_date"]):
            for k, v in _get_bm(e).items():
                if v is not None:
                    merged_bm[k] = v

    if latest and dob:
        today_str = datetime.today().strftime("%Y-%m-%d")
        today_age = calculate_age_at(dob, today_str)
        bm = _get_bm(latest)
        for k, v in merged_bm.items():
            if k not in bm:
                bm[k] = v
        current_models = _run_coordinator(today_age, bm)
        current = current_models.get("PhenoAge", {})
        future_age = today_age + 10
        future_models = _run_coordinator(future_age, bm)
        future = future_models.get("PhenoAge", {})
        future20_age = today_age + 20
        future20_models = _run_coordinator(future20_age, bm)
        future20 = future20_models.get("PhenoAge", {})

    all_vals = []
    if results:
        for e in results:
            all_vals.append(e["chronological_age_at_exam"])
            all_vals.append(e["calculated_phenoage"])
    if current and not current.get("skipped"):
        all_vals.append(today_age)
        all_vals.append(current["phenoage"])
    if future and not future.get("skipped"):
        all_vals.append(future_age)
        all_vals.append(future["phenoage"])
    if future20 and not future20.get("skipped"):
        all_vals.append(future20_age)
        all_vals.append(future20["phenoage"])

    max_val = max(all_vals) * 1.15 + 5 if all_vals else 100
    bar_width = 24

    def bar(val, max_v, color):
        filled = int((val / max_v) * bar_width)
        return f"[{color}]{'█' * filled}{'░' * (bar_width - filled)}[/{color}]"

    death_age = expected_death_age(_get_bm(latest)) if latest and dob else None

    if latest:
        latest_bm = _get_bm(latest)
        for k, v in merged_bm.items():
            if k not in latest_bm:
                latest_bm[k] = v

        ref_ranges = {
            "albumin": (45, 52, 35, 52),
            "creatinine": (70, 95, 59, 104),
            "glucose": (4.0, 5.6, 3.9, 6.1),
            "crp": (None, 0.1, None, 0.3),
            "lymph_percent": (25, 35, 20, 40),
            "mcv": (85, 95, 80, 100),
            "rdw": (11.5, 13.5, 11.5, 14.5),
            "alp": (40, 100, 30, 120),
            "wbc": (4.5, 8.5, 4.0, 10.0),
            "tot_cholesterol": (None, 5.0, None, 5.2),
            "hdl": (1.3, None, 1.0, None),
            "ldl": (None, 2.6, None, 3.0),
            "triglycerides": (None, 1.5, None, 1.7),
            "hba1c": (None, 5.3, None, 5.7),
            "bun": (3.5, 7.0, 2.8, 8.0),
            "alt": (None, 30, None, 40),
            "uric_acid": (200, 380, 200, 430),
            "cystatin_c": (0.5, 1.0, 0.5, 1.2),
            "sbp": (None, 120, None, 130),
            "hemoglobin": (135, 175, 130, 180),
            "platelets": (150, 350, 150, 400),
        }

        def _fmt_range(r):
            lo_opt, hi_opt, lo_norm, hi_norm = r
            parts = []
            if lo_norm is not None and hi_norm is not None:
                parts.append(f"{lo_norm}–{hi_norm}")
            elif lo_norm is not None:
                parts.append(f">{lo_norm}")
            elif hi_norm is not None:
                parts.append(f"<{hi_norm}")
            if lo_opt is not None or hi_opt is not None:
                opt_parts = []
                if lo_opt is not None:
                    opt_parts.append(f">{lo_opt}")
                if hi_opt is not None:
                    opt_parts.append(f"<{hi_opt}")
                if opt_parts:
                    parts.append(f"[dim]({' '.join(opt_parts)})[/dim]")
            return " ".join(parts)

        def _bm_color(key, val):
            r = ref_ranges.get(key)
            if not r:
                return "white"
            lo_opt, hi_opt, lo_norm, hi_norm = r
            if lo_opt is not None and val < lo_opt:
                return "red" if lo_norm is not None and val < lo_norm else "yellow"
            if hi_opt is not None and val > hi_opt:
                return "red" if hi_norm is not None and val > hi_norm else "yellow"
            return "green"

        labels = [
            ("albumin", "Albumin", "g/L"), ("creatinine", "Creatinine", "umol/L"),
            ("glucose", "Glucose", "mmol/L"), ("crp", "CRP", "mg/dL"),
            ("lymph_percent", "Lymphocyte", "%"), ("mcv", "MCV", "fL"),
            ("rdw", "RDW", "%"), ("alp", "ALP", "U/L"), ("wbc", "WBC", r"10^3/µL"),
            ("tot_cholesterol", "Tot. Chol.", "mmol/L"), ("hdl", "HDL", "mmol/L"),
            ("ldl", "LDL", "mmol/L"), ("triglycerides", "Triglycerides", "mmol/L"),
            ("hba1c", "HbA1c", "%"), ("bun", "BUN", "mmol/L"),
            ("alt", "ALT", "U/L"), ("uric_acid", "Uric Acid", "µmol/L"),
            ("cystatin_c", "Cystatin C", "mg/L"), ("sbp", "SBP", "mmHg"),
            ("hemoglobin", "Hemoglobin", "g/dL"), ("platelets", "Platelets", r"10^3/µL"),
        ]
        btable = Table(show_header=False, border_style="dim", box=None, padding=(0, 2))
        btable.add_column("Name", style="cyan")
        btable.add_column("Value", justify="right")
        btable.add_column("Unit", style="dim")
        btable.add_column("Ref. Range", style="white")
        for k, name, unit in labels:
            if k in latest_bm and latest_bm[k] is not None:
                color = _bm_color(k, latest_bm[k])
                range_str = _fmt_range(ref_ranges.get(k, (None, None, None, None))) if k in ref_ranges else ""
                btable.add_row(name, f"[{color}]{latest_bm[k]}[/{color}]", unit, range_str)

        if current and not current.get("skipped"):
            ac = "red" if current["age_acceleration"] > 0 else "green"
            sgn = "+" if current["age_acceleration"] > 0 else ""
            kdm_val = current_models.get("KDM", {}).get("kdm_age")
            kdm_conf = current_models.get("KDM", {}).get("confidence")
            ext_val = current_models.get("Extended", {}).get("extended_age")
            func_latest = get_functional_latest()
            func_age = func_latest["functional_age"] if func_latest else None
            summary_parts = [
                f"Chron.Age: [bold]{today_age:.1f}[/bold] yrs",
                f"PhenoAge: [bold]{current['phenoage']:.1f}[/bold] yrs",
                f"Accel: [{ac}]{sgn}{current['age_acceleration']:.1f}[/{ac}]",
                f"Mortality: {current['mortality_risk'] * 100:.1f}%",
            ]
            if kdm_val is not None:
                kdm_label = f"KDM: [bold]{kdm_val:.1f}[/bold] yrs"
                if kdm_conf is not None and kdm_conf < 1.0:
                    kdm_label = f"KDM: [bold]{kdm_val:.1f}[/bold] yrs [yellow]⚠[/yellow]"
                summary_parts.append(kdm_label)
            if ext_val is not None:
                summary_parts.append(f"Ext: [bold]{ext_val:.1f}[/bold] yrs")
            if func_age is not None:
                summary_parts.append(f"Func: [bold]{func_age:.1f}[/bold] yrs")
            summary = Panel.fit(
                "  ".join(summary_parts),
                title="[bold cyan]Today's Biological Age[/bold cyan]"
            )
            console.print(summary)

        console.print(Panel(
            btable,
            title="[bold cyan]Latest Biomarkers[/bold cyan]"
        ))

    if results:
        table = Table(
            title="Biological Age Progression",
            header_style="bold magenta", border_style="dim",
        )
        table.add_column("Date", style="cyan", width=11)
        table.add_column("Chrono", justify="right", width=6)
        table.add_column("Pheno", justify="right", width=5)
        table.add_column("Accel", justify="right", width=5)
        table.add_column("KDM", justify="right", width=5)
        table.add_column("Ext", justify="right", width=5)
        table.add_column("Bar", no_wrap=True)

        def add_row(t, label, chron, pheno, accel, kdm_val=None, ext_val=None, kdm_confidence=None):
            ac = "red" if accel > 0 else "green"
            as_ = "+" if accel > 0 else ""
            cb = bar(chron, max_val, "cyan")
            kdm_str = f"{kdm_val:.1f}" if kdm_val is not None else "[dim]-[/dim]"
            t.add_row(
                label,
                f"{chron:.1f}",
                f"{pheno:.1f}",
                f"[{ac}]{as_}{accel:.1f}[/{ac}]",
                kdm_str,
                f"{ext_val:.1f}" if ext_val is not None else "[dim]-[/dim]",
                f"{cb} [magenta]{pheno:.1f}[/magenta]",
            )

        sorted_r = sorted(results, key=lambda x: x["exam_date"])
        kdm_confs = set()
        cf_bm = {}
        for e in sorted_r:
            row_bm = _get_bm(e)
            for k in all_bm_keys:
                if k not in row_bm and k in cf_bm:
                    row_bm[k] = cf_bm[k]
            for k, v in row_bm.items():
                if v is not None:
                    cf_bm[k] = v
            row_models = _run_coordinator(e["chronological_age_at_exam"], row_bm)
            kdm_v = row_models.get("KDM", {}).get("kdm_age")
            kdm_c = row_models.get("KDM", {}).get("confidence")
            ext_v = row_models.get("Extended", {}).get("extended_age")
            add_row(table, e["exam_date"], e["chronological_age_at_exam"],
                    e["calculated_phenoage"], e["age_acceleration"],
                    kdm_val=kdm_v, ext_val=ext_v, kdm_confidence=kdm_c)

        ckdm_c = fkdm_c = f20kdm_c = None
        if current and not current.get("skipped"):
            ckdm = current_models.get("KDM", {}).get("kdm_age")
            ckdm_c = current_models.get("KDM", {}).get("confidence")
            cext = current_models.get("Extended", {}).get("extended_age")
            add_row(table, "[bold]Today[/bold]", today_age, current["phenoage"],
                    current["age_acceleration"], kdm_val=ckdm, ext_val=cext, kdm_confidence=ckdm_c)

        if future and not future.get("skipped"):
            fkdm = future_models.get("KDM", {}).get("kdm_age")
            fkdm_c = future_models.get("KDM", {}).get("confidence")
            fext = future_models.get("Extended", {}).get("extended_age")
            add_row(table, "[bold]+10y[/bold]", future_age, future["phenoage"],
                    future["age_acceleration"], kdm_val=fkdm, ext_val=fext, kdm_confidence=fkdm_c)

        if future20 and not future20.get("skipped"):
            f20kdm = future20_models.get("KDM", {}).get("kdm_age")
            f20kdm_c = future20_models.get("KDM", {}).get("confidence")
            f20ext = future20_models.get("Extended", {}).get("extended_age")
            add_row(table, "[bold]+20y[/bold]", future20_age, future20["phenoage"],
                    future20["age_acceleration"], kdm_val=f20kdm, ext_val=f20ext, kdm_confidence=f20kdm_c)

        console.print(table)
        if ckdm_c is not None and ckdm_c < 1.0:
            console.print(f"[yellow]⚠ KDM: not all needed data provided[/yellow]")
        if death_age:
            console.print(f"[dim]Exp. death age (biomarkers held constant): {death_age:.1f}y[/dim]")

    functional_results = get_functional_all()
    if functional_results:
        ftable = Table(title="Functional Age Results", header_style="bold cyan", border_style="dim")
        ftable.add_column("Date", style="cyan", width=11)
        ftable.add_column("Sex", width=5)
        ftable.add_column("Func Age", justify="right", width=8)
        ftable.add_column("Sys", justify="center", width=5)
        ftable.add_column("Push-ups", justify="right", width=8)
        ftable.add_column("Sit Rise", justify="right", width=8)
        ftable.add_column("WHtR", justify="right", width=5)
        ftable.add_column("Grip(kg)", justify="right")
        ftable.add_column("S&R(cm)", justify="right")
        ftable.add_column("1-Leg(s)", justify="right")
        ftable.add_column("React(ms)", justify="right")
        for r in sorted(functional_results, key=lambda x: x["test_date"]):
            us = r.get("unit_system", "metric")[:3]
            ftable.add_row(
                r["test_date"], r["sex"],
                f"{r['functional_age']:.1f}",
                us,
                str(r["pushups"]),
                f"{r['sit_rise_score']:.1f}",
                f"{r['whtr']:.2f}",
                f"{r['grip_strength']:.0f}",
                f"{r['sit_and_reach']:.1f}",
                f"{r['one_leg_stand']:.1f}",
                f"{r['reaction_time']:.0f}",
            )
        console.print(ftable)

    console.print("")
    console.print(Panel(DISCLAIMER_TEXT, title="[bold yellow]Disclaimer[/bold yellow]"))


@main.command()
def info():
    """Display information about PhenoAge."""
    console.print(Panel(INFO_TEXT, title="[bold cyan]PhenoAge Info[/bold cyan]", border_style="cyan"))
    console.print(Panel(DISCLAIMER_TEXT, title="[bold yellow]Disclaimer[/bold yellow]", border_style="yellow"))


@main.command()
def reset():
    """Delete all stored results and configuration."""
    if not Confirm.ask("[bold yellow]Delete all data?[/bold yellow]"):
        console.print("[dim]Cancelled.[/dim]")
        return
    from core.db import DB_PATH
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)
        init_db()
        console.print("[bold green]Database cleared and re-initialized.[/bold green]")
    else:
        console.print("[yellow]No database found.[/yellow]")


@main.command()
def serve():
    """Start the BioAge web UI."""
    import uvicorn
    console.print("[bold green]Starting BioAge Web UI...[/bold green]")
    uvicorn.run("web.app:app", host="127.0.0.1", port=8000, reload=True)


@main.group()
def functional():
    """Calculate functional age or view history."""
    pass


@functional.command()
@click.option("--imperial", is_flag=True, help="Use imperial units (lbs, inches) instead of metric")
def calculate(imperial):
    """Calculate functional age from 7 at-home fitness tests."""
    unit_system = "imperial" if imperial else "metric"
    unit_label_map = {"metric": {"grip": "kg", "reach": "cm", "reaction": "ms"}, "imperial": {"grip": "lbs", "reach": "in", "reaction": "sec"}}
    u = unit_label_map[unit_system]

    console.print(Panel.fit("[bold green]Functional Age Calculator[/bold green]",
                            subtitle="Based on Blueprint Bioage Fitness Tests"))
    console.print(f"[dim]Instructions at: https://blueprint.bryanjohnson.com/blogs/news/measure-your-bioage-at-home[/dim]")
    console.print(f"[dim]Units: [bold]{unit_system.upper()}[/bold][/dim]\n")

    prev = get_functional_latest()

    default_sex = prev["sex"] if prev else "male"
    default_date = datetime.today().strftime("%Y-%m-%d")

    sex = Prompt.ask("Sex", choices=["male", "female"], default=default_sex)
    test_date = Prompt.ask("Test date (YYYY-MM-DD)", default=default_date)

    console.print("\n[bold]1. Continuous Push-Ups[/bold] — [dim]Measures upper body strength & endurance. Associated with lower cardiovascular disease risk.[/dim]")
    pushups = FloatPrompt.ask("Push-ups (reps)", default=float(prev["pushups"]) if prev and prev["pushups"] is not None else ...)

    console.print("\n[bold]2. Sit Rise Test[/bold] — [dim]Measures flexibility, strength & balance. Predictor of all-cause mortality (Araújo et al. 2019).[/dim]")
    sit_rise = FloatPrompt.ask("Sit Rise Test (score 0-10)", default=prev["sit_rise_score"] if prev else ...)

    console.print("\n[bold]3. Waist-to-Height Ratio[/bold] — [dim]Waist ÷ Height. Proxy for visceral fat. Healthy target: < 0.5[/dim]")
    whtr = FloatPrompt.ask("Waist-to-Height Ratio", default=prev["whtr"] if prev else ...)

    console.print(f"\n[bold]4. Grip Strength[/bold] — [dim]Best reading from dynamometer, any hand. Strongly linked to lower mortality (NHANES).[/dim]")
    grip = FloatPrompt.ask(f"Grip Strength ({u['grip']}, best reading)", default=prev["grip_strength"] if prev else ...)

    console.print("\n[bold]5. Sit and Reach (YMCA)[/bold] — [dim]Measures lower back & hamstring flexibility. Key for injury prevention.[/dim]")
    sit_reach = FloatPrompt.ask(f"Sit and Reach ({u['reach']})", default=prev["sit_and_reach"] if prev else ...)

    console.print("\n[bold]6. One-Leg Stand (Eyes Closed)[/bold] — [dim]Measures balance. 5s+ predicts lower fall risk, 10s+ predicts survival.[/dim]")
    one_leg = FloatPrompt.ask("One-Leg Stand, eyes closed (seconds)", default=prev["one_leg_stand"] if prev else ...)

    console.print("\n[bold]7. Reaction Time (Lights Out)[/bold] — [dim]Quickness of response. Slower time linked to higher mortality risk.[/dim]")
    reaction = FloatPrompt.ask(f"Reaction Time, Lights Out ({u['reaction']})", default=prev["reaction_time"] if prev else ...)

    test_values = {
        "pushups": pushups,
        "sit_rise": sit_rise,
        "whtr": whtr,
        "grip_strength": grip,
        "sit_and_reach": sit_reach,
        "one_leg_stand": one_leg,
        "reaction_time": reaction,
    }

    result = calculate_functional_age(test_values, sex, unit_system)

    dob = get_setting("date_of_birth")
    chrono_age = calculate_age_at(dob, test_date) if dob else None

    table = Table(title="Per-Test Age Equivalents", border_style="cyan")
    table.add_column("Test", style="cyan")
    table.add_column("Value", justify="right")
    if chrono_age is not None:
        table.add_column("Delta", justify="right")
    table.add_column("Age Eq.", justify="right")

    ul = unit_label_map[unit_system]
    test_labels = {
        "pushups": "Push-ups (reps)",
        "sit_rise": "Sit Rise (0-10)",
        "whtr": "Waist-Height Ratio",
        "grip_strength": f"Grip Strength ({ul['grip']})",
        "sit_and_reach": f"Sit & Reach ({ul['reach']})",
        "one_leg_stand": "One-Leg Stand (s)",
        "reaction_time": f"Reaction Time ({ul['reaction']})",
    }

    for key, label in test_labels.items():
        entry = result[key]
        age = entry["test_age"]
        if chrono_age is not None:
            delta = age - chrono_age
            delta_str = f"{delta:+.1f} yrs"
            table.add_row(label, f"{entry['raw']}", delta_str, f"{age:.1f}")
        else:
            table.add_row(label, f"{entry['raw']}", f"{age:.1f} yrs")

    console.print(table)
    if chrono_age is not None:
        delta = result["functional_age"] - chrono_age
        console.print(Panel(
            f"[bold]Your Functional Age:[/bold] [cyan]{result['functional_age']:.1f}[/cyan] years "
            f"([{'red' if delta > 0 else 'green'}]{delta:+.1f} yrs[/{'red' if delta > 0 else 'green'}] vs "
            f"chronological {chrono_age:.1f}) "
            f"(based on {result['test_count']} tests)",
            border_style="green"
        ))
    else:
        console.print(Panel(
            f"[bold]Your Functional Age:[/bold] [cyan]{result['functional_age']:.1f}[/cyan] years "
            f"(based on {result['test_count']} tests)",
            border_style="green"
        ))
        console.print("[dim]Set date of birth with [bold]bioage report[/bold] to see +/- delta.[/dim]")

    saved = save_functional_result(
        test_date, sex,
        pushups=int(pushups), pushups_age=result["pushups"]["test_age"],
        sit_rise_score=sit_rise, sit_rise_age=result["sit_rise"]["test_age"],
        whtr=whtr, whtr_age=result["whtr"]["test_age"],
        grip_strength=result["grip_strength"]["raw"], grip_age=result["grip_strength"]["test_age"],
        sit_and_reach=result["sit_and_reach"]["raw"], sit_reach_age=result["sit_and_reach"]["test_age"],
        one_leg_stand=one_leg, one_leg_age=result["one_leg_stand"]["test_age"],
        reaction_time=reaction, reaction_age=result["reaction_time"]["test_age"],
        functional_age=result["functional_age"],
    )

    if saved > 0:
        console.print("[green]Result saved.[/green]")
    else:
        console.print("[yellow]Date already recorded. Not saved.[/yellow]")


@functional.command(name="list")
def functional_list():
    """List all saved functional age results."""
    results = get_functional_all()
    if not results:
        console.print("[yellow]No functional age results recorded yet.[/yellow]")
        console.print("Run [bold]bioage functional calculate[/bold] to get started.")
        return

    table = Table(title="Functional Age History", border_style="cyan")
    table.add_column("Date", style="cyan")
    table.add_column("Sex")
    table.add_column("Sys", justify="center")
    table.add_column("Push-ups", justify="right")
    table.add_column("Sit Rise", justify="right")
    table.add_column("WHtR", justify="right")
    table.add_column("Grip(kg)", justify="right")
    table.add_column("S&R(cm)", justify="right")
    table.add_column("1-Leg(s)", justify="right")
    table.add_column("React(ms)", justify="right")
    table.add_column("Func Age", justify="right", style="bold")

    for r in results:
        us = r.get("unit_system", "metric")[:3]
        table.add_row(
            r["test_date"], r["sex"],
            us,
            str(r["pushups"]),
            f"{r['sit_rise_score']:.1f}",
            f"{r['whtr']:.2f}",
            f"{r['grip_strength']:.0f}",
            f"{r['sit_and_reach']:.1f}",
            f"{r['one_leg_stand']:.1f}",
            f"{r['reaction_time']:.2f}",
            f"{r['functional_age']:.1f}",
        )

    console.print(table)


if __name__ == "__main__":
    main()
