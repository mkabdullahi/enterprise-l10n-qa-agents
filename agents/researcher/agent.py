import pathlib

from google.adk.agents import Agent
from google.adk.skills import load_skill_from_dir
from google.adk.tools.skill_toolset import SkillToolset

from shared.llm_factory import create_llm

skill_dir = pathlib.Path(__file__).parent / "skills"
researcher_skill = load_skill_from_dir(skill_dir)
researcher = Agent(
    name="researcher",
    model=create_llm(),
    instruction="""
    You are a senior Global Localization QA Architect.
    Inspect the submitted translation bundle using your validation skill tool.
    Report placeholder mismatches, glossary violations, UI expansion overflows, RTL/bidi issues, and regulatory tone notes.
    Fix every item flagged by prior judge feedback.
    """,
    tools=[SkillToolset(skills=[researcher_skill])],
)
root_agent = researcher
