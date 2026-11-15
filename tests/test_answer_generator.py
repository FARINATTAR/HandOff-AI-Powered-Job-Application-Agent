"""Test suite for LLM answer generator."""

from agents.answer_generator import AnswerGenerator
from agents.dom_scanner import FormField
from utils.resume_loader import load_resume_profile


def test_answer_generator_context_and_formatting():
    profile = load_resume_profile("config/resume.example.json")
    generator = AnswerGenerator()

    # 1. Context check
    context = generator.build_system_context(profile, "Seeking Python automation engineer")
    assert "John Doe" in context
    assert "Python" in context

    # 2. Answer generation check
    question = "Why are you interested in this role?"
    answer = generator.generate_answer(question, profile, "Senior Backend Automation Role")

    assert len(answer) > 20, "Answer should be substantive"
    assert not answer.startswith("```"), "Answer should be plain text, not markdown code block"
    assert "I " in answer or "my " in answer.lower(), "Answer should be in first person"
    print(f"[test] Generated answer sample: {answer}")

    # 3. Unmapped fields batch check
    unmapped = [
        FormField(
            element_id="cover-letter",
            field_type="textarea",
            name="cover_letter",
            label="Why are you a good fit?",
            selector="#cover-letter",
        )
    ]
    answers_map = generator.generate_answers_for_fields(unmapped, profile)
    assert "#cover-letter" in answers_map
    assert len(answers_map["#cover-letter"]) > 10

    print("[test] Answer generator test passed successfully.")


if __name__ == "__main__":
    test_answer_generator_context_and_formatting()

