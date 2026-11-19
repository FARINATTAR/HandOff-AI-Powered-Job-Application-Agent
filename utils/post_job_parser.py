"""
Post Job Parser Utility
Extracts job links, recruiter emails, role titles, and company names from raw text of saved LinkedIn posts.
"""

import re
import uuid
from datetime import datetime, timezone
from typing import List, Optional
from pydantic import BaseModel, Field

# Known ATS domains
ATS_DOMAINS = [
    "greenhouse.io",
    "lever.co",
    "ashbyhq.com",
    "myworkdayjobs.com",
    "bamboohr.com",
    "smartrecruiters.com",
    "workable.com",
    "recruitee.com",
    "jobvite.com",
    "wellfound.com",
    "applytojob.com",
    "breezy.hr",
    "rippling-ats.com",
]

FORM_DOMAINS = [
    "forms.gle",
    "docs.google.com/forms",
    "typeform.com",
    "tally.so",
    "airtable.com",
]

URL_SHORTENERS = [
    "lnkd.in",
    "bit.ly",
    "tinyurl.com",
    "t.co",
    "buff.ly",
    "ow.ly",
]


class JobLead(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4())[:8])
    author: str = "Unknown"
    author_headline: Optional[str] = None
    post_url: Optional[str] = None
    post_text: str = ""
    role: Optional[str] = None
    company: Optional[str] = None
    application_links: List[str] = Field(default_factory=list)
    emails: List[str] = Field(default_factory=list)
    lead_type: str = "unknown"  # "ats_link" | "email" | "form" | "external_link" | "unknown"
    primary_action_url: Optional[str] = None
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


# Regex patterns
URL_REGEX = re.compile(
    r"https?://(?:www\.)?[-a-zA-Z0-9@:%._+~#=]{1,256}\.[a-zA-Z0-9()]{1,6}\b(?:[-a-zA-Z0-9()@:%_+.~#?&/=]*)",
    re.IGNORECASE,
)

EMAIL_REGEX = re.compile(
    r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b"
)

# Common roles keywords
ROLE_PATTERNS = [
    re.compile(r"(?:hiring|looking for|seeking|opening for)\s+(?:a|an)?\s*([A-Za-z0-9/+\s-]{3,45}?(?:Engineer|Developer|Designer|Manager|Intern|Architect|Lead|Analyst|Consultant|Scientist|Specialist|Associate|Director))\b", re.IGNORECASE),
    re.compile(r"(?:role|position|title|profile)\s*[:\-]\s*([A-Za-z0-9/+\s-]{3,40})", re.IGNORECASE),
    re.compile(r"\b([A-Za-z0-9/+\s-]{3,35}?(?:Frontend|Backend|Full\s*stack|DevOps|ML|AI|Data|Software|Cloud|QA|Mobile|iOS|Android|React|Python|Java|Node)\s+(?:Engineer|Developer|Architect|Lead|Intern))\b", re.IGNORECASE),
]

COMPANY_PATTERNS = [
    re.compile(r"(?:at|join|joining|with)\s+([A-Z][A-Za-z0-9&.\s]{1,25}?)(?=[!?,;:\n()]|\s+(?:team|in|for|we|to|as)\b|\s*$)", re.IGNORECASE),
    re.compile(r"(?:company|organization)\s*[:\-]\s*([A-Za-z0-9&.\s]{2,30})", re.IGNORECASE),
    re.compile(r"(?<=\s)@([A-Za-z0-9_]{3,25})\b"),
]

# Blacklist words that look like companies but are common nouns
COMPANY_BLACKLIST = {
    "us", "our", "the", "a", "an", "this", "all", "any", "team", "scale",
    "stealth", "fast", "remote", "hybrid", "bangalore", "mumbai", "delhi", "india",
    "usa", "urgent", "immediate", "multiple", "top", "leading",
}


def extract_urls(text: str) -> List[str]:
    """Extracts all valid URLs from text, cleaned of trailing punctuation."""
    raw_urls = URL_REGEX.findall(text)
    cleaned = []
    for u in raw_urls:
        u = u.rstrip(".,;:!)'\"")
        # Ignore raw linkedin profile links unless it's a post/job
        if "linkedin.com/in/" in u:
            continue
        if u not in cleaned:
            cleaned.append(u)
    return cleaned


def extract_emails(text: str) -> List[str]:
    """Extracts unique email addresses from text."""
    raw = EMAIL_REGEX.findall(text)
    emails = []
    for e in raw:
        e_clean = e.lower().strip()
        # Filter out common false positives like file extensions (e.g. image@2x.png)
        if not any(e_clean.endswith(ext) for ext in [".png", ".jpg", ".jpeg", ".gif"]):
            if e_clean not in emails:
                emails.append(e_clean)
    return emails


