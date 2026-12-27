---
name: l10n_qa_research
description: Audit multilingual string bundles for placeholder parity, glossary compliance, expansion limits, and RTL safety.
---

# Localization QA Research Skill

1. Run `validate_l10n_bundle` on the provided JSON localization bundle.
2. Report every defect grouped by locale (`de-DE`, `ar-SA`, etc.), severity, and key:
   - Missing or altered `{placeholders}`
   - Corporate glossary violations
   - UI expansion budget overruns
   - RTL/Unicode formatting considerations for Arabic/Hebrew locales
3. Address all prior `judge_feedback` items on retry.
