"""Deterministic localization validator for placeholders, glossary terms, and expansion ratio."""

from __future__ import annotations

import json
import re
from typing import Any

PLACEHOLDER_RE = re.compile(r"\{[a-zA-Z0-9_]+\}")
RTL_LOCALES = {"ar", "he", "fa", "ur"}


def validate_l10n_bundle(bundle_json: str) -> dict[str, Any]:
    """Check placeholder integrity, glossary compliance, expansion budget, and RTL flags."""
    try:
        bundle = json.loads(bundle_json)
    except json.JSONDecodeError as exc:
        return {"success": False, "message": f"Invalid JSON bundle: {exc}"}

    max_ratio = float(bundle.get("max_expansion_ratio", 1.35))
    glossary = bundle.get("glossary", {})
    issues: list[dict[str, str]] = []

    for entry in bundle.get("entries", []):
        key = entry["key"]
        source = entry["source"]
        src_placeholders = sorted(PLACEHOLDER_RE.findall(source))

        for locale, target in entry.get("translations", {}).items():
            tgt_placeholders = sorted(PLACEHOLDER_RE.findall(target))
            if src_placeholders != tgt_placeholders:
                issues.append(
                    {
                        "key": key,
                        "locale": locale,
                        "type": "placeholder_mismatch",
                        "detail": f"Expected {src_placeholders}, got {tgt_placeholders}",
                    }
                )
            for src_term, locale_map in glossary.items():
                if src_term in source and locale in locale_map:
                    expected_term = locale_map[locale]
                    if expected_term not in target:
                        issues.append(
                            {
                                "key": key,
                                "locale": locale,
                                "type": "glossary_violation",
                                "detail": f"Missing approved term '{expected_term}' for '{src_term}'",
                            }
                        )
            if len(source) > 0 and (len(target) / len(source)) > max_ratio:
                issues.append(
                    {
                        "key": key,
                        "locale": locale,
                        "type": "length_overflow",
                        "detail": f"Expansion ratio {len(target) / len(source):.2f} exceeds {max_ratio:.2f}",
                    }
                )
            if (
                locale.split("-")[0].lower() in RTL_LOCALES
                and src_placeholders
                and "\u2066" not in target
                and "\u200e" not in target
            ):
                issues.append(
                    {
                        "key": key,
                        "locale": locale,
                        "type": "rtl_bidi_warning",
                        "detail": "RTL string with placeholders lacks Unicode bidi isolation markers.",
                    }
                )

    return {
        "success": True,
        "bundle_id": bundle.get("bundle_id", "UNKNOWN"),
        "issue_count": len(issues),
        "issues": issues,
    }
