"""LangGraph state graph orchestrator connecting all application agent nodes."""

import os
from typing import Any, Dict, List, Optional
from typing_extensions import TypedDict
from langgraph.graph import StateGraph, START, END

from agents.browser_agent import BrowserAgent
from agents.dom_scanner import DOMScanner, FormField
from agents.form_filler import FormFiller, FilledFieldRecord
from agents.answer_generator import AnswerGenerator
from agents.vision_agent import VisionAgent
from agents.jd_extractor import extract_job_metadata
from utils.resume_loader import ResumeProfile, load_resume_profile


class HandOffState(TypedDict, total=False):
    """Execution state passed through the LangGraph workflow nodes."""
    job_url: str
    resume_path: Optional[str]
    resume_file_path: Optional[str]
    job_description: Optional[str]
    company: Optional[str]
    headless: Optional[bool]
    browser_agent: Any  # BrowserAgent instance
    page_title: str
    screenshot_path: Optional[str]
    detected_fields: List[Dict[str, Any]]
    submit_button: Optional[Dict[str, Any]]
    filled_fields: List[Dict[str, Any]]
    unmapped_fields: List[Dict[str, Any]]
    generated_answers: Dict[str, str]
    user_approved: bool
    status: str
    error_message: Optional[str]


def node_open_url(state: HandOffState) -> Dict[str, Any]:
    """Node: Launch browser and navigate to the target job application URL."""
    print(f"\n[node:open_url] Opening target URL: {state.get('job_url')}")
    agent = state.get("browser_agent")
    if not agent:
        headless_mode = state.get("headless", False)
        agent = BrowserAgent(headless=headless_mode)
        agent.start()

    title = agent.navigate(state["job_url"])
    screenshot = agent.capture_screenshot("debug_screenshot.png")

    # Auto-extract job metadata and description if not provided
    job_desc = state.get("job_description")
    company = state.get("company", "Unknown")
    clean_title = title
    if agent.page:
        meta = extract_job_metadata(agent.page)
        if not job_desc and meta.description:
            job_desc = meta.description
            print(f"[node:open_url] Auto-extracted job description ({len(job_desc)} chars)")
        if meta.company and meta.company != "Unknown":
            company = meta.company
        if meta.role_title and meta.role_title != "Job Application":
            clean_title = meta.role_title

    return {
        "browser_agent": agent,
        "page_title": clean_title,
        "company": company,
        "job_description": job_desc,
        "screenshot_path": screenshot,
        "status": "page_opened",
    }


def node_scan_page(state: HandOffState) -> Dict[str, Any]:
    """Node: Scan the page DOM for interactive form elements and submit button."""
    agent: BrowserAgent = state["browser_agent"]
    print("[node:scan_page] Scanning DOM for form fields...")
    scanner = DOMScanner(agent.page)
    fields = scanner.scan_form_fields()
    submit_btn = scanner.find_submit_button()

    return {
        "detected_fields": [f.model_dump() for f in fields],
        "submit_button": submit_btn.model_dump() if submit_btn else None,
        "status": "page_scanned",
    }


def route_after_scan(state: HandOffState) -> str:
    """Conditional edge: check if fields were detected or if vision fallback is needed."""
    fields = state.get("detected_fields", [])
    if not fields:
        print("[route] No fields detected via DOM, routing to vision fallback.")
        return "vision_fallback"
    return "fill_form"


def node_vision_fallback(state: HandOffState) -> Dict[str, Any]:
    """Node: Execute Vision AI analysis from page screenshot if DOM detection was sparse."""
    print("[node:vision_fallback] Performing vision analysis on screenshot...")
    screenshot_path = state.get("screenshot_path", "debug_screenshot.png")
    vision_agent = VisionAgent()
    vision_fields = vision_agent.analyze_screenshot(screenshot_path)

    dom_fields = [FormField(**f) for f in state.get("detected_fields", [])]
    merged = VisionAgent.merge_fields(dom_fields, vision_fields)

    return {
        "detected_fields": [f.model_dump() for f in merged],
        "status": "vision_fallback_applied",
    }


def node_fill_form(state: HandOffState) -> Dict[str, Any]:
    """Node: Match and fill detected fields using the candidate resume profile."""
    agent: BrowserAgent = state["browser_agent"]
    profile = load_resume_profile(state.get("resume_path"))
    raw_fields = [FormField(**f) for f in state.get("detected_fields", [])]

    # Auto-discover resume file for file upload inputs if not specified
    resume_file = state.get("resume_file_path")
    if not resume_file and os.path.exists("uploads"):
        candidate_first = (profile.personal.first_name or "").lower()
        # Find real resume files (.pdf, .docx), ignoring test / sample files
        real_resumes = []
        for fname in os.listdir("uploads"):
            fn_lower = fname.lower()
            if not fn_lower.endswith((".pdf", ".docx")):
                continue
            if any(bad in fn_lower for bad in ["test", "sample", "dummy"]):
                continue
            real_resumes.append(os.path.join("uploads", fname))

        if real_resumes:
            # Sort with preference for candidate name match, then by modification time
            real_resumes.sort(
                key=lambda x: (
                    1 if candidate_first and candidate_first in os.path.basename(x).lower() else 0,
                    os.path.getmtime(x)
                ),
                reverse=True
            )
            resume_file = os.path.abspath(real_resumes[0])
            print(f"[node:fill_form] Auto-attached candidate resume: {resume_file}")
        else:
            # Fallback to any non-test resume
            fallback_files = [
                os.path.join("uploads", f) for f in os.listdir("uploads")
                if not any(b in f.lower() for b in ["test", "sample", "dummy"]) and f.lower().endswith((".pdf", ".docx", ".txt"))
            ]
            if fallback_files:
                fallback_files.sort(key=lambda x: os.path.getmtime(x), reverse=True)
                resume_file = os.path.abspath(fallback_files[0])
                print(f"[node:fill_form] Auto-attached fallback resume: {resume_file}")

    filler = FormFiller(agent.page, profile, resume_file_path=resume_file)
    result = filler.fill_all(raw_fields)

    return {
        "filled_fields": [r.model_dump() for r in result.filled_fields],
        "unmapped_fields": [f.model_dump() for f in result.unmapped_fields],
        "status": "fields_filled",
    }


