"""Test suite for human review manager."""

from agents.review_manager import ReviewManager, ReviewDecision


def test_review_manager_rendering():
    filled = [
        {"label": "First Name", "value_filled": "John", "selector": "#fn"},
        {"label": "Email", "value_filled": "john@example.com", "selector": "#em"},
    ]
    answers = {"#about": "I have 3 years of experience in Python automation."}
    btn = {"label": "Submit Application", "selector": "#submit"}

    # Should render cleanly without error
    ReviewManager.render_summary(
        job_url="https://example.com/jobs/123",
        page_title="Job Application",
        filled_fields=filled,
        generated_answers=answers,
        submit_btn=btn,
    )


def test_review_manager_decisions():
    # Approve
    dec_a = ReviewManager.get_decision(interactive=True, mock_input="A")
    assert dec_a.approved is True
    assert dec_a.action == "approve"

    # Skip
    dec_s = ReviewManager.get_decision(interactive=True, mock_input="S")
    assert dec_s.approved is False
    assert dec_s.action == "skip"

    # Edit
    dec_e = ReviewManager.get_decision(interactive=True, mock_input="E")
    assert dec_e.approved is False
    assert dec_e.action == "edit"

    # Auto approve
    dec_auto = ReviewManager.get_decision(interactive=False, auto_approve=True)
    assert dec_auto.approved is True
    print("[test] Human review manager tests passed successfully.")


if __name__ == "__main__":
    test_review_manager_rendering()
    test_review_manager_decisions()

