"""Test suite for batch processing runner."""

import os
from utils.batch_runner import load_urls_from_file, run_batch


def test_load_urls_from_file():
    urls = load_urls_from_file("config/job_urls.example.txt")
    assert len(urls) >= 1
    for u in urls:
        assert u.startswith("http")
    print("[test] URL loading test passed.")


def test_batch_runner_isolation():
    # Pass two lightweight test URLs (one valid data URL, one intentionally invalid to test error isolation)
    test_urls = [
        "data:text/html,<html><head><title>Job 1</title></head><body><input name='first_name'/></body></html>",
        "invalid://bad-url-protocol",
    ]

    summary = run_batch(
        urls=test_urls,
        resume_path="config/resume.example.json",
        auto_approve=False,
        headless=True,
    )

    assert summary.total == 2
    # At least 1 was processed and 1 was caught by error handling without crashing process
    assert summary.failed == 1 or summary.skipped >= 1
    print("[test] Batch runner error isolation test passed successfully.")


if __name__ == "__main__":
    test_load_urls_from_file()
    test_batch_runner_isolation()

