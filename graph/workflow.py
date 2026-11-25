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


def _detect_next_step_button(page) -> str:
    """Find a 'Next', 'Continue', 'Save & Continue' button on a multi-step form page.
    Returns the selector string if found, else empty string."""
    next_triggers = [
        'button:has-text("Save & Continue")',
        'button:has-text("Save and Continue")',
        'button:has-text("Next")',
        'button:has-text("Continue")',
        'button:has-text("Proceed")',
        'input[type="submit"][value*="Next" i]',
        'input[type="submit"][value*="Continue" i]',
        'input[type="submit"][value*="Save" i]',
        'a:has-text("Next")',
        'a:has-text("Continue")',
        'button:has-text("Save & Next")',
    ]
    for sel in next_triggers:
        try:
            loc = page.locator(sel).last
            if loc.is_visible(timeout=500) and not loc.is_disabled(timeout=300):
                txt = (loc.inner_text(timeout=300) or "").lower()
                if any(bad in txt for bad in ("linkedin", "seek", "log in", "sign in")):
                    continue
                return sel
        except Exception:
            continue
    return ""


def _is_final_review_page(page) -> bool:
    """Check if the current page looks like a final review/summary page (no more Next buttons)."""
    try:
        page_text = page.evaluate("() => (document.body ? document.body.innerText.toLowerCase() : '')")
        final_indicators = ["review and submit", "review your application", "review & submit",
                            "confirm submission", "ready to submit", "application summary"]
        return any(ind in page_text for ind in final_indicators)
    except Exception:
        return False


