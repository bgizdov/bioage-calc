import os
import glob
import click
from datetime import datetime
from rich.console import Console
from rich.prompt import Prompt, FloatPrompt
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from phenoage_calc.db import (
    init_db,
    get_patient_by_name,
    create_patient,
    check_file_processed,
    save_lab_result,
    get_all_lab_results_with_patient_info,
    get_lab_results_for_patient
)
from phenoage_calc.pdf_parser import parse_pdf_results
from phenoage_calc.calculator import (
    convert_glucose_mmol_to_mgdl,
    convert_creatinine_umol_to_mgdl,
    calculate_phenoage
)

console = Console()

PUBMED_LINK = "https://pubmed.ncbi.nlm.nih.gov/29676998/"

DISCLAIMER_TEXT = (
    "[bold yellow]DISCLAIMER:[/bold yellow] This tool is for educational and research purposes "
    "only. It is NOT intended to provide medical advice, diagnosis, or treatment. Always consult "
    "a qualified healthcare provider with any questions you may have regarding a medical condition.\n\n"
    f"Scientific Reference: [link={PUBMED_LINK}]{PUBMED_LINK}[/link]"
)

INFO_TEXT = (
    "[bold cyan]What is PhenoAge?[/bold cyan]\n\n"
    "PhenoAge is a biological age measure developed by Dr. Morgan Levine and colleagues (2018). "
    "Unlike chronological age (the number of years since birth), PhenoAge estimates your body's "
    "physiological age based on clinical biomarkers. This helps evaluate whether you are aging "
    "faster or slower than the average population.\n\n"
    "[bold cyan]Required Inputs:[/bold cyan]\n"
    "• Albumin (g/dL) - Liver/nutritional status\n"
    "• Creatinine (mg/dL) - Kidney function\n"
    "• Glucose (mg/dL) - Metabolic health\n"
    "• C-reactive protein (CRP, mg/L) - Systemic inflammation\n"
    "• Lymphocyte percentage (%) - Immune health\n"
    "• Mean corpuscular volume (MCV, fL) - Red blood cell size\n"
    "• Red cell distribution width (RDW, %) - Cell size variation\n"
    "• Alkaline phosphatase (ALP, U/L) - Liver/bone health\n"
    "• White blood cells (WBC, 10³ cells/µL) - Immune activity\n\n"
    "[bold cyan]How to Interpret Results:[/bold cyan]\n"
    "• [bold green]PhenoAge < Chronological Age:[/bold green] Indicates a younger biological profile (slower physiological aging).\n"
    "• [bold red]PhenoAge > Chronological Age:[/bold red] Indicates accelerated aging, which is statistically associated with higher health risks.\n"
    "• [bold white]PhenoAge Acceleration:[/bold white] The difference (PhenoAge - Chronological Age) representing years of accelerated or decelerated aging."
)

@click.group()
def main():
    """PhenoAge Calculator CLI - Parse lab reports, store results, and calculate biological age."""
    init_db()

