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


def test_form_filler_ctc_mobile_experience_education():
    """Simulates realistic modern portal form matching user's screenshot."""
    html = """
    <html>
    <body>
        <form>
            <div class="field-wrap">
                <label>Years of Experience*</label>
                <div class="input-wrap">
                    <input id="exp" placeholder="e.g. 2" />
                </div>
            </div>

            <div class="field-wrap">
                <label>Current CTC*</label>
                <div class="input-wrap">
                    <input id="cur_ctc" placeholder="0" />
                </div>
            </div>

            <div class="field-wrap">
                <label>Expected CTC*</label>
                <div class="input-wrap">
                    <input id="exp_ctc" placeholder="0" />
                </div>
            </div>

            <div class="field-wrap">
                <label>Mobile number*</label>
                <div class="input-wrap">
                    <input id="mobile" placeholder="88xxxxxxxxx" />
                </div>
            </div>

            <div class="field-wrap">
                <label>Education*</label>
                <select id="edu">
                    <option value="">Select Education</option>
                    <option value="B.Tech">B.Tech / B.E.</option>
                    <option value="Masters">Masters / M.Tech</option>
                </select>
            </div>
        </form>
    </body>
    </html>
    """
    agent = BrowserAgent(headless=True)
    try:
        agent.start()
        agent.page.set_content(html)

        profile = load_resume_profile("config/resume.example.json")
        profile.personal.phone = "+91 8432412005"
        profile.personal.current_ctc = "0"
        profile.personal.expected_ctc = "7"
        profile.personal.total_experience_years = "0.6"

        scanner = DOMScanner(agent.page)
        fields = scanner.scan_form_fields()

        filler = FormFiller(agent.page, profile)
        result = filler.fill_all(fields)

        assert len(result.filled_fields) == 5, f"Expected 5 filled fields, got {len(result.filled_fields)}"
        assert agent.page.input_value("#cur_ctc") == "0"
        assert agent.page.input_value("#exp_ctc") == "7"
        assert agent.page.input_value("#exp") == "0.6"
        assert "8432412005" in agent.page.input_value("#mobile")
        assert agent.page.input_value("#edu") == "B.Tech"
        print("[test] Realistic CTC, Mobile, Experience, Education test passed.")
    finally:
        agent.close()


def test_form_filler_cover_letter_empty_and_location():
    """Verify cover letter is skipped and location autocomplete is filled."""
    import tempfile
    import os

    html = """
    <html>
    <body>
        <form>
            <label for="job_application_location">Location (City) *</label>
            <input type="text" id="job_application_location" name="job_application[location]" />

            <label for="resume">Resume/CV *</label>
            <input type="file" id="resume" name="resume" />

            <label for="cover_letter">Cover Letter</label>
            <input type="file" id="cover_letter" name="cover_letter" />
        </form>
    </body>
    </html>
    """
    agent = BrowserAgent(headless=True)
    temp_resume = os.path.join(tempfile.gettempdir(), "sample_resume.pdf")
    with open(temp_resume, "wb") as f:
        f.write(b"%PDF-1.4 test")

    try:
        agent.start()
        agent.page.set_content(html)

        profile = load_resume_profile("config/resume.example.json")
        profile.personal.location = "Pune"
        profile.personal.city = "Pune"

        scanner = DOMScanner(agent.page)
        fields = scanner.scan_form_fields()

        filler = FormFiller(agent.page, profile, resume_file_path=temp_resume)
        result = filler.fill_all(fields)

        filled_selectors = [r.selector for r in result.filled_fields]
        assert "#job_application_location" in filled_selectors
        assert "#resume" in filled_selectors
        # Cover letter MUST be excluded from filled fields!
        assert "#cover_letter" not in filled_selectors

        assert agent.page.input_value("#job_application_location") == "Pune"
        print("[test] Cover letter skipped and location filled successfully.")
    finally:
        agent.close()
        if os.path.exists(temp_resume):
            try:
                os.remove(temp_resume)
            except Exception:
                pass


def test_form_filler_salary_breakdown():
    """Verify Fixed Salary, Variable Pay, and ESOPs breakdown fields are properly filled."""
    html = """
    <html>
    <body>
        <form>
            <label for="fixed-sal">Fixed Salary (Lakhs)</label>
            <input type="text" id="fixed-sal" name="fixed_salary" placeholder="Your base annual salary" />

            <label for="var-sal">Variable (Lakhs)</label>
            <input type="text" id="var-sal" name="variable_salary" placeholder="Performance bonus" />

            <label for="esops-val">ESOPs (Lakhs)</label>
            <input type="text" id="esops-val" name="esops" placeholder="Total ESOP value" />
        </form>
    </body>
    </html>
    """
    agent = BrowserAgent(headless=True)
    try:
        agent.start()
        agent.page.set_content(html)

        profile = load_resume_profile("config/resume.example.json")
        profile.personal.current_ctc = "0"

        scanner = DOMScanner(agent.page)
        fields = scanner.scan_form_fields()

        filler = FormFiller(agent.page, profile)
        result = filler.fill_all(fields)

        assert len(result.filled_fields) == 3
        assert agent.page.input_value("#fixed-sal") == "0"
        assert agent.page.input_value("#var-sal") == "0"
        assert agent.page.input_value("#esops-val") == "0"
        print("[test] Salary breakdown test passed successfully.")
    finally:
        agent.close()


def test_form_filler_email_not_confused_with_username():
    """Ensure an email input with id/name 'username' is filled with email, not full name."""
    html = """
    <html>
    <body>
        <form>
            <label for="username">Email</label>
            <input type="text" id="username" name="username" placeholder="Email" />
        </form>
    </body>
    </html>
    """
    agent = BrowserAgent(headless=True)
    try:
        agent.start()
        agent.page.set_content(html)

        profile = load_resume_profile("config/resume.example.json")
        profile.personal.email = "farinattar91@gmail.com"
        profile.personal.first_name = "Farin"
        profile.personal.last_name = "Attar"

        scanner = DOMScanner(agent.page)
        fields = scanner.scan_form_fields()

        filler = FormFiller(agent.page, profile)
        result = filler.fill_all(fields)

        assert len(result.filled_fields) == 1
        assert agent.page.input_value("#username") == "farinattar91@gmail.com"
        assert agent.page.input_value("#username") != "Farin Attar"
        print("[test] Email with username id test passed successfully.")
    finally:
        agent.close()


if __name__ == "__main__":
    test_form_filler_matching_and_filling()
    test_form_filler_disclosures_and_select()
    test_form_filler_ctc_mobile_experience_education()
    test_form_filler_cover_letter_empty_and_location()
    test_form_filler_salary_breakdown()
    test_form_filler_email_not_confused_with_username()


