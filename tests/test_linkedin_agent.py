"""
Unit tests for LinkedInPostsAgent and HTML extraction.
"""

import os
import json
import pytest
from utils.post_job_parser import JobLead
from agents.linkedin_posts_agent import (
    load_leads,
    save_leads,
    clear_leads,
    extract_leads_from_html,
)


@pytest.fixture
def temp_leads_file(tmp_path):
    f = tmp_path / "test_leads.json"
    return str(f)


def test_save_load_clear_leads(temp_leads_file):
    lead1 = JobLead(
        author="Priya Patel",
        role="Frontend Engineer",
        company="Razorpay",
        application_links=["https://boards.greenhouse.io/razorpay/jobs/111"],
        post_text="Hiring a Frontend Engineer at Razorpay! Apply: https://boards.greenhouse.io/razorpay/jobs/111",
    )
    lead2 = JobLead(
        author="Ankit Verma",
        role="Backend Developer",
        company="Zepto",
        emails=["tech@zepto.in"],
        post_text="Urgent opening for Backend Developer at Zepto. Send CV to tech@zepto.in",
    )

    # Save
    save_leads([lead1, lead2], filepath=temp_leads_file)

    # Load
    loaded = load_leads(filepath=temp_leads_file)
    assert len(loaded) == 2
    assert loaded[0]["author"] == "Priya Patel"
    assert loaded[1]["company"] == "Zepto"

    # Test deduplication on re-save
    save_leads([lead1], filepath=temp_leads_file)
    loaded_again = load_leads(filepath=temp_leads_file)
    assert len(loaded_again) == 2

    # Clear
    clear_leads(filepath=temp_leads_file)
    assert len(load_leads(filepath=temp_leads_file)) == 0


def test_extract_leads_from_html():
    mock_html = """
    <html>
      <body>
        <div data-view-name="feed-full-update">
          <div class="update-components-actor__name">Aditi Rao</div>
          <div class="update-components-actor__description">Senior Tech Recruiter at Swiggy</div>
          <a data-control-name="post_url" href="/feed/update/urn:li:activity:99887766/">View post</a>
          <div class="feed-shared-update-v2__description">
            We are hiring a Senior Software Engineer at Swiggy!
            Location: Bangalore
            Apply here: https://jobs.lever.co/swiggy/eng-12345
          </div>
        </div>

        <div data-view-name="feed-full-update">
          <div class="update-components-actor__name">Karan Mehra</div>
          <div class="update-components-actor__description">Founder at StealthAI</div>
          <a data-control-name="post_url" href="https://www.linkedin.com/feed/update/urn:li:activity:11223344/">Post</a>
          <div class="feed-shared-update-v2__description">
            Looking for a founding AI Engineer at StealthAI!
            Drop your GitHub and CV to founders@stealthai.com.
          </div>
        </div>
      </body>
    </html>
    """

    leads = extract_leads_from_html(mock_html)
    assert len(leads) == 2

    l1 = leads[0]
    assert l1.author == "Aditi Rao"
    assert "Software Engineer" in l1.role
    assert "Swiggy" in l1.company
    assert "https://jobs.lever.co/swiggy/eng-12345" in l1.application_links
    assert l1.lead_type == "ats_link"

    l2 = leads[1]
    assert l2.author == "Karan Mehra"
    assert "AI Engineer" in l2.role
    assert "founders@stealthai.com" in l2.emails
    assert l2.lead_type == "email"
