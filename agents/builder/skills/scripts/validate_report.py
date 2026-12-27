"""Deterministic validator for Localization QA Release Reports."""

from __future__ import annotations

from typing import Any

REQUIRED_SECTIONS = [
    "## Release Readiness Summary",
    "## Defect Breakdown by Locale",
    "## Corrected Translations",
    "## Regulatory & Glossary Sign-Off",
    "## Automation Recommendations",
]


def validate_report(markdown_text: str) -> dict[str, Any]:
    missing = [section for section in REQUIRED_SECTIONS if section not in markdown_text]
    return {
        "success": len(missing) == 0,
        "missing_sections": missing,
        "message": "Report valid." if not missing else f"Missing sections: {', '.join(missing)}",
    }