def extract_role(text: str) -> Optional[str]:
    """Attempts to extract job role/title from text."""
    for pattern in ROLE_PATTERNS:
        match = pattern.search(text)
        if match:
            role = match.group(1).strip()
            # Clean up role string
            role = re.sub(r"\s+", " ", role)
            if 3 <= len(role) <= 45:
                if role.islower():
                    return role.title()
                return role
    return None


def extract_company(text: str, author_headline: Optional[str] = None) -> Optional[str]:
    """Attempts to extract company name from post text or author headline."""
    for pattern in COMPANY_PATTERNS:
        match = pattern.search(text)
        if match:
            candidate = match.group(1).strip().rstrip("!?,;:.()")
            if candidate.lower() not in COMPANY_BLACKLIST and len(candidate) > 1:
                return candidate.title() if candidate.islower() else candidate
    
    # Check author headline (e.g. "Recruiter at Google", "HR @ Microsoft")
    if author_headline:
        for pattern in COMPANY_PATTERNS:
            match = pattern.search(author_headline)
            if match:
                candidate = match.group(1).strip().rstrip("!?,;:.()")
                if candidate.lower() not in COMPANY_BLACKLIST and len(candidate) > 1:
                    return candidate.title() if candidate.islower() else candidate
                    
    return None


def classify_lead_type(urls: List[str], emails: List[str]) -> str:
    """Classifies lead into ats_link, form, email, external_link, or unknown."""
    for u in urls:
        u_lower = u.lower()
        if any(ats in u_lower for ats in ATS_DOMAINS):
            return "ats_link"
    for u in urls:
        u_lower = u.lower()
        if any(form in u_lower for form in FORM_DOMAINS):
            return "form"
    if urls:
        # Check if shortened link
        if any(short in urls[0].lower() for short in URL_SHORTENERS):
            return "ats_link"  # Most shortened links in hiring posts lead to ATS/form
        return "external_link"
    if emails:
        return "email"
    return "unknown"


def parse_post(
    post_text: str,
    author: str = "Unknown",
    author_headline: Optional[str] = None,
    post_url: Optional[str] = None,
) -> JobLead:
    """
    Parses a raw LinkedIn post and returns a structured JobLead object.
    """
    urls = extract_urls(post_text)
    emails = extract_emails(post_text)
    role = extract_role(post_text)
    company = extract_company(post_text, author_headline)
    lead_type = classify_lead_type(urls, emails)

    # Determine primary action URL
    primary_url = None
    if urls:
        # Prioritize ATS links
        for u in urls:
            if any(ats in u.lower() for ats in ATS_DOMAINS):
                primary_url = u
                break
        if not primary_url:
            primary_url = urls[0]
    elif emails:
        primary_url = f"mailto:{emails[0]}"

    return JobLead(
        author=author,
        author_headline=author_headline,
        post_url=post_url,
        post_text=post_text,
        role=role or "Software Engineer",
        company=company or "Hiring Company",
        application_links=urls,
        emails=emails,
        lead_type=lead_type,
        primary_action_url=primary_url,
    )


def draft_cold_email(lead: JobLead, candidate_profile: Any) -> Dict[str, str]:
    """
    Drafts a personalized, concise job application cold email for recruiter leads.
    """
    p = candidate_profile.personal if hasattr(candidate_profile, "personal") else None
    name = getattr(p, "full_name", "") if p else "Candidate"
    email = getattr(p, "email", "") if p else ""
    phone = getattr(p, "phone", "") if p else ""
    role = lead.role or "Software Engineer"
    company = lead.company or "Team"

    skills = getattr(candidate_profile, "skills", [])
    skills_str = ", ".join(skills[:6]) if skills else "Software Engineering, Python"

    subject = f"Application: {role} - {name}"

    body = (
        f"Hi {company} Hiring Team,\n\n"
        f"I came across your opening for the {role} role and wanted to express my strong interest in joining your team.\n\n"
        f"With hands-on experience in {skills_str}, I have built reliable, production-grade applications "
        f"and believe my background aligns well with the requirements for this position.\n\n"
        f"Key Highlights:\n"
        f"• Core Stack: {skills_str}\n"
    )

    exp = getattr(candidate_profile, "experience", [])
    if exp and len(exp) > 0:
        recent = exp[0]
        body += f"• Recent Experience: {recent.title} at {recent.company}\n"

    body += (
        f"\nI have attached my resume for your review. I would welcome the opportunity to discuss "
        f"how my technical experience can support your engineering goals.\n\n"
        f"Thank you for your time and consideration.\n\n"
        f"Best regards,\n"
        f"{name}\n"
    )
    if email:
        body += f"{email}"
    if phone:
        body += f" | {phone}"
    body += "\n"

    return {"subject": subject, "body": body}

