"""Batch processing runner for evaluating multiple job applications sequentially."""

import os
from typing import Dict, List, Optional
from pydantic import BaseModel, Field

from graph.workflow import build_application_workflow, HandOffState
from agents.review_manager import ReviewManager
from utils.history_manager import HistoryManager


class BatchItemResult(BaseModel):
    """Result of an individual job URL processing in batch mode."""
    job_url: str
    status: str
    error: Optional[str] = None
    fields_filled_count: int = 0


class BatchSummary(BaseModel):
    """Aggregated batch execution results."""
    total: int = 0
    submitted: int = 0
    skipped: int = 0
    failed: int = 0
    items: List[BatchItemResult] = Field(default_factory=list)


def load_urls_from_file(file_path: str) -> List[str]:
    """Parse list of non-empty URLs from a text file."""
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"URL list file not found: {file_path}")

    urls: List[str] = []
    with open(file_path, "r", encoding="utf-8") as f:
        for line in f:
            clean = line.strip()
            if clean and not clean.startswith("#"):
                urls.append(clean)
    return urls


def run_batch(
    urls: List[str],
    resume_path: Optional[str] = None,
    resume_file_path: Optional[str] = None,
    auto_approve: bool = False,
    headless: bool = True,
    record_history: bool = True,
) -> BatchSummary:
    """Execute application pipeline across a list of job URLs."""
    summary = BatchSummary(total=len(urls))
    workflow = build_application_workflow()
    history_mgr = HistoryManager() if record_history else None

    print(f"\n[batch] Starting batch run for {len(urls)} job URLs...")

    for idx, url in enumerate(urls, 1):
        print(f"\n[{idx}/{len(urls)}] Processing: {url}")
        state: HandOffState = {
            "job_url": url,
            "resume_path": resume_path,
            "resume_file_path": resume_file_path,
            "user_approved": auto_approve,
        }

        try:
            final_state = workflow.invoke(state)
            status = final_state.get("status", "unknown")
            filled_count = len(final_state.get("filled_fields", []))

            if status == "submitted":
                summary.submitted += 1
            else:
                summary.skipped += 1

            summary.items.append(
                BatchItemResult(
                    job_url=url,
                    status=status,
                    fields_filled_count=filled_count,
                )
            )
            if history_mgr:
                history_mgr.record(
                    job_url=url,
                    status=status,
                    role=final_state.get("page_title", "Job Application"),
                    fields_filled_count=filled_count,
                    ai_answers_count=len(final_state.get("generated_answers", {})),
                )

            # Cleanup browser instance from state
            if "browser_agent" in final_state and final_state["browser_agent"]:
                final_state["browser_agent"].close()

        except Exception as e:
            print(f"[batch] Error processing {url}: {e}")
            summary.failed += 1
            summary.items.append(
                BatchItemResult(job_url=url, status="error", error=str(e))
            )
            if history_mgr:
                history_mgr.record(
                    job_url=url,
                    status="failed",
                    notes=str(e),
                )

    print("\n" + "=" * 55)
    print("               🏁 BATCH RUN SUMMARY")
    print("=" * 55)
    print(f"Total Applications Processed : {summary.total}")
    print(f"Successfully Submitted       : {summary.submitted}")
    print(f"Skipped / Awaiting Review    : {summary.skipped}")
    print(f"Failed / Errored             : {summary.failed}")
    print("=" * 55)

    return summary