@main.command()
@click.argument('directory', default='./input', type=click.Path(exists=True, file_okay=False, dir_okay=True))
def scan(directory):
    """Scan a directory for lab result PDFs and calculate PhenoAge."""
    console.print(Panel.fit("[bold green]Starting Input Directory Scan[/bold green]", subtitle="PhenoAge CLI"))
    
    # Check if there are pdfs
    pdf_pattern = os.path.join(directory, "*.pdf")
    pdf_files = glob.glob(pdf_pattern)
    
    if not pdf_files:
        console.print(f"[bold red]No PDF files found in directory:[/bold red] {directory}")
        return
        
    console.print(f"Found [bold cyan]{len(pdf_files)}[/bold cyan] PDF file(s) to process.")
    
    for pdf_path in pdf_files:
        file_name = os.path.basename(pdf_path)
        console.print(f"\n[bold magenta]==================================================[/bold magenta]")
        console.print(f"Processing: [bold white]{file_name}[/bold white]")
        
        # Check if already processed
        if check_file_processed(file_name):
            console.print(f"[yellow]Skipping '{file_name}' - Already processed in database.[/yellow]")
            continue
            
        # Parse PDF
        results = parse_pdf_results(pdf_path)
        if not results:
            console.print(f"[red]Error: Failed to parse PDF '{file_name}'.[/red]")
            continue
            
        patient_name = results.get("patient_name")
        exam_date = results.get("exam_date")
        pdf_biomarkers = results.get("biomarkers", {})
        
        if not patient_name:
            console.print("[yellow]Could not extract patient name from PDF.[/yellow]")
            patient_name = Prompt.ask("Please enter Patient Name").strip()
            if not patient_name:
                console.print("[red]Patient name is required. Skipping file.[/red]")
                continue
                
        if not exam_date:
            console.print("[yellow]Could not extract examination date from PDF.[/yellow]")
            exam_date = Prompt.ask("Please enter examination date (YYYY-MM-DD)", default=datetime.today().strftime('%Y-%m-%d'))
            
        console.print(f"Patient Detected: [bold cyan]{patient_name}[/bold cyan]")
        console.print(f"Exam Date: [bold cyan]{exam_date}[/bold cyan]")
        
        # Resolve patient records
        patient = get_patient_by_name(patient_name)
        if not patient:
            console.print(f"New patient detected: [bold yellow]{patient_name}[/bold yellow]")
            gender = Prompt.ask("Enter gender", choices=["Male", "Female"], default="Male")
            patient_id = create_patient(patient_name, gender)
        else:
            patient_id = patient["id"]
            gender = patient["gender"]
            console.print(f"Existing Patient ID: {patient_id} (Gender: {gender})")
            
        # Prompt for Chronological Age (required)
        chronological_age = FloatPrompt.ask(f"Enter Chronological Age (in years) for {patient_name} at exam date")
        
        # Display extracted values
        console.print("\n[bold green]Extracted Biomarkers from PDF:[/bold green]")
        for k, v in pdf_biomarkers.items():
            console.print(f"  • {k.upper()}: [bold white]{v}[/bold white]")
            
        # Standard unit conversion of parsed values (if present)
        biomarkers = {}
        
        # Glucose: convert from mmol/L to mg/dL (Bulgarian labs output mmol/L)
        if "glucose" in pdf_biomarkers:
            raw_val = pdf_biomarkers["glucose"]
            conv_val = convert_glucose_mmol_to_mgdl(raw_val)
            biomarkers["glucose"] = conv_val
            console.print(f"    [dim]Glucose converted: {raw_val} mmol/L -> {conv_val:.2f} mg/dL[/dim]")
        else:
            biomarkers["glucose"] = FloatPrompt.ask("Enter Glucose (mg/dL) [ref: 70 - 100]", default=90.0)
            
        # Creatinine: convert from µmol/L to mg/dL (Bulgarian labs output µmol/L)
        if "creatinine" in pdf_biomarkers:
            raw_val = pdf_biomarkers["creatinine"]
            conv_val = convert_creatinine_umol_to_mgdl(raw_val)
            biomarkers["creatinine"] = conv_val
            console.print(f"    [dim]Creatinine converted: {raw_val} µmol/L -> {conv_val:.3f} mg/dL[/dim]")
        else:
            biomarkers["creatinine"] = FloatPrompt.ask("Enter Creatinine (mg/dL) [ref: 0.6 - 1.2]", default=0.9)
            
        # ALP (AF in PDF): standard unit is U/L (same as PDF)
        if "alp" in pdf_biomarkers:
            biomarkers["alp"] = pdf_biomarkers["alp"]
        else:
            biomarkers["alp"] = FloatPrompt.ask("Enter Alkaline Phosphatase (ALP, U/L) [ref: 30 - 120]", default=70.0)
            
        # WBC: standard unit is 10^3/uL (same as PDF)
        if "wbc" in pdf_biomarkers:
            biomarkers["wbc"] = pdf_biomarkers["wbc"]
        else:
            biomarkers["wbc"] = FloatPrompt.ask("Enter White Blood Cells (WBC, 10^3/µL) [ref: 4.0 - 10.0]", default=5.5)
            
        # Lymphocyte percent: standard unit is % (same as PDF)
        if "lymph_percent" in pdf_biomarkers:
            biomarkers["lymph_percent"] = pdf_biomarkers["lymph_percent"]
        else:
            biomarkers["lymph_percent"] = FloatPrompt.ask("Enter Lymphocyte Percentage (%) [ref: 20.0 - 40.0]", default=30.0)
            
        # MCV: standard unit is fL (same as PDF)
        if "mcv" in pdf_biomarkers:
            biomarkers["mcv"] = pdf_biomarkers["mcv"]
        else:
            biomarkers["mcv"] = FloatPrompt.ask("Enter Mean Corpuscular Volume (MCV, fL) [ref: 80.0 - 100.0]", default=90.0)
            
        # RDW: standard unit is % (same as PDF RDW-CV)
        if "rdw" in pdf_biomarkers:
            biomarkers["rdw"] = pdf_biomarkers["rdw"]
        else:
            biomarkers["rdw"] = FloatPrompt.ask("Enter Red Cell Distribution Width (RDW, %) [ref: 11.0 - 16.0]", default=13.0)
            
        # Prompt for typically missing biomarkers
        biomarkers["albumin"] = FloatPrompt.ask("\nEnter Albumin (g/dL) [ref: 3.5 - 5.0]", default=4.5)
        biomarkers["crp"] = FloatPrompt.ask("Enter C-Reactive Protein (CRP, mg/L) [ref: < 3.0]", default=1.0)
        
        # Calculate PhenoAge
        calc = calculate_phenoage(chronological_age, biomarkers)
        phenoage = calc["phenoage"]
        age_accel = calc["age_acceleration"]
        mortality = calc["mortality_risk"]
        
        # Save to database
        db_id = save_lab_result(
            patient_id=patient_id,
            file_name=file_name,
            exam_date=exam_date,
            biomarkers=biomarkers,
            chronological_age=chronological_age,
            calculated_phenoage=phenoage,
            age_acceleration=age_accel
        )
        
        if db_id == -1:
            console.print(f"[bold red]Save failed:[/bold red] Result already exists for {patient_name} on {exam_date}.")
            continue
            
        # Display parsed results beautifully
        accel_color = "red" if age_accel > 0 else "green"
        accel_sign = "+" if age_accel > 0 else ""
        
        result_text = Text()
        result_text.append(f"Patient Name:       {patient_name}\n")
        result_text.append(f"Chronological Age:  {chronological_age:.2f} years\n")
        result_text.append(f"Phenotypic Age:     {phenoage:.2f} years\n")
        result_text.append("Age Acceleration:   ")
        result_text.append(f"{accel_sign}{age_accel:.2f} years\n", style=accel_color)
        result_text.append(f"10-Year Mortality:  {mortality * 100:.2f}%\n\n")
        
        if age_accel < 0:
            result_text.append("Interpretation:     Your biological profile is younger than your chronological age.", style="green")
        else:
            result_text.append("Interpretation:     Your biological profile shows accelerated physiological aging.", style="red")
            
        console.print(Panel(result_text, title="[bold green]Calculation Results[/bold green]", border_style=accel_color))
        
    console.print("\n[bold green]Scan complete![/bold green] Use the [bold yellow]report[/bold yellow] command to view historical metrics.")

