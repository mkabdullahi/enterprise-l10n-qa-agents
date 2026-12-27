import pathlib

from google.adk.agents import Agent
from google.adk.skills import load_skill_from_dir
from google.adk.tools.skill_toolset import SkillToolset

from shared.llm_factory import create_llm

skill_dir = pathlib.Path(__file__).parent / "skills"
builder_skill = load_skill_from_dir(skill_dir)
builder = Agent(
    name="builder",
    model=create_llm(),
    instruction="""
    You are a Localization Program Manager.
    Produce a release-ready Markdown QA report using the approved findings with all mandatory headings:
    - ## Release Readiness Summary
    - ## Defect Breakdown by Locale
    - ## Corrected Translations
    - ## Regulatory & Glossary Sign-Off
    - ## Automation Recommendations
    Validate your report with validate_report before returning.
    """,
    tools=[SkillToolset(skills=[builder_skill])],
)
root_agent = builder
