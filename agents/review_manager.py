"""Interactive Human-in-the-Loop review and approval manager."""

from typing import Any, Dict, List, Optional
from pydantic import BaseModel


class ReviewDecision(BaseModel):
    """Candidate's decision on the filled application."""
    approved: bool
    action: str  # 'approve', 'edit', 'skip'
    modified_answers: Dict[str, str] = {}


class ReviewManager:
    """Formats review screen and handles user approval or edit inputs."""

    @staticmethod
    def render_summary(
        job_url: str,
        page_title: str,
        filled_fields: List[Dict[str, Any]],
        generated_answers: Dict[str, str],
        submit_btn: Optional[Dict[str, Any]],
    ) -> None:
        """Render a clean summary of all filled data to console."""
        print("\n" + "=" * 65)
        print("          📋 APPLICATION REVIEW & APPROVAL SCREEN")
        print("=" * 65)
        print(f"Target URL: {job_url}")
        print(f"Page Title: {page_title}")
        print("-" * 65)

        print("\n[PROFILE FIELDS FILLED]:")
        if filled_fields:
            for item in filled_fields:
                lbl = item.get("label") or item.get("field_name") or item.get("selector")
                val = item.get("value_filled")
                print(f"  ✓ {lbl:<25} : {val}")
        else:
            print("  (None)")

        print("\n[AI-GENERATED RESPONSES]:")
        if generated_answers:
            for selector, ans in generated_answers.items():
                print(f"  🤖 Field [{selector}]:")
                print(f"     \"{ans}\"")
        else:
            print("  (No subjective questions were required)")

        print("-" * 65)
        if submit_btn:
            print(f"Submit Trigger: '{submit_btn.get('label')}' ({submit_btn.get('selector')})")
        else:
            print("Submit Trigger: (No submit button detected)")
        print("=" * 65)

    @staticmethod
    def get_decision(
        interactive: bool = True,
        auto_approve: bool = False,
        mock_input: Optional[str] = None
    ) -> ReviewDecision:
        """Obtain user decision: Approve [A], Edit [E], or Skip [S]."""
        if not interactive or auto_approve:
            print("[review] Auto-approve mode enabled.")
            return ReviewDecision(approved=True, action="approve")

        if mock_input:
            user_choice = mock_input.strip().upper()
        else:
            user_choice = input("\nDo you approve submitting this application? [A]pprove / [S]kip / [E]dit: ").strip().upper()

        if user_choice.startswith("A"):
            return ReviewDecision(approved=True, action="approve")
        elif user_choice.startswith("E"):
            return ReviewDecision(approved=False, action="edit")
        else:
            return ReviewDecision(approved=False, action="skip")

