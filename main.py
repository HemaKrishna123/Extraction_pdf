#!/usr/bin/env python3
"""
Main processor: Reads SOC 1 PDFs from input/, analyzes them using Genesis API,
and exports results to output/ as Excel files.
"""

import os
import sys
from pathlib import Path
from pypdf import PdfReader
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from loguru import logger
import json

# Import the Genesis client
from genesis_client import call_genesis

# Setup logging
logger.remove()
logger.add(sys.stdout, format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | {message}")
logger.add("logs/soc_processor.log", rotation="500 MB", format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {message}")

# Paths
INPUT_DIR = Path("input")
OUTPUT_DIR = Path("output")
LOG_DIR = Path("logs")

# Ensure directories exist
LOG_DIR.mkdir(exist_ok=True)
OUTPUT_DIR.mkdir(exist_ok=True)


# ─────────────────────────────────────────────
# PDF Processing Functions
# ─────────────────────────────────────────────

def extract_text_from_pdf(pdf_path: Path) -> str:
    """Extract all text from a PDF file."""
    try:
        reader = PdfReader(pdf_path)
        text = ""
        for page in reader.pages:
            text += page.extract_text() + "\n"
        return text
    except Exception as e:
        logger.error(f"Failed to extract text from {pdf_path}: {e}")
        return ""


def get_pdf_metadata(pdf_path: Path, text: str) -> dict:
    """Extract basic metadata from PDF."""
    return {
        "filename": pdf_path.name,
        "page_count": len(PdfReader(pdf_path).pages),
        "file_size_kb": pdf_path.stat().st_size / 1024,
        "text_length": len(text)
    }


def process_pdf(pdf_path: Path, vendor_name: str = None) -> dict:
    """
    Process a single SOC 1 PDF and extract key information.
    
    Returns:
        dict with extracted data for Excel export
    """
    logger.info(f"Processing: {pdf_path.name}")
    
    # Extract text
    text = extract_text_from_pdf(pdf_path)
    if not text:
        logger.error(f"No text extracted from {pdf_path}")
        return None
    
    metadata = get_pdf_metadata(pdf_path, text)
    vendor = vendor_name or Path(pdf_path.stem).name
    
    # Get first 500 chars for classification
    content_preview = text[:500]
    
    result = {
        "filename": metadata["filename"],
        "vendor": vendor,
        "page_count": metadata["page_count"],
        "file_size_kb": round(metadata["file_size_kb"], 2),
        "status": "processed",
        "errors": []
    }
    
    # Task 1: Classify document
    logger.debug(f"  → Classifying document...")
    classification = call_genesis(
        "document_classification",
        filename=metadata["filename"],
        page_count=metadata["page_count"],
        content=content_preview
    )
    
    if classification:
        result["classification"] = classification.get("classification", "N/A")
        result["classification_confidence"] = round(classification.get("confidence", 0), 3)
        result["classification_reason"] = classification.get("reason", "")
        logger.info(f"  ✓ Classification: {result['classification']} ({result['classification_confidence']})")
    else:
        result["classification"] = "N/A"
        result["classification_confidence"] = 0
        result["classification_reason"] = "API call failed"
        result["errors"].append("Classification failed")
    
    # Task 2: Extract coverage period
    logger.debug(f"  → Extracting coverage period...")
    # Look for Section 1 content (first significant content chunk)
    section1_content = text[:2000]  # First 2000 chars likely contain Section 1
    
    coverage = call_genesis(
        "coverage_period",
        vendor=vendor,
        content=section1_content
    )
    
    if coverage:
        result["coverage_start"] = coverage.get("start_date", "N/A")
        result["coverage_end"] = coverage.get("end_date", "N/A")
        logger.info(f"  ✓ Coverage: {result['coverage_start']} to {result['coverage_end']}")
    else:
        result["coverage_start"] = "N/A"
        result["coverage_end"] = "N/A"
        result["errors"].append("Coverage period extraction failed")
    
    # Task 3: Extract CUECs (Complementary User Entity Controls)
    logger.debug(f"  → Extracting CUECs...")
    # Look for CUEC section (usually later in document)
    cuec_content = text[len(text)//2:]  # Second half of document
    
    cuecs_result = call_genesis(
        "cuec_extraction",
        vendor=vendor,
        content=cuec_content
    )
    
    if cuecs_result and "cuecs" in cuecs_result:
        result["cuec_count"] = len(cuecs_result["cuecs"])
        result["cuecs"] = json.dumps(cuecs_result["cuecs"], indent=2)
        logger.info(f"  ✓ Found {result['cuec_count']} CUECs")
    else:
        result["cuec_count"] = 0
        result["cuecs"] = ""
        result["errors"].append("CUEC extraction failed")
    
    # Task 4: Extract subservice organizations
    logger.debug(f"  → Extracting subservice organizations...")
    sub_orgs = call_genesis(
        "subservice_org",
        vendor=vendor,
        content=cuec_content
    )
    
    if sub_orgs and "subservice_orgs" in sub_orgs:
        result["subservice_org_count"] = len(sub_orgs["subservice_orgs"])
        result["subservice_orgs"] = json.dumps(sub_orgs["subservice_orgs"], indent=2)
        logger.info(f"  ✓ Found {result['subservice_org_count']} subservice organizations")
    else:
        result["subservice_org_count"] = 0
        result["subservice_orgs"] = ""
        result["errors"].append("Subservice org extraction failed")
    
    if result["errors"]:
        logger.warning(f"  ⚠ Errors: {', '.join(result['errors'])}")
    
    return result


# ─────────────────────────────────────────────
# Excel Export Functions
# ─────────────────────────────────────────────

def style_header(cell):
    """Apply header styling to a cell."""
    cell.fill = PatternFill(start_color="1F4E78", end_color="1F4E78", fill_type="solid")
    cell.font = Font(bold=True, color="FFFFFF")
    cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)


def style_border(cell):
    """Apply borders to a cell."""
    border = Border(
        left=Side(style="thin"),
        right=Side(style="thin"),
        top=Side(style="thin"),
        bottom=Side(style="thin")
    )
    cell.border = border


def export_to_excel(results: list, output_file: Path):
    """
    Export processed PDF data to Excel file.
    
    Args:
        results: List of dicts from process_pdf()
        output_file: Path to output Excel file
    """
    if not results:
        logger.warning("No results to export")
        return
    
    logger.info(f"Exporting to: {output_file}")
    
    wb = Workbook()
    
    # ─────────────────────────────────────────────
    # Sheet 1: Summary
    # ─────────────────────────────────────────────
    ws_summary = wb.active
    ws_summary.title = "Summary"
    
    # Headers
    headers = [
        "Filename", "Vendor", "Classification", "Confidence", "Coverage Start", 
        "Coverage End", "CUEC Count", "Subservice Org Count", "Page Count", 
        "File Size (KB)", "Status", "Errors"
    ]
    
    for col, header in enumerate(headers, 1):
        cell = ws_summary.cell(1, col, header)
        style_header(cell)
        style_border(cell)
    
    # Data rows
    for row, result in enumerate(results, 2):
        ws_summary.cell(row, 1, result.get("filename", "N/A"))
        ws_summary.cell(row, 2, result.get("vendor", "N/A"))
        ws_summary.cell(row, 3, result.get("classification", "N/A"))
        ws_summary.cell(row, 4, result.get("classification_confidence", 0))
        ws_summary.cell(row, 5, result.get("coverage_start", "N/A"))
        ws_summary.cell(row, 6, result.get("coverage_end", "N/A"))
        ws_summary.cell(row, 7, result.get("cuec_count", 0))
        ws_summary.cell(row, 8, result.get("subservice_org_count", 0))
        ws_summary.cell(row, 9, result.get("page_count", 0))
        ws_summary.cell(row, 10, result.get("file_size_kb", 0))
        ws_summary.cell(row, 11, result.get("status", "N/A"))
        ws_summary.cell(row, 12, "; ".join(result.get("errors", [])))
        
        # Apply borders to data cells
        for cell in ws_summary[f"A{row}:L{row}"][0]:
            style_border(cell)
    
    # Adjust column widths
    ws_summary.column_dimensions["A"].width = 25
    ws_summary.column_dimensions["B"].width = 20
    ws_summary.column_dimensions["C"].width = 18
    ws_summary.column_dimensions["D"].width = 12
    ws_summary.column_dimensions["E"].width = 15
    ws_summary.column_dimensions["F"].width = 15
    ws_summary.column_dimensions["G"].width = 12
    ws_summary.column_dimensions["H"].width = 12
    ws_summary.column_dimensions["I"].width = 12
    ws_summary.column_dimensions["J"].width = 14
    ws_summary.column_dimensions["K"].width = 12
    ws_summary.column_dimensions["L"].width = 25
    
    # ─────────────────────────────────────────────
    # Sheet 2: CUECs (Complementary User Entity Controls)
    # ─────────────────────────────────────────────
    ws_cuec = wb.create_sheet("CUECs")
    cuec_headers = ["Vendor", "Control Objective", "Description"]
    
    for col, header in enumerate(cuec_headers, 1):
        cell = ws_cuec.cell(1, col, header)
        style_header(cell)
        style_border(cell)
    
    cuec_row = 2
    for result in results:
        vendor = result.get("vendor", "N/A")
        cuecs_json = result.get("cuecs", "")
        
        if cuecs_json:
            try:
                cuecs = json.loads(cuecs_json)
                for cuec in cuecs:
                    ws_cuec.cell(cuec_row, 1, vendor)
                    ws_cuec.cell(cuec_row, 2, cuec.get("control_objective", "N/A"))
                    ws_cuec.cell(cuec_row, 3, cuec.get("description", "N/A"))
                    
                    for cell in ws_cuec[f"A{cuec_row}:C{cuec_row}"][0]:
                        style_border(cell)
                    
                    cuec_row += 1
            except json.JSONDecodeError:
                pass
    
    ws_cuec.column_dimensions["A"].width = 20
    ws_cuec.column_dimensions["B"].width = 18
    ws_cuec.column_dimensions["C"].width = 50
    
    # ─────────────────────────────────────────────
    # Sheet 3: Subservice Organizations
    # ─────────────────────────────────────────────
    ws_sub = wb.create_sheet("Subservice Orgs")
    sub_headers = ["Vendor", "Organization Name", "Service Description"]
    
    for col, header in enumerate(sub_headers, 1):
        cell = ws_sub.cell(1, col, header)
        style_header(cell)
        style_border(cell)
    
    sub_row = 2
    for result in results:
        vendor = result.get("vendor", "N/A")
        sub_orgs_json = result.get("subservice_orgs", "")
        
        if sub_orgs_json:
            try:
                sub_orgs = json.loads(sub_orgs_json)
                for org in sub_orgs:
                    ws_sub.cell(sub_row, 1, vendor)
                    ws_sub.cell(sub_row, 2, org.get("name", "N/A"))
                    ws_sub.cell(sub_row, 3, org.get("service", "N/A"))
                    
                    for cell in ws_sub[f"A{sub_row}:C{sub_row}"][0]:
                        style_border(cell)
                    
                    sub_row += 1
            except json.JSONDecodeError:
                pass
    
    ws_sub.column_dimensions["A"].width = 20
    ws_sub.column_dimensions["B"].width = 30
    ws_sub.column_dimensions["C"].width = 40
    
    # Save workbook
    wb.save(output_file)
    logger.info(f"✓ Excel file saved: {output_file}")


# ─────────────────────────────────────────────
# Main Pipeline
# ─────────────────────────────────────────────

def main():
    """Main processing pipeline."""
    logger.info("=" * 60)
    logger.info("SOC 1 PDF Analyzer - Processing Pipeline Started")
    logger.info("=" * 60)
    
    # Check for input files
    pdf_files = list(INPUT_DIR.glob("*.pdf"))
    
    if not pdf_files:
        logger.warning(f"No PDF files found in {INPUT_DIR}/")
        logger.info("Please add PDF files to the 'input' folder and try again.")
        return
    
    logger.info(f"Found {len(pdf_files)} PDF file(s) to process")
    
    # Process each PDF
    results = []
    for pdf_path in pdf_files:
        try:
            result = process_pdf(pdf_path)
            if result:
                results.append(result)
        except Exception as e:
            logger.error(f"Error processing {pdf_path.name}: {e}")
    
    # Export results
    if results:
        output_file = OUTPUT_DIR / "SOC1_Analysis_Results.xlsx"
        export_to_excel(results, output_file)
        logger.info(f"\n✓ Processing complete! Processed {len(results)} file(s)")
        logger.info(f"✓ Results saved to: {output_file}")
    else:
        logger.error("No results to export")
    
    logger.info("=" * 60)


if __name__ == "__main__":
    main()
