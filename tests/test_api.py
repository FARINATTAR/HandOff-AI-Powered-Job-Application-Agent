"""Test suite for FastAPI web dashboard endpoints."""

import io
from fastapi.testclient import TestClient
from app import app


client = TestClient(app)


def test_index_page():
    res = client.get("/")
    assert res.status_code == 200
    assert "HandOff" in res.text
    assert "Apply" in res.text
    print("[test] Dashboard index HTML served successfully.")


def test_get_profile():
    res = client.get("/api/resume/profile")
    assert res.status_code == 200
    data = res.json()
    assert "personal" in data or "error" in data
    print("[test] Profile endpoint returned valid response.")


def test_upload_resume_api():
    import os
    sample_text_resume = b"Jane Smith\nEmail: jane.smith@example.com\nPhone: +1-555-8899\nSkills: Python, Playwright"
    file_payload = {"file": ("test_resume.txt", io.BytesIO(sample_text_resume), "text/plain")}

    backup_profile = None
    if os.path.exists("config/resume.json"):
        with open("config/resume.json", "r", encoding="utf-8") as f:
            backup_profile = f.read()

    try:
        res = client.post("/api/resume/upload", files=file_payload)
        assert res.status_code == 200
        data = res.json()
        assert data["success"] is True
        assert "Jane" in data["name"]
        print("[test] Resume upload and parsing API verified successfully.")
    finally:
        if backup_profile:
            with open("config/resume.json", "w", encoding="utf-8") as f:
                f.write(backup_profile)
        test_file = os.path.join("uploads", "test_resume.txt")
        if os.path.exists(test_file):
            try:
                os.remove(test_file)
            except Exception:
                pass


def test_history_api():
    res = client.get("/api/history")
    assert res.status_code == 200
    assert isinstance(res.json(), list)

    del_res = client.delete("/api/history")
    assert del_res.status_code == 200
    assert del_res.json()["success"] is True
    print("[test] History API endpoints verified successfully.")


def test_linkedin_leads_api():
    # Test GET
    res = client.get("/api/linkedin/leads")
    assert res.status_code == 200
    assert isinstance(res.json(), list)

    # Test DELETE
    del_res = client.delete("/api/linkedin/leads")
    assert del_res.status_code == 200
    assert del_res.json()["success"] is True

    # Test Draft Email
    draft_res = client.post(
        "/api/linkedin/draft-email",
        json={
            "role": "Senior Python Developer",
            "company": "Swiggy",
            "email": "careers@swiggy.in",
            "post_text": "We are hiring Senior Python Developer at Swiggy!",
        },
    )
    assert draft_res.status_code == 200
    draft_data = draft_res.json()
    assert draft_data["success"] is True
    assert "careers@swiggy.in" in draft_data["recipient"]
    assert "Senior Python Developer" in draft_data["subject"]
    assert "Swiggy" in draft_data["body"]
    print("[test] LinkedIn leads and draft email API verified successfully.")


if __name__ == "__main__":
    test_index_page()
    test_get_profile()
    test_upload_resume_api()
    test_history_api()
    test_linkedin_leads_api()


