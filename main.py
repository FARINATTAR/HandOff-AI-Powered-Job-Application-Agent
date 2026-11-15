"""HandOff - AI-Powered Autonomous Job Application Agent.

Command-line interface for running single or batch job applications.
"""

import argparse
import os
import sys
from typing import Optional

from graph.workflow import build_application_workflow, HandOffState
from agents.review_manager import ReviewManager
from utils.batch_runner import load_urls_from_file, run_batch
from utils.resume_parser import parse_and_save_resume


def resolve_resume_path(resume_input: Optional[str]) -> Optional[str]:
    """If resume_input is PDF, DOCX, TEX, etc., parse it to JSON first."""
    if not resume_input:
        return None
    ext = os.path.splitext(resume_input)[1].lower()
    if ext != ".json":
        print(f"[main] Detected non-JSON resume file '{resume_input}'. Parsing automatically...")
        parse_and_save_resume(resume_input, "config/resume.json")
        return "config/resume.json"
    return resume_input


def run_single(
    job_url: str,
    resume_path: Optional[str] = None,
    resume_file_path: Optional[str] = None,
    job_description: Optional[str] = None,
    auto_approve: bool = False,
    headless: bool = False,
) -> None:
    """Run application agent on a single job posting URL."""
    print("=" * 65)
    print("      🚀 HANDOFF — AUTONOMOUS JOB APPLICATION AGENT")
    print("=" * 65)
    print(f"Target URL: {job_url}")

    workflow = build_application_workflow()
    state: HandOffState = {
        "job_url": job_url,
        "resume_path": resume_path,
        "resume_file_path": resume_file_path,
        "job_description": job_description,
        "user_approved": auto_approve,
    }

    try:
        final_state = workflow.invoke(state)

        # Present human review screen
        ReviewManager.render_summary(
            job_url=final_state.get("job_url", job_url),
            page_title=final_state.get("page_title", "N/A"),
            filled_fields=final_state.get("filled_fields", []),
            generated_answers=final_state.get("generated_answers", {}),
            submit_btn=final_state.get("submit_button"),
        )

        if not auto_approve:
            decision = ReviewManager.get_decision(interactive=True)
            if decision.approved:
                print("\n[main] User approved! Triggering submission node...")
                # Execute submit node
                from graph.workflow import node_submit
                submit_res = node_submit(final_state)
                print(f"[main] Submission status: {submit_res.get('status')}")
            else:
                print(f"\n[main] Action chosen: {decision.action}. Application was NOT submitted.")
        else:
            print(f"\n[main] Auto-approved submission status: {final_state.get('status')}")

    except Exception as e:
        print(f"\n[main] Error during application execution: {e}")
    finally:
        if "browser_agent" in final_state and final_state["browser_agent"]:
            final_state["browser_agent"].close()


def main() -> None:
    parser = argparse.ArgumentParser(
        description="HandOff: AI-Powered Autonomous Job Application Agent"
    )
    parser.add_argument("url", nargs="?", help="Target job application URL")
    parser.add_argument("--batch", help="Path to text file containing job URLs (one per line)")
    parser.add_argument("--resume", help="Path to resume file (.pdf, .docx, .tex, .json, .txt)")
    parser.add_argument("--parse-resume", help="Parse any resume file (.pdf, .docx, .tex, .txt) and save to config/resume.json")
    parser.add_argument("--upload", help="Path to resume PDF/DOCX file for upload")
    parser.add_argument("--jd", help="Optional job description text or summary for tailored answers")
    parser.add_argument("--auto-approve", action="store_true", help="Auto-approve without interactive prompt")
    parser.add_argument("--headless", action="store_true", help="Run browser in headless mode")

    args = parser.parse_args()

    if args.parse_resume:
        parse_and_save_resume(args.parse_resume)
        return

    active_resume = resolve_resume_path(args.resume)

    if args.batch:
        urls = load_urls_from_file(args.batch)
        run_batch(
            urls=urls,
            resume_path=active_resume,
            resume_file_path=args.upload,
            auto_approve=args.auto_approve,
            headless=args.headless,
        )
    elif args.url:
        run_single(
            job_url=args.url,
            resume_path=active_resume,
            resume_file_path=args.upload,
            job_description=args.jd,
            auto_approve=args.auto_approve,
            headless=args.headless,
        )
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
