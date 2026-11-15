"""Unit tests for the application history manager."""

import os
import pytest
from utils.history_manager import HistoryManager


TEST_STORAGE = "data/test_applications.json"


@pytest.fixture(autouse=True)
def cleanup():
    if os.path.exists(TEST_STORAGE):
        os.remove(TEST_STORAGE)
    yield
    if os.path.exists(TEST_STORAGE):
        os.remove(TEST_STORAGE)


def test_history_record_and_get():
    mgr = HistoryManager(storage_path=TEST_STORAGE)
    mgr.clear()
    assert mgr.get_all() == []

    rec = mgr.record(
        job_url="https://boards.greenhouse.io/stripe/jobs/12345",
        status="submitted",
        role="Frontend Engineer",
        company="Stripe",
        fields_filled_count=6,
        ai_answers_count=2,
    )

    assert rec.company == "Stripe"
    assert rec.status == "submitted"
    assert rec.fields_filled_count == 6

    records = mgr.get_all()
    assert len(records) == 1
    assert records[0]["company"] == "Stripe"
    assert records[0]["status"] == "submitted"
    print("[test] Application record created and retrieved successfully.")


def test_history_url_company_fallback():
    mgr = HistoryManager(storage_path=TEST_STORAGE)
    mgr.clear()
    rec = mgr.record(
        job_url="https://jobs.lever.co/figma/abc-def-ghi",
        status="skipped",
        role="Product Designer",
    )
    assert rec.company == "Figma"
    assert rec.status == "skipped"
    print("[test] Company extracted from Lever URL successfully.")


def test_history_clear():
    mgr = HistoryManager(storage_path=TEST_STORAGE)
    mgr.clear()
    mgr.record("https://example.com/job1", "submitted")
    mgr.record("https://example.com/job2", "failed")
    assert len(mgr.get_all()) == 2

    mgr.clear()
    assert mgr.get_all() == []
    print("[test] Application history cleared successfully.")


if __name__ == "__main__":
    test_history_record_and_get()
    test_history_url_company_fallback()
    test_history_clear()
    if os.path.exists(TEST_STORAGE):
        os.remove(TEST_STORAGE)
    print("ALL HISTORY TESTS PASSED")
