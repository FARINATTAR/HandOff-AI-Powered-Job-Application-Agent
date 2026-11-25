"""FastAPI web server delivering the HandOff interactive web dashboard."""

import json
import os
import subprocess
import sys
import uuid
import concurrent.futures
from typing import Any, Dict, List, Optional
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from graph.workflow import build_application_workflow, HandOffState, node_submit
from utils.resume_loader import load_resume_profile
from utils.resume_parser import parse_and_save_resume
from utils.batch_runner import run_batch
from utils.history_manager import HistoryManager
from utils.post_job_parser import JobLead, draft_cold_email, parse_post
from agents.linkedin_posts_agent import LinkedInPostsAgent, load_leads, clear_leads

app = FastAPI(title="HandOff Web Dashboard", description="AI-Powered Autonomous Job Application Agent")

# Mount static assets
app.mount("/static", StaticFiles(directory="web/static"), name="static")

# In-memory session store for active reviews
active_sessions: Dict[str, Dict[str, Any]] = {}
history_mgr = HistoryManager()


class ApplyStartRequest(BaseModel):
    url: str
    job_description: Optional[str] = None
    headless: bool = False


class ApplySubmitRequest(BaseModel):
    session_id: str


class BatchStartRequest(BaseModel):
    urls: List[str]


class LinkedInScanRequest(BaseModel):
    limit: int = 15
    headless: bool = False


class LinkedInDraftEmailRequest(BaseModel):
    lead_id: Optional[str] = None
    role: Optional[str] = None
    company: Optional[str] = None
    email: Optional[str] = None
    post_text: Optional[str] = None



@app.get("/", response_class=HTMLResponse)
def get_index():
    """Serve the primary dashboard interface."""
    template_path = os.path.join("web", "templates", "index.html")
    with open(template_path, "r", encoding="utf-8") as f:
        return HTMLResponse(content=f.read())


@app.get("/api/resume/profile")
def get_profile():
    """Retrieve the active candidate profile."""
    try:
        profile = load_resume_profile()
        return profile.model_dump()
    except Exception as e:
        return {"error": str(e), "personal": None}


class ProfileUpdateRequest(BaseModel):
    current_ctc: Optional[str] = None
    expected_ctc: Optional[str] = None
    notice_period: Optional[str] = None
    location: Optional[str] = None
    city: Optional[str] = None
    current_company: Optional[str] = None
    total_experience_years: Optional[str] = None
    disability_status: Optional[str] = None
    veteran_status: Optional[str] = None
    work_authorization: Optional[str] = None
    requires_sponsorship: Optional[str] = None
    willing_to_relocate: Optional[str] = None
    gender: Optional[str] = None
    custom_ai_instructions: Optional[str] = None
    custom_answers: Optional[dict] = None


@app.post("/api/resume/update")
def update_profile(req: ProfileUpdateRequest):
    """Update custom candidate preferences like CTC, Notice Period, and Location."""
    try:
        profile = load_resume_profile()
        p = profile.personal
        update_data = req.model_dump(exclude_unset=True)
        for field, val in update_data.items():
            if hasattr(p, field) and val is not None:
                setattr(p, field, val)

        os.makedirs("config", exist_ok=True)
        with open("config/resume.json", "w", encoding="utf-8") as f:
            json.dump(profile.model_dump(), f, indent=2)

        return {"success": True, "profile": profile.model_dump()}
    except Exception as e:
        return {"success": False, "error": str(e)}


@app.post("/api/resume/upload")
async def upload_resume(file: UploadFile = File(...)):
    """Upload and parse any resume document (PDF, DOCX, LaTeX, TXT)."""
    upload_dir = "uploads"
    os.makedirs(upload_dir, exist_ok=True)
    temp_path = os.path.join(upload_dir, file.filename)

    with open(temp_path, "wb") as f:
        content = await file.read()
        f.write(content)

    try:
        profile = parse_and_save_resume(temp_path, "config/resume.json")
        return {
            "success": True,
            "name": profile.personal.full_name,
            "skills_count": len(profile.skills),
            "profile": profile.model_dump(),
        }
    except Exception as e:
        return {"success": False, "error": str(e)}


@app.post("/api/apply/start")
def start_application(req: ApplyStartRequest):
    """Execute application agent on a target URL and pause at review gate."""
    workflow = build_application_workflow()
    state: HandOffState = {
        "job_url": req.url,
        "job_description": req.job_description,
        "headless": req.headless,
        "user_approved": False,
    }

    try:
        final_state = workflow.invoke(state)
        session_id = str(uuid.uuid4())
        active_sessions[session_id] = final_state

        return {
            "success": True,
            "session_id": session_id,
            "page_title": final_state.get("page_title", "Untitled Form"),
            "filled_fields": final_state.get("filled_fields", []),
            "generated_answers": final_state.get("generated_answers", {}),
            "status": final_state.get("status", "reviewed"),
        }
    except Exception as e:
        return {"success": False, "error": str(e)}


