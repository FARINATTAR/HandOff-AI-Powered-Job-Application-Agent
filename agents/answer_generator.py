"""LLM-powered answer generator for open-ended job application questions."""

import os
from typing import Dict, List, Optional
from dotenv import load_dotenv
from agents.dom_scanner import FormField
from utils.resume_loader import ResumeProfile

load_dotenv()


class AnswerGenerator:
    """Generates concise, tailored responses for application questions using Gemini."""

    def __init__(self, api_key: Optional[str] = None, model_name: str = "gemini-2.5-flash"):
        self.api_key = api_key or os.getenv("GEMINI_API_KEY")
        self.model_name = model_name
        self.client = None

        if self.api_key and self.api_key.strip():
            try:
                from google import genai
                self.client = genai.Client(api_key=self.api_key)
            except Exception as e:
                print(f"[answer_generator] Warning initializing Gemini client: {e}")

    def build_system_context(self, profile: ResumeProfile, job_description: Optional[str] = None) -> str:
        """Create a concise profile and JD context string for the prompt."""
        p = profile.personal
        skills_str = ", ".join(profile.skills[:10]) if profile.skills else "Software Engineering"
        summary = profile.summary or f"{p.full_name} is an experienced professional in software engineering."
        recent_role = ""
        if profile.experience:
            r = profile.experience[0]
            recent_role = f"Recent role: {r.title} at {r.company}. {r.description or ''}"

        disclosures = (
            f"Candidate Disclosures:\n"
            f"- Disability: {p.disability_status or 'No'}\n"
            f"- Veteran: {p.veteran_status or 'No'}\n"
            f"- Work Authorization: {p.work_authorization or 'Yes'}\n"
            f"- Requires Visa Sponsorship: {p.requires_sponsorship or 'No'}\n"
            f"- Willing to Relocate: {p.willing_to_relocate or 'Yes'}\n"
        )

        custom_instructions = ""
        if p.custom_ai_instructions:
            custom_instructions = f"\nCandidate's Specific Instructions & Context:\n{p.custom_ai_instructions}\n"

        context = (
            f"Candidate Name: {p.full_name}\n"
            f"Summary: {summary}\n"
            f"Key Skills: {skills_str}\n"
            f"{recent_role}\n"
            f"{disclosures}"
            f"{custom_instructions}"
        )
        if job_description:
            context += f"\nTarget Job Context: {job_description[:500]}\n"
        return context

    def generate_answer(self, question: str, profile: ResumeProfile, job_description: Optional[str] = None) -> str:
        """Generate a focused, tailored answer to a single question."""
        p = profile.personal
        q_clean = question.strip().lower()

        # Check explicit custom answers from candidate memory
        if getattr(p, "custom_answers", None):
            for custom_q, custom_a in p.custom_answers.items():
                if custom_q.lower() in q_clean or q_clean in custom_q.lower():
                    return str(custom_a)

        # Quick check for standard disclosure questions
        if any(w in q_clean for w in ["disability", "handicap", "impairment"]):
            return p.disability_status or "No"
        if any(w in q_clean for w in ["veteran", "military service"]):
            return p.veteran_status or "No"
        if any(w in q_clean for w in ["authorized to work", "work authorization", "legally authorized"]):
            return p.work_authorization or "Yes"
        if any(w in q_clean for w in ["require sponsorship", "need sponsorship", "visa sponsorship"]):
            return p.requires_sponsorship or "No"

        context = self.build_system_context(profile, job_description)

        if not self.client:
            # Deterministic fallback when Gemini API key is not configured
            if p.custom_ai_instructions:
                return (
                    f"With my background in {', '.join(profile.skills[:3]) if profile.skills else 'software development'}, "
                    f"I bring practical experience that aligns with this role. {p.custom_ai_instructions[:120]}"
                )
            return (
                f"With my background in {', '.join(profile.skills[:3]) if profile.skills else 'software development'}, "
                f"I am eager to contribute my technical experience to deliver high-impact results."
            )

        prompt = (
            "You are assisting a candidate in completing a job application.\n"
            f"{context}\n"
            f"Question: {question}\n\n"
            "Requirements for the answer:\n"
            "- Write in the first person ('I', 'my') representing the candidate.\n"
            "- Follow the Candidate's Specific Instructions strictly if provided above.\n"
            "- Keep it strictly professional, concise, and between 2 to 3 sentences.\n"
            "- Directly reference the candidate's actual skills or experience.\n"
            "- Do NOT include bullet points, markdown quotes, greetings, or sign-offs.\n"
            "- Return only the plain response text."
        )

        try:
            response = self.client.models.generate_content(
                model=self.model_name,
                contents=prompt,
            )
            text = (response.text or "").strip()
            # Clean up any residual markdown wraps
            if text.startswith('"') and text.endswith('"'):
                text = text[1:-1].strip()
            return text
        except Exception as e:
            print(f"[answer_generator] Gemini API error: {e}. Using structured fallback.")
            return (
                f"With my background in {', '.join(profile.skills[:3]) if profile.skills else 'engineering'}, "
                f"I am excited to apply my skills to solve challenging problems and drive impact."
            )

    @staticmethod
    def is_subjective_question(field: FormField) -> bool:
        """Determine whether a field is an open-ended question rather than a factual attribute input."""
        label_text = " ".join([
            field.label or "",
            field.name or "",
            field.placeholder or "",
            field.element_id or ""
        ]).lower().strip()

        # Bot verification / Captcha / CSRF blacklist - NEVER answer these!
        bot_indicators = [
            "recaptcha", "g-recaptcha", "hcaptcha", "turnstile", "cf-turnstile",
            "captcha", "csrf", "_token", "authenticity_token", "nonce"
        ]
        if any(b in label_text for b in bot_indicators):
            return False

        # Resume paste / CV textarea blacklist - NEVER inject subjective essay answers into resume paste!
        resume_indicators = [
            "resume", "resumepaste", "paste resume", "copy and paste resume", "paste_resume",
            "cv", "curriculum vitae"
        ]
        if any(r in label_text for r in resume_indicators):
            return False

        # Strictly cover letter titled fields - Candidate requested to leave cover letter empty
        clean_label = (field.label or "").strip().lower()
        if clean_label in ["cover letter", "cover letter (optional)", "paste cover letter", "upload cover letter"]:
            return False

        # Factual blacklist — never inject essay answers into these!
        factual_indicators = [
            "ctc", "salary", "compensation", "lpa", "inr", "usd", "amount", "pay",
            "notice", "period", "joining", "availability",
            "address", "city", "state", "pincode", "zip", "postal", "country", "location",
            "phone", "mobile", "cell", "telephone", "contact",
            "email", "first name", "last name", "full name", "gender", "dob", "birth",
            "linkedin", "github", "portfolio", "website", "url", "link",
            "years", "experience", "company", "employer", "organization", "school", "college", "degree"
        ]
        if any(f in label_text for f in factual_indicators):
            return False

        # Textarea elements are typically long-form answers
        if field.field_type == "textarea":
            return True

        # Single-line text inputs must be phrased as an open question
        question_indicators = [
            "why", "describe", "tell us", "how would you", "what makes you",
            "about you", "about yourself", "summary", "reason",
            "additional", "anything else", "explain", "motivation"
        ]
        return any(q in label_text for q in question_indicators)

    def generate_answers_for_fields(
        self,
        unmapped_fields: List[FormField],
        profile: ResumeProfile,
        job_description: Optional[str] = None
    ) -> Dict[str, str]:
        """Generate answers for open-ended text and textarea questions."""
        answers: Dict[str, str] = {}

        for field in unmapped_fields:
            if not self.is_subjective_question(field):
                continue

            label_or_name = field.label or field.name or field.placeholder
            if not label_or_name:
                continue

            print(f"[answer_generator] Generating answer for open-ended question: '{label_or_name}'")
            ans = self.generate_answer(label_or_name, profile, job_description)
            answers[field.selector] = ans

        return answers

