"""Test suite for rule-based form filler."""

from agents.browser_agent import BrowserAgent
from agents.dom_scanner import DOMScanner
from agents.form_filler import FormFiller
from utils.resume_loader import load_resume_profile


TEST_FORM_HTML = """
<!DOCTYPE html>
<html>
<body>
    <form>
        <label for="first-name">First Name</label>
        <input type="text" id="first-name" name="first_name" />

        <label for="last-name">Last Name</label>
        <input type="text" id="last-name" name="last_name" />

        <label for="email">Email</label>
        <input type="email" id="email" name="email" />

        <label for="phone">Phone</label>
        <input type="tel" id="phone" name="phone" />

        <label for="cover-letter">Why are you interested in this position?</label>
        <textarea id="cover-letter" name="cover_letter"></textarea>
    </form>
</body>
</html>
"""


def test_form_filler_matching_and_filling():
    agent = BrowserAgent(headless=True)
    try:
        agent.start()
        agent.page.set_content(TEST_FORM_HTML)

        profile = load_resume_profile("config/resume.example.json")
        scanner = DOMScanner(agent.page)
        fields = scanner.scan_form_fields()

        filler = FormFiller(agent.page, profile)
        result = filler.fill_all(fields)

        # 4 personal fields filled
        assert len(result.filled_fields) == 4, f"Expected 4 filled fields, got {len(result.filled_fields)}"

        # 1 unmapped field (cover_letter) left for AI
        assert len(result.unmapped_fields) == 1, f"Expected 1 unmapped field, got {len(result.unmapped_fields)}"
        assert result.unmapped_fields[0].name == "cover_letter"

        # Verify page actual input values
        assert agent.page.input_value("#first-name") == "John"
        assert agent.page.input_value("#last-name") == "Doe"
        assert agent.page.input_value("#email") == "john.doe@example.com"
        assert agent.page.input_value("#phone") == "+1-555-0123"

        print("[test] Form filler test passed: fields verified inside page DOM.")
    finally:
        agent.close()


def test_form_filler_disclosures_and_select():
    html = """
    <html>
    <body>
        <form>
            <label for="disability">Do you have a disability?</label>
            <select id="disability" name="disability_status">
                <option value="">Select an option</option>
                <option value="yes">Yes, I have a disability</option>
                <option value="no">No, I do not have a disability</option>
            </select>

            <label for="veteran">Are you a veteran?</label>
            <select id="veteran" name="veteran_status">
                <option value="">Select an option</option>
                <option value="yes">I am a veteran</option>
                <option value="no">No, I am not a protected veteran</option>
            </select>

            <label for="sponsorship">Will you now or in the future require sponsorship?</label>
            <select id="sponsorship" name="require_sponsorship">
                <option value="">Select an option</option>
                <option value="yes">Yes</option>
                <option value="no">No</option>
            </select>
        </form>
    </body>
    </html>
    """
    agent = BrowserAgent(headless=True)
    try:
        agent.start()
        agent.page.set_content(html)

        profile = load_resume_profile("config/resume.example.json")
        profile.personal.disability_status = "No"
        profile.personal.veteran_status = "No"
        profile.personal.requires_sponsorship = "No"

        scanner = DOMScanner(agent.page)
        fields = scanner.scan_form_fields()

        filler = FormFiller(agent.page, profile)
        result = filler.fill_all(fields)

        assert len(result.filled_fields) == 3
        assert agent.page.input_value("#disability") == "no"
        assert agent.page.input_value("#veteran") == "no"
        assert agent.page.input_value("#sponsorship") == "no"
        print("[test] Disclosures dropdown selection test passed.")
    finally:
        agent.close()


if __name__ == "__main__":
    test_form_filler_matching_and_filling()
    test_form_filler_disclosures_and_select()


