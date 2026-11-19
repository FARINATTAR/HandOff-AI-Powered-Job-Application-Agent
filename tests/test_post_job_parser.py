"""
Unit tests for post_job_parser utility.
"""

from utils.post_job_parser import (
    extract_urls,
    extract_emails,
    extract_role,
    extract_company,
    classify_lead_type,
    parse_post,
    draft_cold_email,
)
from utils.resume_loader import ResumeProfile, PersonalInfo


def test_extract_urls():
    text = (
        "Check out our career page https://boards.greenhouse.io/acme/jobs/1234. "
        "Also follow us on linkedin: https://www.linkedin.com/in/recruiter and short link https://lnkd.in/abc1234."
    )
    urls = extract_urls(text)
    assert "https://boards.greenhouse.io/acme/jobs/1234" in urls
    assert "https://lnkd.in/abc1234" in urls
    # linkedin profile url should be filtered
    assert not any("linkedin.com/in/" in u for u in urls)


def test_extract_emails():
    text = "Send your CV to careers@acmecorp.com or hr.team@startup.io for review! Do not send to fake@."
    emails = extract_emails(text)
    assert "careers@acmecorp.com" in emails
    assert "hr.team@startup.io" in emails
    assert len(emails) == 2


def test_extract_role():
    t1 = "We are hiring a Senior Backend Engineer to join our core infra team!"
    assert "Backend Engineer" in (extract_role(t1) or "")

    t2 = "Opening for Full Stack Developer in Bangalore (Hybrid)"
    assert "Full Stack Developer" in (extract_role(t2) or "")

    t3 = "Role: Machine Learning Engineer\nLocation: Remote"
    assert "Machine Learning Engineer" in (extract_role(t3) or "")


def test_extract_company():
    t1 = "Excited to hire talent at Stripe in Bangalore!"
    assert extract_company(t1) == "Stripe"

    t2 = "Come join Swiggy team as a developer!"
    assert extract_company(t2) == "Swiggy"

    t3 = "Looking for devs", "Senior Talent Partner at Microsoft"
    assert extract_company(t3[0], author_headline=t3[1]) == "Microsoft"


def test_classify_lead_type():
    assert classify_lead_type(["https://jobs.lever.co/company/abc"], []) == "ats_link"
    assert classify_lead_type(["https://forms.gle/xyz123"], []) == "form"
    assert classify_lead_type([], ["talent@company.com"]) == "email"
    assert classify_lead_type(["https://mycompany.com/blog"], []) == "external_link"
    assert classify_lead_type([], []) == "unknown"


def test_parse_post_comprehensive():
    post_text = """
    We're urgently hiring a Lead DevOps Engineer at Razorpay!
    Experience: 4-7 years
    Stack: AWS, Kubernetes, Terraform

    Apply directly on our portal:
    https://boards.greenhouse.io/razorpay/jobs/987654

    Or email your resume to talent.tech@razorpay.com.
    """
    lead = parse_post(
        post_text=post_text,
        author="Rohit Sharma",
        author_headline="Lead Tech Recruiter at Razorpay",
        post_url="https://www.linkedin.com/feed/update/urn:li:activity:123456789/",
    )

    assert lead.author == "Rohit Sharma"
    assert "DevOps Engineer" in lead.role
    assert "Razorpay" in lead.company
    assert lead.lead_type == "ats_link"
    assert "https://boards.greenhouse.io/razorpay/jobs/987654" in lead.application_links
    assert "talent.tech@razorpay.com" in lead.emails
    assert lead.primary_action_url == "https://boards.greenhouse.io/razorpay/jobs/987654"


def test_draft_cold_email():
    profile = ResumeProfile(
        personal=PersonalInfo(
            first_name="Farin",
            last_name="Attar",
            email="farin@example.com",
            phone="+91 9876543210",
        ),
        skills=["Python", "FastAPI", "PostgreSQL"],
    )
    lead = parse_post(
        post_text="Hiring Backend Engineer at Zepto! Email cv to talent@zepto.in",
        author="HR Manager",
    )
    draft = draft_cold_email(lead, profile)
    assert "Farin Attar" in draft["subject"]
    assert "Backend Engineer" in draft["subject"]
    assert "Zepto" in draft["body"]
    assert "Python, FastAPI" in draft["body"]
    assert "farin@example.com" in draft["body"]

