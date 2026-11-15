"""Job Description and Posting Metadata Extractor.

Automatically scrapes job title, company name, and role description directly
from the webpage DOM across major ATS portals (Greenhouse, Lever, Workday,
Ashby) and custom career pages.
"""

import re
from typing import List, Optional
from playwright.sync_api import Page
from pydantic import BaseModel, Field


class JobMetadata(BaseModel):
    """Extracted job posting metadata and context."""
    role_title: str = Field(default="Job Application", description="Role or position title")
    company: str = Field(default="Unknown", description="Hiring company name")
    description: str = Field(default="", description="Cleaned job description text")
    requirements: List[str] = Field(default_factory=list, description="Extracted bulleted requirements")


JS_EXTRACT_METADATA = """
() => {
    let title = "";
    let company = "";
    let desc = "";
    let reqs = [];

    // Title discovery
    const titleSelectors = [
        "h1.app-title",
        ".posting-headline h2",
        "[data-automation-id='jobPostingHeader']",
        "h1[class*='title']",
        "h1[class*='job']",
        "h1",
        "title"
    ];
    for (const sel of titleSelectors) {
        const el = document.querySelector(sel);
        if (el && el.innerText && el.innerText.trim()) {
            title = el.innerText.trim();
            break;
        }
    }

    // Company discovery
    const compSelectors = [
        ".company-name",
        "[class*='company']",
        "meta[property='og:site_name']"
    ];
    for (const sel of compSelectors) {
        const el = document.querySelector(sel);
        if (el) {
            if (el.tagName.toLowerCase() === 'meta') {
                company = el.getAttribute('content') || "";
            } else if (el.innerText && el.innerText.trim()) {
                company = el.innerText.trim();
            }
            if (company) break;
        }
    }

    // Description discovery
    const descSelectors = [
        "#content",
        ".job-post",
        ".posting-page",
        "[data-automation-id='jobPostingDescription']",
        "[class*='description']",
        "[id*='description']",
        "article",
        "main"
    ];
    for (const sel of descSelectors) {
        const el = document.querySelector(sel);
        if (el && el.innerText && el.innerText.trim().length > 100) {
            desc = el.innerText.trim();
            break;
        }
    }

    // Extract bullet points / requirements
    const lis = document.querySelectorAll("ul li, ol li");
    for (const li of lis) {
        const text = li.innerText ? li.innerText.trim() : "";
        if (text.length > 15 && text.length < 250) {
            reqs.push(text);
        }
        if (reqs.length >= 10) break;
    }

    return {
        title: title,
        company: company,
        description: desc,
        requirements: reqs
    };
}
"""


def extract_job_metadata(page: Page) -> JobMetadata:
    """Extract job posting title, company, and description from the loaded page."""
    try:
        raw = page.evaluate(JS_EXTRACT_METADATA)
        title = raw.get("title") or page.title() or "Job Application"
        company = raw.get("company") or "Unknown"
        desc = raw.get("description") or ""
        reqs = raw.get("requirements") or []

        # Clean title (remove " - Careers" or " - Job Application" suffixes)
        clean_title = re.split(r"(\s+[-–|]\s+)", title)[0].strip()

        # Truncate description to reasonable length for LLM context
        if len(desc) > 3000:
            desc = desc[:3000] + "..."

        return JobMetadata(
            role_title=clean_title or title,
            company=company,
            description=desc,
            requirements=reqs,
        )
    except Exception as e:
        print(f"[jd_extractor] Warning: failed to extract metadata: {e}")
        return JobMetadata(role_title=page.title() or "Job Application")
