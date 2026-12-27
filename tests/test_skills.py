import pathlib

from agents.builder.skills.scripts.validate_report import REQUIRED_SECTIONS, validate_report
from agents.researcher.skills.scripts.validate_l10n import validate_l10n_bundle

FIXTURE = pathlib.Path(__file__).parent.parent / "fixtures" / "sample_l10n_bundle.json"


def test_validate_l10n_bundle_catches_all_defect_types():
    result = validate_l10n_bundle(FIXTURE.read_text(encoding="utf-8"))
    assert result["success"] is True
    issue_types = {i["type"] for i in result["issues"]}
    assert "placeholder_mismatch" in issue_types
    assert "glossary_violation" in issue_types
    assert "length_overflow" in issue_types
    assert "rtl_bidi_warning" in issue_types


def test_validate_l10n_bundle_invalid_json():
    assert validate_l10n_bundle("{bad")["success"] is False


def test_validate_report_checks_required_sections():
    complete = "\n\n".join(f"{s}\nBody" for s in REQUIRED_SECTIONS)
    assert validate_report(complete)["success"] is True
    assert validate_report("## Release Readiness Summary\nPartial")["success"] is False
