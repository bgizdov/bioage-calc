import os
import glob
import hashlib
import click
from datetime import datetime, date
from rich.console import Console
from rich.prompt import Prompt, FloatPrompt, Confirm
from rich.panel import Panel
from rich.table import Table

from phenoage_calc.db import init_db, get_setting, set_setting
from phenoage_calc.pdf_parser import parse_pdf_results
from phenoage_calc.calculator import calculate_phenoage, expected_death_age
from services.lab_service import LabService
from services.phenoage_service import PhenoAgeService

console = Console()

PUBMED_LINK = "https://pubmed.ncbi.nlm.nih.gov/29676998/"

DISCLAIMER_TEXT = (
    "[bold yellow]DISCLAIMER:[/bold yellow] This tool is for educational and research purposes "
    "only. It is NOT intended to provide medical advice, diagnosis, or treatment.\n\n"
    f"Reference: [link={PUBMED_LINK}]{PUBMED_LINK}[/link]"
)

INFO_TEXT = (
    "[bold cyan]What is PhenoAge?[/bold cyan]\n\n"
    "PhenoAge is a biological age measure developed by Dr. Morgan Levine and colleagues (2018). "
    "Unlike chronological age, PhenoAge estimates physiological age based on clinical biomarkers.\n\n"
    "[bold cyan]Required Inputs (Levine 2018 paper units):[/bold cyan]\n"
    "• Albumin (g/L)  • Creatinine (umol/L)  • Glucose (mmol/L)\n"
    "• CRP (mg/dL)  • Lymphocyte %  • MCV (fL)\n"
    "• RDW (%)  • ALP (U/L)  • WBC (10³/µL)\n\n"
    "[bold cyan]Interpretation:[/bold cyan]\n"
    "• [green]PhenoAge < Chronological Age:[/green] Younger biological profile\n"
    "• [red]PhenoAge > Chronological Age:[/red] Accelerated physiological aging\n"
    "• [white]PhenoAge Acceleration:[/white] Difference (PhenoAge - Chronological Age)"
)


@click.group()
def main():
    """PhenoAge Calculator CLI — Parse lab reports, store results, and calculate biological age."""
    init_db()


