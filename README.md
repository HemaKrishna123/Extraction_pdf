# SOC 1 Report Analyzer

A Python application that processes SOC 1 audit reports (PDFs) and extracts key information using the Genesis API, exporting results to Excel.

## Project Structure

```
SOC/
├── genesis_client.py          # Genesis API client (provides LLM prompts & API calls)
├── main.py                    # Main processing pipeline (reads PDFs → Excel)
├── requirements.txt           # Python dependencies
├── .env                       # Configuration (API keys - not in git)
├── venv/                      # Python virtual environment
├── input/                     # Place SOC 1 PDF files here
├── output/                    # Generated Excel files saved here
├── data/                      # Cache and temporary files
└── logs/                      # Processing logs
```

## Setup Instructions

### 1. Prerequisites
- Python 3.9+
- macOS/Linux/Windows
- `.env` file with GENESIS API credentials

### 2. Install Dependencies

```bash
cd /Users/hema/Downloads/SOC

# Activate virtual environment
source venv/bin/activate

# Install packages
pip install -r requirements.txt
```

### 3. Configuration

Ensure your `.env` file has:
```
GENESIS_API_KEY=your_api_key_here
GENESIS_MODEL=Haiku4.5
```

## Usage

### 1. Add Input Files

Place SOC 1 PDF reports in the `input/` folder:
```
input/
├── vendor_soc1_2024.pdf
├── vendor_soc1_2023.pdf
└── bridge_letter.pdf
```

### 2. Run Processing

```bash
# Activate venv (if not already active)
source venv/bin/activate

# Run the pipeline
python main.py
```

### 3. View Results

Excel file will be generated in `output/`:
```
output/
└── SOC1_Analysis_Results.xlsx
```

The Excel file contains 3 sheets:

#### Sheet 1: Summary
Core information for each processed document:
- **Filename** - PDF filename
- **Vendor** - Service provider name
- **Classification** - SOC Report vs Bridge Letter
- **Coverage Period** - Audit start and end dates
- **CUEC Count** - Number of Complementary User Entity Controls
- **Subservice Org Count** - Number of subservice organizations
- **Confidence Scores** - API confidence levels (0-1)
- **Status & Errors** - Processing status and any errors

#### Sheet 2: CUECs (Complementary User Entity Controls)
Detailed list of all extracted user entity responsibilities:
- **Vendor** - Service provider
- **Control Objective** - Reference ID (CO1, CO2, etc.)
- **Description** - Full responsibility text

#### Sheet 3: Subservice Organizations
All subservice organizations identified in the reports:
- **Vendor** - Service provider
- **Organization Name** - Subservice org name
- **Service Description** - Services provided

## Extracted Data

The analyzer extracts:

1. **Document Classification**
   - Type: SOC Report vs Bridge Letter
   - Confidence: 0.0-1.0

2. **Coverage Period**
   - Start date (YYYY-MM-DD)
   - End date (YYYY-MM-DD)

3. **Complementary User Entity Controls (CUECs)**
   - Control objectives
   - Detailed descriptions of user responsibilities

4. **Subservice Organizations**
   - Names and services provided

5. **Document Metadata**
   - Page count
   - File size
   - Text length

## Caching

API responses are cached in `data/genesis_cache.json` to:
- Avoid redundant API calls
- Improve performance
- Reduce costs

To clear cache:
```bash
rm data/genesis_cache.json
```

## Logging

Processing logs are saved to `logs/soc_processor.log`

View logs:
```bash
tail -f logs/soc_processor.log
```

## Error Handling

- **Access Issues**: Check `.env` file has correct API key
- **PDF Read Errors**: Verify PDF is valid and not corrupted
- **API Failures**: Check network connectivity and API status
- **Excel Export Issues**: Ensure `output/` folder is writable

## Troubleshooting

### Virtual Environment Issues
```bash
# Recreate venv if issues occur
rm -rf venv
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### Missing Dependencies
```bash
pip install -r requirements.txt --upgrade
```

### Check Logs
```bash
cat logs/soc_processor.log
```

## Advanced Usage

### Process Single File with Debug Logging

Edit `main.py` temporarily to add:
```python
logger.enable("genesis_client")  # Enable debug logging
```

### Modify Excel Output Format

Edit `export_to_excel()` function in `main.py` to customize:
- Column widths
- Header styling
- Data formatting
- Additional sheets

## Requirements

- **openai** >= 1.3.0 - OpenAI client SDK
- **loguru** >= 0.7.0 - Logging
- **openpyxl** >= 3.1.0 - Excel file generation
- **pypdf** >= 3.17.0 - PDF text extraction
- **python-dotenv** >= 1.0.0 - Environment variable loading

## File Descriptions

| File | Purpose |
|------|---------|
| `genesis_client.py` | Genesis API client with task prompts |
| `main.py` | Main processing pipeline |
| `requirements.txt` | Python package dependencies |
| `.env` | API credentials (keep private) |

## API Tasks Supported

- `coverage_period` - Extract audit coverage dates
- `document_classification` - Classify as SOC Report or Bridge Letter
- `cuec_extraction` - Extract Complementary User Entity Controls
- `subservice_org` - Extract subservice organizations
- `finding_classification` - Identify audit findings
- `remediation_status` - Classify remediation status
- `cuec_semantic_diff` - Compare CUEC changes year-over-year

## Notes

- Requires valid Genesis API credentials
- First run may be slower (API calls not cached)
- Subsequent runs faster (cached results reused)
- PDF processing depends on text extraction quality
- Large PDFs may take longer to process

---

**Author**: Your Name  
**Last Updated**: April 2026
