"""Shared Pydantic contracts for enterprise localization QA."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class JudgeFeedback(BaseModel):
    status: Literal["pass", "fail"] = Field(
        description="Whether the localization QA findings are release-ready ('pass') or incomplete ('fail')."
    )
    severity: Literal["low", "medium", "high", "critical"] = Field(
        default="medium",
        description="Highest severity defect found across target locales.",
    )
    feedback: str = Field(
        description="Missing glossary, placeholder, RTL, or regulatory checks if 'fail'; brief confirmation if 'pass'."
    )
