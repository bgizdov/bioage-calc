import os
import glob
import click
from datetime import datetime, date
from rich.console import Console
from rich.prompt import Prompt, FloatPrompt
from rich.panel import Panel
from rich.table import Table

from phenoage_calc.db import init_db, check_file_processed, get_setting, set_setting
from phenoage_calc.pdf_parser import parse_pdf_results
from phenoage_calc.calculator import convert_glucose_mmol_to_mgdl, convert_creatinine_umol_to_mgdl, calculate_phenoage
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
    "[bold cyan]Required Inputs:[/bold cyan]\n"
    "• Albumin (g/dL)  • Creatinine (mg/dL)  • Glucose (mg/dL)\n"
    "• CRP (mg/L)  • Lymphocyte %  • MCV (fL)\n"
    "• RDW (%)  • ALP (U/L)  • WBC (10³ cells/µL)\n\n"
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

    for pdf_path in pdf_files:
        file_name = os.path.basename(pdf_path)
        console.print(f"\n[bold magenta]==================================================")
        console.print(f"Processing: [bold white]{file_name}[/bold white]")

        if check_file_processed(file_name):
            console.print(f"[yellow]Skipping '{file_name}' — Already processed.[/yellow]")
            continue

        results = parse_pdf_results(pdf_path)
        if not results:
            console.print(f"[red]Failed to parse '{file_name}'.[/red]")
            continue

        patient_name = results.get("patient_name")
        exam_date = results.get("exam_date")
        pdf_biomarkers = results.get("biomarkers", {})

        if not exam_date:
            exam_date = Prompt.ask("Enter exam date (YYYY-MM-DD)", default=datetime.today().strftime('%Y-%m-%d'))

        console.print(f"Patient: [bold cyan]{patient_name or 'Unknown'}[/bold cyan]")
        console.print(f"Exam Date: [bold cyan]{exam_date}[/bold cyan]")

        if not dob:
            dob = lab_service.get_or_init_dob(results)
        if not dob:
            dob_str = Prompt.ask("Enter date of birth (YYYY-MM-DD)")
            try:
                date.fromisoformat(dob_str)
                set_setting("date_of_birth", dob_str)
                dob = dob_str
            except ValueError:
                console.print("[red]Invalid date format. Skipping file.[/red]")
                continue

        chronological_age = lab_service.calculate_age_at(dob, exam_date)
        console.print(f"Chronological Age at exam: [bold cyan]{chronological_age:.2f}[/bold cyan] years")

        biomarkers = {}

        if "glucose" in pdf_biomarkers:
            raw = pdf_biomarkers["glucose"]
            biomarkers["glucose"] = convert_glucose_mmol_to_mgdl(raw)
            console.print(f"  Glucose: {raw} mmol/L → {biomarkers['glucose']:.2f} mg/dL")
        else:
            biomarkers["glucose"] = FloatPrompt.ask("Enter Glucose (mg/dL)", default=90.0)

        if "creatinine" in pdf_biomarkers:
            raw = pdf_biomarkers["creatinine"]
            biomarkers["creatinine"] = convert_creatinine_umol_to_mgdl(raw)
            console.print(f"  Creatinine: {raw} µmol/L → {biomarkers['creatinine']:.3f} mg/dL")
        else:
            biomarkers["creatinine"] = FloatPrompt.ask("Enter Creatinine (mg/dL)", default=0.9)

        if "alp" in pdf_biomarkers:
            biomarkers["alp"] = pdf_biomarkers["alp"]
        else:
            biomarkers["alp"] = FloatPrompt.ask("Enter ALP (U/L)", default=70.0)

        if "wbc" in pdf_biomarkers:
            biomarkers["wbc"] = pdf_biomarkers["wbc"]
        else:
            biomarkers["wbc"] = FloatPrompt.ask("Enter WBC (10³/µL)", default=5.5)

        if "lymph_percent" in pdf_biomarkers:
            biomarkers["lymph_percent"] = pdf_biomarkers["lymph_percent"]
        else:
            biomarkers["lymph_percent"] = FloatPrompt.ask("Enter Lymphocyte %", default=30.0)

        if "mcv" in pdf_biomarkers:
            biomarkers["mcv"] = pdf_biomarkers["mcv"]
        else:
            biomarkers["mcv"] = FloatPrompt.ask("Enter MCV (fL)", default=90.0)

        if "rdw" in pdf_biomarkers:
            biomarkers["rdw"] = pdf_biomarkers["rdw"]
        else:
            biomarkers["rdw"] = FloatPrompt.ask("Enter RDW (%)", default=13.0)

        biomarkers["albumin"] = pdf_biomarkers.get("albumin") or FloatPrompt.ask("Enter Albumin (g/dL)", default=4.5)
        biomarkers["crp"] = pdf_biomarkers.get("crp") or FloatPrompt.ask("Enter CRP (mg/L)", default=1.0)

        calc = phenoage_svc.calculate(chronological_age, biomarkers)
        phenoage = calc["phenoage"]
        age_accel = calc["age_acceleration"]
        mortality = calc["mortality_risk"]

        db_id = lab_service.save(
            file_name, exam_date, biomarkers, chronological_age,
            phenoage, mortality, age_accel
        )

        if db_id == -1:
            console.print(f"[bold red]Duplicate:[/bold red] Result exists for {exam_date}.")
            continue

        accel_color = "red" if age_accel > 0 else "green"
        accel_sign = "+" if age_accel > 0 else ""

        result_text = (
            f"Patient:       {patient_name or 'Unknown'}\n"
            f"Exam Date:     {exam_date}\n"
            f"Chron. Age:    {chronological_age:.2f} years\n"
            f"PhenoAge:      {phenoage:.2f} years\n"
            f"Acceleration:  [{accel_color}]{accel_sign}{age_accel:.2f} years[/{accel_color}]\n"
            f"10-Yr Mort.:   {mortality * 100:.2f}%\n"
        )
        interp = "[green]Younger biological profile[/green]" if age_accel < 0 else "[red]Accelerated physiological aging[/red]"
        result_text += f"\nInterpretation: {interp}"

        console.print(Panel(result_text, title="[bold green]Results[/bold green]", border_style=accel_color))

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
    if latest and dob:
        today_str = datetime.today().strftime("%Y-%m-%d")
        today_age = lab_service.calculate_age_at(dob, today_str)
        current = phenoage_svc.calculate(today_age, {
            "albumin": latest["albumin"], "creatinine": latest["creatinine"],
            "glucose": latest["glucose"], "crp": latest["crp"],
            "lymph_percent": latest["lymph_percent"], "mcv": latest["mcv"],
            "rdw": latest["rdw"], "alp": latest["alp"], "wbc": latest["wbc"]
        })
        ca = "red" if current["age_acceleration"] > 0 else "green"
        cs = "+" if current["age_acceleration"] > 0 else ""
        console.print(Panel(
            f"Current PhenoAge: [bold]{current['phenoage']:.2f}[/bold] years  "
            f"(Acceleration: [{ca}]{cs}{current['age_acceleration']:.2f}[/{ca}] years)\n"
            f"(Using today's age: {today_age:.2f}y + latest biomarkers from {latest['exam_date']})",
            title="[bold cyan]Current Status[/bold cyan]"
        ))

    table = Table(title="PhenoAge Records", header_style="bold magenta", border_style="dim")
    table.add_column("Exam Date", style="cyan")
    table.add_column("Chron. Age", justify="right")
    table.add_column("PhenoAge", justify="right")
    table.add_column("Acceleration", justify="right")
    table.add_column("10-Yr Mort.", justify="right")

    for r in results:
        accel = r["age_acceleration"]
        ac = "red" if accel > 0 else "green"
        as_ = "+" if accel > 0 else ""
        table.add_row(
            r["exam_date"],
            f"{r['chronological_age_at_exam']:.2f}",
            f"{r['calculated_phenoage']:.2f}",
            f"[{ac}]{as_}{accel:.2f}[/{ac}]",
            f"{r['mortality_risk'] * 100:.2f}%"
        )

    console.print(table)

    if len(results) >= 2:
        sorted_r = sorted(results, key=lambda x: x["exam_date"])
        console.print(f"\n[bold yellow]Biological Aging Trajectory:[/bold yellow]")
        traj = Table(header_style="bold blue", border_style="dim")
        traj.add_column("Exam Date", style="white")
        traj.add_column("Chron. Age", justify="right")
        traj.add_column("PhenoAge", justify="right")
        traj.add_column("Accel.", justify="right")

        last_accel = None
        for entry in sorted_r:
            accel = entry["age_acceleration"]
            ac = "red" if accel > 0 else "green"
            as_ = "+" if accel > 0 else ""
            diff_str = "[dim]Initial[/dim]" if last_accel is None else (
                f"[{'red' if (accel - last_accel) > 0 else 'green'}]{'+' if (accel - last_accel) > 0 else ''}{accel - last_accel:.2f}[/]"
            )
            traj.add_row(entry["exam_date"], f"{entry['chronological_age_at_exam']:.2f}", f"{entry['calculated_phenoage']:.2f}", f"[{ac}]{as_}{accel:.2f}[/] ({diff_str})")
            last_accel = accel

        console.print(traj)

    console.print("\n" + Panel(DISCLAIMER_TEXT, title="[bold yellow]Disclaimer[/bold yellow]"))


@main.command()
def info():
    """Display information about PhenoAge."""
    console.print(Panel(INFO_TEXT, title="[bold cyan]PhenoAge Info[/bold cyan]", border_style="cyan"))
    console.print(Panel(DISCLAIMER_TEXT, title="[bold yellow]Disclaimer[/bold yellow]", border_style="yellow"))


@main.command()
def serve():
    """Start the PhenoAge web UI."""
    import uvicorn
    console.print("[bold green]Starting PhenoAge Web UI...[/bold green]")
    uvicorn.run("web.app:app", host="127.0.0.1", port=8000, reload=True)


if __name__ == "__main__":
    main()
