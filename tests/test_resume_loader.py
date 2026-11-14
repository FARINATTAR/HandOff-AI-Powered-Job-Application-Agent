"""Test suite for resume schema validation and loading."""

from utils.resume_loader import load_resume_profile, ResumeProfile


def test_resume_loader_example():
    """Verify example resume loads and conforms to schema."""
    profile = load_resume_profile("config/resume.example.json")
    assert isinstance(profile, ResumeProfile)
    assert profile.personal.first_name == "John"
    assert profile.personal.last_name == "Doe"
    assert profile.personal.full_name == "John Doe"
    assert "@" in profile.personal.email
    assert len(profile.skills) > 0
    print("[test] Resume loader test passed successfully.")


if __name__ == "__main__":
    test_resume_loader_example()