def node_generate_answers(state: HandOffState) -> Dict[str, Any]:
    """Node: Generate answers for subjective questions using LLM."""
    unmapped = [FormField(**f) for f in state.get("unmapped_fields", [])]
    if not unmapped:
        return {"generated_answers": {}, "status": "answers_skipped"}

    agent: BrowserAgent = state["browser_agent"]
    profile = load_resume_profile(state.get("resume_path"))
    generator = AnswerGenerator()
    answers = generator.generate_answers_for_fields(
        unmapped, profile, job_description=state.get("job_description")
    )

    # Fill generated answers into their respective page inputs
    for selector, text in answers.items():
        try:
            agent.page.fill(selector, text)
            print(f"[node:generate_answers] Injected AI answer into '{selector}'")
        except Exception as e:
            print(f"[node:generate_answers] Could not inject answer into '{selector}': {e}")

    return {
        "generated_answers": answers,
        "status": "answers_generated",
    }


def node_review(state: HandOffState) -> Dict[str, Any]:
    """Node: Check user review status before submission."""
    approved = state.get("user_approved", True)
    print(f"[node:review] Application review status: {'APPROVED' if approved else 'PENDING/REJECTED'}")
    return {"status": "reviewed"}


def route_after_review(state: HandOffState) -> str:
    """Conditional edge: proceed to submit if approved."""
    if state.get("user_approved", False):
        return "submit_application"
    return "end_without_submit"


def node_submit(state: HandOffState) -> Dict[str, Any]:
    """Node: Submit the job application via detected submit button with fallback triggers."""
    submit_btn = state.get("submit_button")
    agent: BrowserAgent = state.get("browser_agent")

    if not agent or not agent.page:
        return {"status": "submit_failed", "error_message": "No active browser page"}

    # Priority 1: Try detected submit button selector
    if submit_btn:
        selector = submit_btn.get("selector")
        print(f"[node:submit] Attempting primary submit button click: {selector}")
        try:
            loc = agent.page.locator(selector).last
            if loc.is_visible(timeout=2000):
                loc.click(timeout=3000)
                agent.page.wait_for_timeout(2000)
                return {"status": "submitted"}
        except Exception as e:
            print(f"[node:submit] Primary selector click failed ({e}). Trying fallback triggers...")

    # Priority 2: Intelligent text-based triggers
    fallback_triggers = [
        'button:has-text("Apply")',
        'button:has-text("Submit Application")',
        'button:has-text("Submit")',
        'button[type="submit"]',
        'input[type="submit"]',
        'a[role="button"]:has-text("Apply")',
        'div[role="button"]:has-text("Apply")',
        'button:has-text("Send Application")',
        'button:has-text("Complete Application")',
    ]
    for trigger in fallback_triggers:
        try:
            loc = agent.page.locator(trigger).last
            if loc.is_visible(timeout=1000):
                print(f"[node:submit] Found visible submit button via trigger: '{trigger}'. Clicking...")
                loc.click(timeout=3000)
                agent.page.wait_for_timeout(2000)
                return {"status": "submitted"}
        except Exception:
            continue

    return {"status": "submit_skipped_no_button"}


def build_application_workflow():
    """Build and compile the LangGraph state graph for HandOff."""
    builder = StateGraph(HandOffState)

    # Add nodes
    builder.add_node("open_url", node_open_url)
    builder.add_node("scan_page", node_scan_page)
    builder.add_node("vision_fallback", node_vision_fallback)
    builder.add_node("fill_form", node_fill_form)
    builder.add_node("generate_answers", node_generate_answers)
    builder.add_node("review", node_review)
    builder.add_node("submit_application", node_submit)

    # Add edges
    builder.add_edge(START, "open_url")
    builder.add_edge("open_url", "scan_page")
    builder.add_conditional_edges(
        "scan_page",
        route_after_scan,
        {
            "vision_fallback": "vision_fallback",
            "fill_form": "fill_form",
        },
    )
    builder.add_edge("vision_fallback", "fill_form")
    builder.add_edge("fill_form", "generate_answers")
    builder.add_edge("generate_answers", "review")
    builder.add_conditional_edges(
        "review",
        route_after_review,
        {
            "submit_application": "submit_application",
            "end_without_submit": END,
        },
    )
    builder.add_edge("submit_application", END)

    return builder.compile()

