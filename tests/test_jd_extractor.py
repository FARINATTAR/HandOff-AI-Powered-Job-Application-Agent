"""Unit tests for the automated job description and metadata extractor."""

import concurrent.futures
from agents.browser_agent import BrowserAgent
from agents.jd_extractor import extract_job_metadata


SAMPLE_JOB_PAGE_HTML = """
<!DOCTYPE html>
<html>
<head>
    <title>Senior AI Engineer - TechCorp Careers</title>
</head>
<body>
    <header>
        <span class="company-name">TechCorp</span>
        <h1 class="app-title">Senior AI Engineer</h1>
    </header>
    <article class="job-description">
        <p>TechCorp is seeking a motivated Senior AI Engineer to scale our autonomous agents platform.
        You will work with LangGraph, Playwright, and multimodal models to build intelligent workflows that operate
        reliably in production environments.</p>
        <h2>Requirements:</h2>
        <ul>
            <li>3+ years of production experience in Python backend development</li>
            <li>Hands-on experience with LLM orchestration frameworks</li>
            <li>Familiarity with browser automation tools such as Playwright or Puppeteer</li>
        </ul>
    </article>
    <form id="app-form">
        <input type="text" name="name" />
    </form>
</body>
</html>
"""


def test_jd_metadata_extraction():
    def _run():
        agent = BrowserAgent(headless=True)
        try:
            agent.start()
            agent.page.set_content(SAMPLE_JOB_PAGE_HTML)

            meta = extract_job_metadata(agent.page)
            assert "Senior AI Engineer" in meta.role_title
            assert meta.company == "TechCorp"
            assert "autonomous agents" in meta.description
            assert len(meta.requirements) >= 2
            assert any("Python" in r for r in meta.requirements)
            print("[test] Job metadata and description successfully extracted from page.")
        finally:
            agent.close()

    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as executor:
        future = executor.submit(_run)
        future.result()


if __name__ == "__main__":
    test_jd_metadata_extraction()
    print("ALL JD EXTRACTOR TESTS PASSED")
