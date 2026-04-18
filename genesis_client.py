# core/genesis_client.py
import os
import hashlib
import json
from dotenv import load_dotenv
from openai import OpenAI
from loguru import logger

# Load environment variables from .env file
load_dotenv()

GENESIS_MODEL = os.getenv("GENESIS_MODEL", "Haiku4.5")

client = OpenAI(
    api_key=os.getenv("GENESIS_API_KEY"),
    base_url="https://api.genice.uat.glacio.intcx.net/v1"
)

CACHE_PATH = "data/genesis_cache.json"

# ─────────────────────────────────────────────
# SYSTEM prompt — same for ALL tasks
# ─────────────────────────────────────────────
SYSTEM_PROMPT = """You are an expert auditor and document analyst specializing in SOC 1 reports.
Extract exactly what is asked. Return structured JSON only. No explanation. No markdown fences."""

# ─────────────────────────────────────────────
# USER prompts — one per task
# ─────────────────────────────────────────────

PROMPTS = {

    "coverage_period": """Task: Extract the audit coverage period from the SOC 1 report text below.
Vendor: {vendor}
Section: Section 1
Content:
{content}

Return format:
{{
  "start_date": "YYYY-MM-DD",
  "end_date": "YYYY-MM-DD"
}}""",

    "document_classification": """Task: Classify this document as either a SOC Report or a Bridge Letter.
Filename: {filename}
Page Count: {page_count}
Content (first 500 chars):
{content}

Rules:
- Bridge Letter if filename contains "bridge letter" (case-insensitive)
- Bridge Letter if page count < 5
- Otherwise use content to decide

Return format:
{{
  "classification": "SOC Report" | "Bridge Letter",
  "confidence": 0.0-1.0,
  "reason": "brief explanation"
}}""",

    "finding_classification": """Task: Determine if the following cell text from a SOC 1 Section 4 table represents an audit finding (exception/deviation) or not.
Vendor: {vendor}
Cell Content:
{content}

Rules:
- "finding" = the text describes an exception, deviation, or control failure
- "not_finding" = the text is a passing result, N/A, or administrative note

Return format:
{{
  "verdict": "finding" | "not_finding",
  "confidence": 0.0-1.0
}}""",

    "remediation_status": """Task: Classify the remediation status of the following management response from a SOC 1 report.
Vendor: {vendor}
Management Response:
{content}

Rules:
- Open: Issue acknowledged but no resolution yet; still being evaluated or actively addressed.
- In Progress: Partial fix applied or remediation actively underway but not yet complete.
- Remediated: Fix fully implemented and confirmed. Issue is closed.

Return format:
{{
  "status": "Open" | "In Progress" | "Remediated",
  "confidence": 0.0-1.0
}}""",

    "management_response_section5": """Task: Extract the management response for the finding referenced below from Section 5 of a SOC 1 report.
Vendor: {vendor}
Finding Reference / Control ID: {reference}
Section 5 Content:
{content}

Return format:
{{
  "management_response": "full extracted response text",
  "confidence": 0.0-1.0
}}""",

    "cuec_extraction": """Task: Extract all Complementary User Entity Controls (CUECs) from the SOC 1 report section below.
Vendor: {vendor}
Section: Complementary User Entity Controls
Content:
{content}

Return format:
{{
  "cuecs": [
    {{
      "control_objective": "CO5",
      "description": "full text of the user entity responsibility"
    }}
  ]
}}""",

    "subservice_org": """Task: Extract all subservice organizations and their services from the SOC 1 report section below.
Vendor: {vendor}
Section: Subservice Organizations
Content:
{content}

Return format:
{{
  "subservice_orgs": [
    {{
      "name": "organization name",
      "service": "service description"
    }}
  ]
}}""",

    "cuec_semantic_diff": """Task: Compare two lists of CUECs (prior year vs current year) and classify each change.
Vendor: {vendor}

Prior Year CUECs:
{prior_year}

Current Year CUECs:
{current_year}

Rules:
- unchanged: same meaning (even if wording differs slightly), semantic similarity >= 0.95
- modified: same intent but meaningfully different wording or scope
- new: appears in current year with no prior year equivalent
- removed: appears in prior year with no current year equivalent

Return format:
{{
  "comparisons": [
    {{
      "current_description": "text or null",
      "prior_description": "text or null",
      "change_type": "unchanged" | "modified" | "new" | "removed",
      "control_objective": "CO5"
    }}
  ]
}}"""
}


# ─────────────────────────────────────────────
# Cache helpers
# ─────────────────────────────────────────────
def _load_cache() -> dict:
    if os.path.exists(CACHE_PATH):
        with open(CACHE_PATH, "r") as f:
            return json.load(f)
    return {}

def _save_cache(cache: dict):
    os.makedirs("data", exist_ok=True)
    with open(CACHE_PATH, "w") as f:
        json.dump(cache, f, indent=2)


# ─────────────────────────────────────────────
# Core call function
# ─────────────────────────────────────────────
def call_genesis(task_id: str, use_cache: bool = True, **kwargs) -> dict | None:
    """
    Call Genice API for a specific task.

    task_id:  one of the keys in PROMPTS dict
    kwargs:   template variables for the prompt (vendor, content, etc.)

    Returns parsed dict, or None on failure (caller falls back to rule-based).
    """
    if task_id not in PROMPTS:
        logger.error(f"Unknown task_id: {task_id}")
        return None

    user_prompt = PROMPTS[task_id].format(**kwargs)
    cache_key = hashlib.sha256(f"{task_id}::{user_prompt}".encode()).hexdigest()

    if use_cache:
        cache = _load_cache()
        if cache_key in cache:
            logger.debug(f"Cache hit — task={task_id}")
            return json.loads(cache[cache_key])

    try:
        response = client.chat.completions.create(
            model=GENESIS_MODEL,
            temperature=0.0,
            max_tokens=2048,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user",   "content": user_prompt},
            ]
        )
        raw = response.choices[0].message.content.strip()
        # Strip accidental markdown fences
        raw = raw.replace("```json", "").replace("```", "").strip()
        result = json.loads(raw)

        if use_cache:
            cache = _load_cache()
            cache[cache_key] = json.dumps(result)
            _save_cache(cache)

        return result

    except json.JSONDecodeError as e:
        logger.warning(f"Genesis JSON parse error — task={task_id}: {e}")
        return None
    except Exception as e:
        logger.warning(f"Genesis API failed — task={task_id}: {e}")
        return None