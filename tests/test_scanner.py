"""Test suite for DOM scanner element and submit button detection."""

from agents.browser_agent import BrowserAgent
from agents.dom_scanner import DOMScanner


SAMPLE_JOB_FORM_HTML = """
<!DOCTYPE html>
<html>
<head><title>Job Application Form</title></head>
<body>
    <form id="job-app">
        <label for="first-name">First Name</label>
        <input type="text" id="first-name" name="first_name" required />

        <label for="last-name">Last Name</label>
        <input type="text" id="last-name" name="last_name" required />

        <label for="email">Email Address</label>
        <input type="email" id="email" name="email" placeholder="you@domain.com" required />

        <label for="phone">Phone Number</label>
        <input type="tel" id="phone" name="phone" />

        <label for="resume-file">Upload Resume</label>
        <input type="file" id="resume-file" name="resume" />

        <label for="experience">Years of Experience</label>
        <select id="experience" name="years_exp">
            <option value="">Select experience</option>
            <option value="entry">0-2 years</option>
            <option value="mid">3-5 years</option>
            <option value="senior">5+ years</option>
        </select>

        <label for="cover-letter">Why are you interested in this role?</label>
        <textarea id="cover-letter" name="cover_letter" rows="4"></textarea>

        <label>
            <input type="checkbox" id="terms" name="agree_terms" />
            I agree to the privacy policy
        </label>

        <button type="submit" id="btn-submit">Submit Application</button>
    </form>
</body>
</html>
"""


def test_dom_scanner_detection():
    agent = BrowserAgent(headless=True)
    try:
        agent.start()
        agent.page.set_content(SAMPLE_JOB_FORM_HTML)

        scanner = DOMScanner(agent.page)
        fields = scanner.scan_form_fields()

        # Check detected count (8 input/select/textarea elements)
        assert len(fields) >= 8, f"Expected at least 8 fields, found {len(fields)}"

        # Verify field types and labels
        field_types = {f.name: f.field_type for f in fields}
        assert field_types.get("first_name") == "text"
        assert field_types.get("email") == "email"
        assert field_types.get("phone") == "tel"
        assert field_types.get("resume") == "file"
        assert field_types.get("years_exp") == "select"
        assert field_types.get("cover_letter") == "textarea"
        assert field_types.get("agree_terms") == "checkbox"

        # Verify select options
        exp_field = next(f for f in fields if f.name == "years_exp")
        assert "3-5 years" in exp_field.options

        # Verify submit button
        submit_btn = scanner.find_submit_button()
        assert submit_btn is not None
        assert "Submit" in submit_btn.label

        print("[test] DOM scanner detected all fields and submit button successfully.")

        # Test edge case: blank page
        agent.page.set_content("<html><body><h1>No Form Here</h1></body></html>")
        blank_fields = scanner.scan_form_fields()
        assert len(blank_fields) == 0
        assert scanner.find_submit_button() is None
        print("[test] Edge case (blank page) passed without error.")

    finally:
        agent.close()


if __name__ == "__main__":
    test_dom_scanner_detection()

