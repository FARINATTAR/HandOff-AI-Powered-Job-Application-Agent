"""Unified test runner executing all HandOff test suites sequentially."""

import sys
import tests.test_browser
import tests.test_scanner
import tests.test_resume_loader
import tests.test_resume_parser
import tests.test_filler
import tests.test_answer_generator
import tests.test_vision
import tests.test_review_manager
import tests.test_workflow
import tests.test_batch_runner
import tests.test_history
import tests.test_jd_extractor
import tests.test_api
import tests.test_post_job_parser
import tests.test_linkedin_agent


def run_all() -> None:
    print("=" * 60)
    print("       RUNNING COMPLETE HANDOFF VERIFICATION SUITE")
    print("=" * 60)

    suites = [
        ("Browser Lifecycle", tests.test_browser.test_browser_agent_lifecycle),
        ("Resume Loader Schema", tests.test_resume_loader.test_resume_loader_example),
        ("Universal Resume Parser", tests.test_resume_parser.test_resume_parser_latex_and_text),
        ("DOM Scanner Detection", tests.test_scanner.test_dom_scanner_detection),
        ("Form Filler Mapping", tests.test_filler.test_form_filler_matching_and_filling),
        ("Form Filler Disclosures & Dropdowns", tests.test_filler.test_form_filler_disclosures_and_select),
        ("Form Filler Salary Breakdown", tests.test_filler.test_form_filler_salary_breakdown),
        ("Form Filler Email vs Username", tests.test_filler.test_form_filler_email_not_confused_with_username),
        ("Answer Generator Context & Answers", tests.test_answer_generator.test_answer_generator_context_and_formatting),
        ("Vision Deduplication Merge", tests.test_vision.test_vision_field_merge_and_deduplication),
        ("Vision File Error Handling", tests.test_vision.test_vision_file_not_found),
        ("Review Manager Rendering", tests.test_review_manager.test_review_manager_rendering),
        ("Review Manager Decisions", tests.test_review_manager.test_review_manager_decisions),
        ("LangGraph End-to-End Workflow", tests.test_workflow.test_workflow_graph_compilation_and_execution),
        ("LangGraph Multi-Step Workflow", tests.test_workflow.test_multi_step_workflow),
        ("Batch URL Parsing", tests.test_batch_runner.test_load_urls_from_file),
        ("Batch Runner Error Isolation", tests.test_batch_runner.test_batch_runner_isolation),
        ("Application History Store", tests.test_history.test_history_record_and_get),
        ("Job Description Extractor", tests.test_jd_extractor.test_jd_metadata_extraction),
        ("FastAPI Dashboard Index", tests.test_api.test_index_page),
        ("FastAPI Profile API", tests.test_api.test_get_profile),
        ("FastAPI Resume Upload API", tests.test_api.test_upload_resume_api),
        ("FastAPI History API", tests.test_api.test_history_api),
        ("FastAPI LinkedIn Radar API", tests.test_api.test_linkedin_leads_api),
        ("Post Job Parser Heuristics", tests.test_post_job_parser.test_parse_post_comprehensive),
        ("Post Job Cold Email Draft", tests.test_post_job_parser.test_draft_cold_email),
        ("LinkedIn HTML Lead Extractor", tests.test_linkedin_agent.test_extract_leads_from_html),
    ]

    passed = 0
    failed = 0

    for name, test_fn in suites:
        print(f"\n[RUNNING] {name}...")
        try:
            test_fn()
            print(f"[PASS] {name}")
            passed += 1
        except Exception as e:
            print(f"[FAIL] {name}: {e}")
            failed += 1

    print("\n" + "=" * 60)
    print(f"RESULTS: {passed} PASSED, {failed} FAILED (Total: {len(suites)})")
    print("=" * 60)

    if failed > 0:
        sys.exit(1)


if __name__ == "__main__":
    run_all()

