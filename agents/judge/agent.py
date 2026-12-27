from google.adk.agents import Agent

from shared.llm_factory import create_llm
from shared.schemas import JudgeFeedback

judge = Agent(
    name="judge",
    model=create_llm(),
    instruction="""
    You are a strict Localization Release Gatekeeper.
    Evaluate 'research_findings' against the submitted bundle.
    Return status='fail' if placeholder integrity, glossary compliance, expansion limits, or RTL/regulatory checks are missing.
    Return status='pass' only when every locale defect and remediation step is clearly documented.
    """,
    output_schema=JudgeFeedback,
    disallow_transfer_to_parent=True,
    disallow_transfer_to_peers=True,
)
root_agent = judge
