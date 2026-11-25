"""Test suite for LangGraph application workflow execution."""

import os
from graph.workflow import build_application_workflow, HandOffState


SAMPLE_WORKFLOW_FORM = """
<!DOCTYPE html>
<html>
<head><title>Engineering Application</title></head>
<body>
    <form id="app-form">
        <label for="first_name">First Name</label>
        <input type="text" id="first_name" name="first_name" />

        <label for="last_name">Last Name</label>
        <input type="text" id="last_name" name="last_name" />

        <label for="email">Email</label>
        <input type="email" id="email" name="email" />

        <label for="phone">Phone</label>
        <input type="tel" id="phone" name="phone" />

        <label for="about">Why should we hire you?</label>
        <textarea id="about" name="about_you"></textarea>

        <button type="submit" id="submit-app">Submit Application</button>
    </form>
</body>
</html>
"""


def test_workflow_graph_compilation_and_execution():
    app = build_application_workflow()
    assert app is not None

    # Test with inline data URL so test is 100% self-contained and reproducible
    data_url = "data:text/html," + SAMPLE_WORKFLOW_FORM.replace("\n", "").replace("  ", "")

    initial_state: HandOffState = {
        "job_url": data_url,
        "resume_path": "config/resume.example.json",
        "job_description": "We are seeking a proactive engineer with Python expertise.",
        "user_approved": False,  # Don't click submit in test
    }

    final_state = app.invoke(initial_state)

    try:
        assert final_state["status"] == "reviewed"
        assert len(final_state["filled_fields"]) >= 4, "Expected at least 4 personal fields filled"
        assert len(final_state["generated_answers"]) >= 1, "Expected answer generated for textarea"

        # Check browser DOM values directly
        agent = final_state["browser_agent"]
        assert agent.page.input_value("#first_name") == "John"
        assert agent.page.input_value("#last_name") == "Doe"
        assert agent.page.input_value("#email") == "john.doe@example.com"
        assert len(agent.page.input_value("#about")) > 10, "Textarea answer was not injected into page"

        print("[test] LangGraph end-to-end workflow executed successfully.")
    finally:
        if "browser_agent" in final_state and final_state["browser_agent"]:
            final_state["browser_agent"].close()
        if os.path.exists("debug_screenshot.png"):
            os.remove("debug_screenshot.png")


if __name__ == "__main__":
    test_workflow_graph_compilation_and_execution()


MULTI_STEP_FORM = """
<!DOCTYPE html>
<html>
<head><title>Multi-Step Portal</title></head>
<body>
    <div id="step1">
        <label for="first_name">First Name</label>
        <input type="text" id="first_name" name="first_name" />
        <label for="last_name">Last Name</label>
        <input type="text" id="last_name" name="last_name" />
        <button type="button" id="next-btn" onclick="document.getElementById('step1').style.display='none'; document.getElementById('step2').style.display='block';">Save &amp; Continue</button>
    </div>
    <div id="step2" style="display:none;">
        <label for="email">Email</label>
        <input type="email" id="email" name="email" />
        <label for="about">Why should we hire you?</label>
        <textarea id="about" name="about_you"></textarea>
        <button type="submit" id="submit-app">Submit Application</button>
    </div>
</body>
</html>
"""


def test_multi_step_workflow():
    app = build_application_workflow()
    data_url = "data:text/html," + MULTI_STEP_FORM.replace("\n", "").replace("  ", "")

    initial_state: HandOffState = {
        "job_url": data_url,
        "resume_path": "config/resume.example.json",
        "job_description": "Backend Python role.",
        "user_approved": False,
    }

    final_state = app.invoke(initial_state)

    try:
        assert final_state["status"] == "reviewed"
        filled_keys = {f.get("field_name") or f.get("label") for f in final_state["filled_fields"]}
        assert "first_name" in filled_keys, f"Step 1 first_name missing from {filled_keys}"
        assert "email" in filled_keys, f"Step 2 email missing from {filled_keys}"
        assert len(final_state["generated_answers"]) >= 1, "Expected Step 2 subjective answer"
        assert final_state.get("submit_button") is not None, "Expected final submit button detected"
        print("[test] Multi-step workflow test passed successfully.")
    finally:
        if "browser_agent" in final_state and final_state["browser_agent"]:
            final_state["browser_agent"].close()
        if os.path.exists("debug_screenshot.png"):
            os.remove("debug_screenshot.png")