@main.command()
def report():
    """Display a report of all parsed lab reports in the database."""
    results = get_all_lab_results_with_patient_info()
    
    if not results:
        console.print("[bold yellow]Database is empty.[/bold yellow] Run the [bold cyan]scan[/bold cyan] command first.")
        return
        
    table = Table(title="PhenoAge Calculator Records", header_style="bold magenta", border_style="dim")
    table.add_column("Patient Name", style="cyan")
    table.add_column("Gender", style="dim")
    table.add_column("Exam Date", style="white")
    table.add_column("Chron. Age", justify="right")
    table.add_column("PhenoAge", justify="right")
    table.add_column("Acceleration", justify="right")
    table.add_column("10-Year Mort. Risk", justify="right")
    
    for r in results:
        accel = r["age_acceleration"]
        accel_color = "red" if accel > 0 else "green"
        accel_sign = "+" if accel > 0 else ""
        
        table.add_row(
            r["patient_name"],
            r["patient_gender"],
            r["exam_date"],
            f"{r['chronological_age']:.1f}",
            f"{r['calculated_phenoage']:.2f}",
            f"[{accel_color}]{accel_sign}{accel:.2f}[/{accel_color}]",
            f"{r['calculated_phenoage'] - r['chronological_age']:.2f}" # wait, let's show the mortality field
        )
        
    # Wait, the SQL query doesn't select the calculated mortality risk directly because we didn't save mortality risk in SQL, we saved calculated_phenoage and age_acceleration.
    # Wait! Let's check:
    # In `lab_results` schema, we have: `calculated_phenoage REAL NOT NULL`, `age_acceleration REAL NOT NULL`.
    # Let's see: We can compute the mortality risk from calculated_phenoage using the reverse math, or we can recalculate it, or we can just print the database columns!
    # Wait, let's fix the table rows to display:
    # `r["chronological_age"]`, `r["calculated_phenoage"]`, `r["age_acceleration"]`
    # Let's adjust the row rendering:
    table = Table(title="PhenoAge Calculator Records", header_style="bold magenta", border_style="dim")
    table.add_column("Patient Name", style="cyan")
    table.add_column("Gender", style="dim")
    table.add_column("Exam Date", style="white")
    table.add_column("Chron. Age", justify="right")
    table.add_column("PhenoAge", justify="right")
    table.add_column("Age Acceleration", justify="right")
    
    for r in results:
        accel = r["age_acceleration"]
        accel_color = "red" if accel > 0 else "green"
        accel_sign = "+" if accel > 0 else ""
        
        table.add_row(
            r["patient_name"],
            r["patient_gender"],
            r["exam_date"],
            f"{r['chronological_age']:.1f}",
            f"{r['calculated_phenoage']:.2f}",
            f"[{accel_color}]{accel_sign}{accel:.2f}[/{accel_color}]"
        )
        
    console.print(table)
    
    # Now let's show historical trajectories for patients with multiple entries!
    # Group results by patient
    patients_entries = {}
    for r in results:
        name = r["patient_name"]
        if name not in patients_entries:
            patients_entries[name] = []
        patients_entries[name].append(r)
        
    trajectory_shown = False
    for name, entries in patients_entries.items():
        if len(entries) >= 2:
            # Sort entries by exam_date ascending
            sorted_entries = sorted(entries, key=lambda x: x["exam_date"])
            console.print(f"\n[bold yellow]Biological Aging Trajectory for {name}:[/bold yellow]")
            
            traj_table = Table(header_style="bold blue", border_style="dim")
            traj_table.add_column("Exam Date", style="white")
            traj_table.add_column("Chron. Age", justify="right")
            traj_table.add_column("PhenoAge", justify="right")
            traj_table.add_column("Acceleration Change", justify="right")
            
            last_accel = None
            for entry in sorted_entries:
                accel = entry["age_acceleration"]
                accel_color = "red" if accel > 0 else "green"
                accel_sign = "+" if accel > 0 else ""
                
                if last_accel is None:
                    diff_str = "[dim]Initial[/dim]"
                else:
                    diff = accel - last_accel
                    diff_color = "red" if diff > 0 else "green"
                    diff_sign = "+" if diff > 0 else ""
                    diff_str = f"[{diff_color}]{diff_sign}{diff:.2f}[/{diff_color}]"
                    
                traj_table.add_row(
                    entry["exam_date"],
                    f"{entry['chronological_age']:.2f}",
                    f"{entry['calculated_phenoage']:.2f}",
                    f"[{accel_color}]{accel_sign}{accel:.2f}[/{accel_color}] ({diff_str})"
                )
                last_accel = accel
                
            console.print(traj_table)
            trajectory_shown = True
            
    console.print("\n" + Panel(DISCLAIMER_TEXT, title="[bold yellow]Disclaimer & Reference[/bold yellow]"))

@main.command()
def info():
    """Display information about PhenoAge and its scientific basis."""
    console.print(Panel(INFO_TEXT, title="[bold cyan]PhenoAge Information[/bold cyan]", border_style="cyan"))
    console.print(Panel(DISCLAIMER_TEXT, title="[bold yellow]Disclaimer & Reference[/bold yellow]", border_style="yellow"))

if __name__ == "__main__":
    main()