@app.post("/api/apply/submit")
def submit_application(req: ApplySubmitRequest):
    """Submit application for an approved session."""
    session = active_sessions.get(req.session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Active application session not found")

    try:
        submit_result = node_submit(session)
        status_val = submit_result.get("status", "submitted")

        # Record application to persistent history
        history_mgr.record(
            job_url=session.get("job_url", ""),
            status=status_val,
            role=session.get("page_title", "Job Application"),
            fields_filled_count=len(session.get("filled_fields", [])),
            ai_answers_count=len(session.get("generated_answers", {})),
        )

        agent = session.get("browser_agent")
        if agent:
            agent.close()
        del active_sessions[req.session_id]
        return {"success": True, "status": status_val}
    except Exception as e:
        return {"success": False, "error": str(e)}


@app.post("/api/apply/skip")
def skip_application(req: ApplySubmitRequest):
    """Skip application and record in history without closing browser abruptly."""
    session = active_sessions.get(req.session_id)
    if not session:
        return {"success": True, "status": "skipped"}

    history_mgr.record(
        job_url=session.get("job_url", ""),
        status="skipped",
        role=session.get("page_title", "Job Application"),
        fields_filled_count=len(session.get("filled_fields", [])),
        ai_answers_count=len(session.get("generated_answers", {})),
    )
    return {"success": True, "status": "skipped"}


@app.post("/api/apply/close")
def close_application_browser(req: ApplySubmitRequest):
    """Explicitly close the browser instance for an active session."""
    session = active_sessions.get(req.session_id)
    if session:
        agent = session.get("browser_agent")
        if agent:
            agent.close()
        del active_sessions[req.session_id]
    return {"success": True}


@app.get("/api/history")
def get_history():
    """Retrieve recorded application history."""
    return history_mgr.get_all()


@app.delete("/api/history")
def clear_history():
    """Clear recorded application history."""
    history_mgr.clear()
    return {"success": True}


@app.post("/api/batch/start")
def start_batch(req: BatchStartRequest):
    """Execute batch applications across a list of URLs."""
    try:
        summary = run_batch(urls=req.urls, auto_approve=True, headless=True)
        return summary.model_dump()
    except Exception as e:
        return {"error": str(e), "total": len(req.urls), "submitted": 0, "skipped": 0, "failed": len(req.urls)}


@app.get("/api/linkedin/leads")
def get_linkedin_leads():
    """Retrieve all stored job leads extracted from LinkedIn saved posts."""
    return load_leads()


@app.delete("/api/linkedin/leads")
def delete_linkedin_leads():
    """Clear all stored LinkedIn job leads."""
    clear_leads()
    return {"success": True}


@app.post("/api/linkedin/scan")
def scan_linkedin_saved_posts(req: LinkedInScanRequest):
    """
    Launch LinkedIn posts scraping agent to extract leads from saved posts.
    Executed in a dedicated worker thread to isolate Playwright sync calls.
    """
    def _run_scan():
        agent = LinkedInPostsAgent(headless=req.headless)
        return agent.scan_saved_posts(limit=req.limit)

    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as executor:
        future = executor.submit(_run_scan)
        result = future.result()
    return result


@app.post("/api/linkedin/draft-email")
def draft_email_for_lead(req: LinkedInDraftEmailRequest):
    """Generate a personalized, high-converting cold application email for a recruiter lead."""
    profile = load_resume_profile()
    target_lead = None

    if req.lead_id:
        leads = load_leads()
        for item in leads:
            if item.get("id") == req.lead_id:
                target_lead = JobLead(**item)
                break

    if not target_lead:
        target_lead = JobLead(
            role=req.role or "Software Engineer",
            company=req.company or "Hiring Team",
            emails=[req.email] if req.email else [],
            post_text=req.post_text or "",
        )

    draft = draft_cold_email(target_lead, profile)
    return {
        "success": True,
        "recipient": target_lead.emails[0] if target_lead.emails else (req.email or ""),
        "subject": draft["subject"],
        "body": draft["body"],
    }



@app.post("/api/test/run")
def run_test_suite():
    """Trigger the unified test suite runner."""
    python_bin = sys.executable
    result = subprocess.run(
        [python_bin, "run_all_tests.py"],
        capture_output=True,
        text=True,
    )
    return {"output": result.stdout or result.stderr}


if __name__ == "__main__":
    import uvicorn
    print("\n" + "=" * 60)
    print("🚀 HandOff Web Dashboard starting on: http://localhost:8000")
    print("=" * 60)
    uvicorn.run("app:app", host="127.0.0.1", port=8000, reload=True)