@main.command()
@click.argument('directory', default='./input', type=click.Path(exists=True, file_okay=False, dir_okay=True))
def scan(directory):
    """Scan a directory for lab result PDFs and calculate PhenoAge."""
    console.print(Panel.fit("[bold green]Starting Input Directory Scan[/bold green]", subtitle="PhenoAge CLI"))

    pdf_pattern = os.path.join(directory, "*.pdf")
    pdf_files = glob.glob(pdf_pattern)

    if not pdf_files:
        console.print(f"[bold red]No PDF files found in:[/bold red] {directory}")
        return

    console.print(f"Found [bold cyan]{len(pdf_files)}[/bold cyan] PDF file(s).")

    lab_service = LabService()
    phenoage_svc = PhenoAgeService()
    dob = get_setting("date_of_birth")

    biomarker_handlers = [
        ("glucose", "Glucose (mmol/L)", 5.5),
        ("creatinine", "Creatinine (umol/L)", 80.0),
        ("alp", "ALP (U/L)", 70.0),
        ("wbc", "WBC (10³/µL)", 5.5),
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
            dob = lab_service.get_or_init_dob(res)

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

    for exam_date in sorted_dates:
        entries = groups[exam_date]
        if not exam_date:
            exam_date = Prompt.ask(f"Enter exam date (YYYY-MM-DD)", default=datetime.today().strftime("%Y-%m-%d"))

        console.print(f"\n[bold magenta]--- Exam: {exam_date} ---[/bold magenta]")

        bm = {}
        for e in entries:
            for key, val in e["biomarkers"].items():
                if key in handler_map and key not in bm:
                    bm[key] = val

        for key in handler_map:
            if key not in bm and key in pool:
                bm[key] = pool[key]

        console.print(f"[bold cyan]Biomarkers:[/bold cyan]")
        for key, val in bm.items():
            label, _ = handler_map[key]
            mark = "[green]✓[/green]" if key in {k for e in entries for k in e["biomarkers"]} else "[yellow]~[/yellow]"
            console.print(f"  {mark} {label}: {val}")

        missing = [item for item in biomarker_handlers if item[0] not in bm]
        if missing:
            console.print(f"[bold yellow]Enter missing values:[/bold yellow]")
            for key, label, default in missing:
                bm[key] = FloatPrompt.ask(f"  {label}", default=default)

        chronological_age = lab_service.calculate_age_at(dob, exam_date)
        console.print(f"Chronological Age: [bold cyan]{chronological_age:.2f}[/bold cyan] years")

        calc = phenoage_svc.calculate(chronological_age, bm)

        date_hash = hashlib.sha256("".join(sorted(
            file_hashes[e["file_name"]] for e in entries
        )).encode()).hexdigest()
        saved = lab_service.save(
            f"scan_{exam_date}", date_hash, exam_date, bm,
            chronological_age, calc["phenoage"], calc["mortality_risk"], calc["age_acceleration"]
        )
        if saved == -1:
            console.print(f"[yellow]Already recorded. Skipped.[/yellow]")
        else:
            accel_color = "red" if calc["age_acceleration"] > 0 else "green"
            accel_sign = "+" if calc["age_acceleration"] > 0 else ""
            interp = "[green]Younger biological profile[/green]" if calc["age_acceleration"] < 0 else "[red]Accelerated physiological aging[/red]"
            result_text = (
                f"Exam Date:    {exam_date}\n"
                f"Chron. Age:   {chronological_age:.2f} years\n"
                f"PhenoAge:     {calc['phenoage']:.2f} years\n"
                f"Acceleration: [{accel_color}]{accel_sign}{calc['age_acceleration']:.2f} years[/{accel_color}]\n"
                f"10-Yr Mort.:  {calc['mortality_risk'] * 100:.2f}%\n"
                f"\n{interp}"
            )
            console.print(Panel(result_text, title=f"[bold green]PhenoAge Result ({exam_date})[/bold green]", border_style=accel_color))

    console.print("\n[bold green]Scan complete![/bold green] Use [bold yellow]report[/bold yellow] to view history.")


@main.command()
def report():
    """Display report of all lab results."""
    lab_service = LabService()
    phenoage_svc = PhenoAgeService()
    results = lab_service.get_all()

    if not results:
        console.print("[bold yellow]No results yet. Run [cyan]scan[/cyan] first.[/bold yellow]")
        return

    latest = lab_service.get_latest()
    dob = get_setting("date_of_birth")

    today_age = None
    current = None
    future = None
    future_age = None
    future20 = None
    future20_age = None
    death_age = None
    if latest and dob:
        today_str = datetime.today().strftime("%Y-%m-%d")
        today_age = lab_service.calculate_age_at(dob, today_str)
        bm = {
            "albumin": latest["albumin"], "creatinine": latest["creatinine"],
            "glucose": latest["glucose"], "crp": latest["crp"],
            "lymph_percent": latest["lymph_percent"], "mcv": latest["mcv"],
            "rdw": latest["rdw"], "alp": latest["alp"], "wbc": latest["wbc"]
        }
        current = phenoage_svc.calculate(today_age, bm)
        future_age = today_age + 10
        future = phenoage_svc.calculate(future_age, bm)
        future20_age = today_age + 20
        future20 = phenoage_svc.calculate(future20_age, bm)

    all_vals = []
    if results:
        for e in results:
            all_vals.append(e["chronological_age_at_exam"])
            all_vals.append(e["calculated_phenoage"])
    if current:
        all_vals.append(today_age)
        all_vals.append(current["phenoage"])
    if future:
        all_vals.append(future_age)
        all_vals.append(future["phenoage"])
    if future20:
        all_vals.append(future20_age)
        all_vals.append(future20["phenoage"])

    max_val = max(all_vals) * 1.15 + 5 if all_vals else 100
    bar_width = 24

    def bar(val, max_v, color):
        filled = int((val / max_v) * bar_width)
        return f"[{color}]{'█' * filled}{'░' * (bar_width - filled)}[/{color}]"

    death_age = expected_death_age(bm) if latest and dob else None

    if latest:
        labels = [
            ("albumin", "Albumin", "g/L"), ("creatinine", "Creatinine", "umol/L"),
            ("glucose", "Glucose", "mmol/L"), ("crp", "CRP", "mg/dL"),
            ("lymph_percent", "Lymphocyte", "%"), ("mcv", "MCV", "fL"),
            ("rdw", "RDW", "%"), ("alp", "ALP", "U/L"), ("wbc", "WBC", "10^3/uL")
        ]
        btable = Table(show_header=False, border_style="dim", box=None, padding=(0, 2))
        btable.add_column("Name", style="cyan")
        btable.add_column("Value", justify="right", style="white")
        btable.add_column("Unit", style="dim")
        for k, name, unit in labels:
            btable.add_row(name, f"{latest[k]}", unit)

        if current:
            ac = "red" if current["age_acceleration"] > 0 else "green"
            sgn = "+" if current["age_acceleration"] > 0 else ""
            summary = Panel.fit(
                f"Chron.Age: [bold]{today_age:.1f}[/bold]  "
                f"PhenoAge: [bold]{current['phenoage']:.1f}[/bold]  "
                f"Accel: [{ac}]{sgn}{current['age_acceleration']:.1f}[/{ac}]  "
                f"Mortality: {current['mortality_risk'] * 100:.1f}%",
                title="[bold cyan]Today's PhenoAge[/bold cyan]"
            )
            console.print(summary)

        console.print(Panel(
            btable,
            title=f"[bold cyan]Latest Biomarkers ({latest['exam_date']})[/bold cyan]"
        ))

    table = Table(
        title="PhenoAge Progression",
        header_style="bold magenta", border_style="dim",
    )
    table.add_column("Date", style="cyan", width=11)
    table.add_column("Chrono", justify="right", width=6)
    table.add_column("Pheno", justify="right", width=5)
    table.add_column("Accel", justify="right", width=5)
    table.add_column("Bar", no_wrap=True)

    def add_row(t, label, chron, pheno, accel):
        ac = "red" if accel > 0 else "green"
        as_ = "+" if accel > 0 else ""
        cb = bar(chron, max_val, "cyan")
        t.add_row(
            label,
            f"{chron:.1f}",
            f"{pheno:.1f}",
            f"[{ac}]{as_}{accel:.1f}[/{ac}]",
            f"{cb} [magenta]{pheno:.1f}[/magenta]",
        )

    if results:
        sorted_r = sorted(results, key=lambda x: x["exam_date"])
        for e in sorted_r:
            add_row(table, e["exam_date"], e["chronological_age_at_exam"],
                    e["calculated_phenoage"], e["age_acceleration"])

    if current:
        add_row(table, "[bold]Today[/bold]", today_age, current["phenoage"],
                current["age_acceleration"])

    if future:
        add_row(table, "[bold]+10y[/bold]", future_age, future["phenoage"],
                future["age_acceleration"])

    if future20:
        add_row(table, "[bold]+20y[/bold]", future20_age, future20["phenoage"],
                future20["age_acceleration"])

    console.print(table)
    if death_age:
        console.print(f"[dim]Exp. death age (biomarkers held constant): {death_age:.1f}y[/dim]")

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
    from phenoage_calc.db import DB_PATH
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)
        init_db()
        console.print("[bold green]Database cleared and re-initialized.[/bold green]")
    else:
        console.print("[yellow]No database found.[/yellow]")


@main.command()
def serve():
    """Start the PhenoAge web UI."""
    import uvicorn
    console.print("[bold green]Starting PhenoAge Web UI...[/bold green]")
    uvicorn.run("web.app:app", host="127.0.0.1", port=8000, reload=True)


if __name__ == "__main__":
    main()