def node_fill_form(state: HandOffState) -> Dict[str, Any]:
    """Node: Match and fill detected fields using the candidate resume profile.
    Supports multi-step forms: fills current step, clicks Next/Continue, and repeats
    until there are no more steps or max iterations reached."""
    agent: BrowserAgent = state["browser_agent"]
    profile = load_resume_profile(state.get("resume_path"))
    raw_fields = [FormField(**f) for f in state.get("detected_fields", [])]

    # Auto-discover resume file for file upload inputs if not specified
    resume_file = state.get("resume_file_path")
    if not resume_file and os.path.exists("uploads"):
        candidate_first = (profile.personal.first_name or "").lower()
        real_resumes = []
        for fname in os.listdir("uploads"):
            fn_lower = fname.lower()
            if not fn_lower.endswith((".pdf", ".docx")):
                continue
            if any(bad in fn_lower for bad in ["test", "sample", "dummy"]):
                continue
            real_resumes.append(os.path.join("uploads", fname))

        if real_resumes:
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
            fallback_files = [
                os.path.join("uploads", f) for f in os.listdir("uploads")
                if not any(b in f.lower() for b in ["test", "sample", "dummy"]) and f.lower().endswith((".pdf", ".docx", ".txt"))
            ]
            if fallback_files:
                fallback_files.sort(key=lambda x: os.path.getmtime(x), reverse=True)
                resume_file = os.path.abspath(fallback_files[0])
                print(f"[node:fill_form] Auto-attached fallback resume: {resume_file}")

    all_filled = []
    all_unmapped = []
    all_generated_answers: Dict[str, str] = {}
    max_steps = 8  # Safety limit to prevent infinite loops

    # ── STEP 1: Fill current page fields ──
    filler = FormFiller(agent.page, profile, resume_file_path=resume_file)
    result = filler.fill_all(raw_fields)
    all_filled.extend(result.filled_fields)
    all_unmapped.extend(result.unmapped_fields)
    step_count = 1
    print(f"[node:fill_form] Step {step_count}: Filled {len(result.filled_fields)} fields.")

    # ── MULTI-STEP LOOP: Click Next/Continue and fill subsequent pages ──
    prev_url = agent.page.url
    while step_count < max_steps:
        # Check if this is the final review page
        if _is_final_review_page(agent.page):
            print(f"[node:fill_form] Reached final review page. Stopping multi-step loop.")
            break

        # Find a Next/Continue button
        next_sel = _detect_next_step_button(agent.page)
        if not next_sel:
            break  # No next button = single-page form or already on last step

        # Before leaving current step, answer any subjective questions visible on this step
        current_step_unmapped = [f for f in result.unmapped_fields if AnswerGenerator.is_subjective_question(f)] if step_count == 1 else []
        if current_step_unmapped:
            gen = AnswerGenerator()
            step_answers = gen.generate_answers_for_fields(
                current_step_unmapped, profile, job_description=state.get("job_description")
            )
            for sel, text in step_answers.items():
                try:
                    agent.page.fill(sel, text)
                    all_generated_answers[sel] = text
                    print(f"[node:fill_form] Step {step_count}: Injected AI answer into '{sel}'")
                except Exception:
                    pass

        # Click Next/Continue to advance
        try:
            print(f"[node:fill_form] Clicking '{next_sel}' to advance to next step...")
            agent.page.locator(next_sel).last.click(timeout=3000)
            agent.page.wait_for_timeout(2000)

            # Wait for the page to change (URL or DOM content)
            new_url = agent.page.url
            if new_url == prev_url:
                # URL didn't change, check if DOM changed (e.g. single-page app)
                agent.page.wait_for_timeout(1000)

            prev_url = agent.page.url
            step_count += 1
        except Exception as e:
            print(f"[node:fill_form] Could not advance to next step: {e}")
            break

        # Scan the new page for fields
        scanner = DOMScanner(agent.page)
        new_fields = scanner.scan_form_fields()
        if not new_fields:
            print(f"[node:fill_form] Step {step_count}: No new fields found. Done with multi-step.")
            break

        print(f"[node:fill_form] Step {step_count}: Found {len(new_fields)} new fields. Filling...")

        # Fill the new step's fields
        step_filler = FormFiller(agent.page, profile, resume_file_path=resume_file)
        step_result = step_filler.fill_all(new_fields)
        all_filled.extend(step_result.filled_fields)
        all_unmapped.extend(step_result.unmapped_fields)

        # Also generate and inject AI answers for this step's unmapped fields
        step_unmapped_questions = [f for f in step_result.unmapped_fields
                                  if AnswerGenerator.is_subjective_question(f)]
        if step_unmapped_questions:
            gen = AnswerGenerator()
            step_answers = gen.generate_answers_for_fields(
                step_unmapped_questions, profile, job_description=state.get("job_description")
            )
            for sel, text in step_answers.items():
                try:
                    agent.page.fill(sel, text)
                    all_generated_answers[sel] = text
                    print(f"[node:fill_form] Step {step_count}: Injected AI answer into '{sel}'")
                except Exception:
                    pass

        print(f"[node:fill_form] Step {step_count}: Filled {len(step_result.filled_fields)} fields.")

    if step_count > 1:
        print(f"[node:fill_form] Completed {step_count} form steps. Total filled: {len(all_filled)}")

    # Rescan for the submit button on the current (final) page
    final_scanner = DOMScanner(agent.page)
    final_submit = final_scanner.find_submit_button()

    return {
        "filled_fields": [r.model_dump() for r in all_filled],
        "unmapped_fields": [f.model_dump() for f in all_unmapped],
        "generated_answers": all_generated_answers,
        "submit_button": final_submit.model_dump() if final_submit else state.get("submit_button"),
        "status": "fields_filled",
    }


def node_generate_answers(state: HandOffState) -> Dict[str, Any]:
    """Node: Generate answers for subjective questions using LLM."""
    already_answered = dict(state.get("generated_answers") or {})
    unmapped = [FormField(**f) for f in state.get("unmapped_fields", []) if f.get("selector") not in already_answered]
    if not unmapped:
        return {"generated_answers": already_answered, "status": "answers_skipped" if not already_answered else "answers_generated"}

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

    already_answered.update(answers)
    return {
        "generated_answers": already_answered,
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

