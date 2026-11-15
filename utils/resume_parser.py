"""Universal resume parser supporting PDF, DOCX, LaTeX (.tex), Markdown, and plain text."""

import json
import os
import re
from typing import Optional
from dotenv import load_dotenv

from utils.resume_loader import ResumeProfile, PersonalInfo, ExperienceItem, EducationItem

load_dotenv()


def extract_text_from_pdf(file_path: str) -> str:
    """Extract raw text from a PDF file."""
    from pypdf import PdfReader
    reader = PdfReader(file_path)
    text = []
    for page in reader.pages:
        page_text = page.extract_text()
        if page_text:
            text.append(page_text)
    return "\n".join(text)


def extract_text_from_docx(file_path: str) -> str:
    """Extract raw text from a DOCX file."""
    import docx
    doc = docx.Document(file_path)
    return "\n".join([p.text for p in doc.paragraphs if p.text.strip()])


def extract_text_from_latex(file_path: str) -> str:
    """Extract readable text from a LaTeX (.tex) source file."""
    with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
        content = f.read()

    # Remove LaTeX comments
    content = re.sub(r"%.*", "", content)
    # Remove common commands like \textbf{...}, \href{...}{text}
    content = re.sub(r"\\href\{[^}]*\}\{([^}]*)\}", r"\1", content)
    content = re.sub(r"\\[a-zA-Z]+(\[[^\]]*\])?\{([^}]*)\}", r"\2", content)
    # Remove remaining backslash commands
    content = re.sub(r"\\[a-zA-Z]+", " ", content)
    # Remove braces
    content = re.sub(r"[{}]", " ", content)
    return content


def extract_text_from_file(file_path: str) -> str:
    """Extract plain text from PDF, DOCX, TEX, TXT, or MD files."""
    ext = os.path.splitext(file_path)[1].lower()

    if ext == ".pdf":
        return extract_text_from_pdf(file_path)
    elif ext == ".docx":
        return extract_text_from_docx(file_path)
    elif ext == ".tex":
        return extract_text_from_latex(file_path)
    elif ext in [".txt", ".md"]:
        with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
            return f.read()
    else:
        raise ValueError(f"Unsupported resume file format: '{ext}'. Supported formats: .pdf, .docx, .tex, .txt, .md")


def heuristic_parse_text(raw_text: str) -> ResumeProfile:
    """Fallback rule-based text extractor for email, phone, name, and skills."""
    # Email
    email_match = re.search(r"[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+", raw_text)
    email = email_match.group(0) if email_match else "candidate@example.com"

    # Phone
    phone_match = re.search(r"(\+?\d{1,3}[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}", raw_text)
    phone = phone_match.group(0) if phone_match else "+1-555-0100"

    # LinkedIn / GitHub
    li_match = re.search(r"linkedin\.com/in/[a-zA-Z0-9_-]+", raw_text)
    linkedin = f"https://{li_match.group(0)}" if li_match else None

    gh_match = re.search(r"github\.com/[a-zA-Z0-9_-]+", raw_text)
    github = f"https://{gh_match.group(0)}" if gh_match else None

    # First name / Last name heuristic (from first non-empty line)
    lines = [line.strip() for line in raw_text.split("\n") if line.strip()]
    first_name, last_name = "Candidate", "Name"
    if lines:
        words = lines[0].split()
        if len(words) >= 2:
            first_name, last_name = words[0], words[1]
        elif len(words) == 1:
            first_name = words[0]

    # Common skills keyword scan
    known_skills = [
        "Python", "JavaScript", "TypeScript", "Playwright", "Selenium", "LangChain",
        "React", "Node.js", "Java", "C++", "SQL", "Docker", "Git", "REST APIs",
        "FastAPI", "Django", "AWS", "CI/CD", "HTML", "CSS"
    ]
    detected_skills = [s for s in known_skills if re.search(r"\b" + re.escape(s) + r"\b", raw_text, re.IGNORECASE)]

    return ResumeProfile(
        personal=PersonalInfo(
            first_name=first_name,
            last_name=last_name,
            email=email,
            phone=phone,
            linkedin=linkedin,
            github=github,
        ),
        skills=detected_skills or ["Software Engineering", "Python"],
    )


def parse_resume_with_llm(raw_text: str, api_key: str) -> Optional[ResumeProfile]:
    """Parse raw resume text into structured ResumeProfile using Gemini API."""
    try:
        from google import genai
        client = genai.Client(api_key=api_key)

        prompt = (
            "You are an expert resume parser. Extract structured candidate profile from this resume text.\n\n"
            f"{raw_text[:4000]}\n\n"
            "Return a strict JSON object with this exact schema:\n"
            "{\n"
            '  "personal": {\n'
            '    "first_name": "string",\n'
            '    "last_name": "string",\n'
            '    "email": "string",\n'
            '    "phone": "string",\n'
            '    "location": "string or null",\n'
            '    "linkedin": "string or null",\n'
            '    "github": "string or null",\n'
            '    "portfolio": "string or null"\n'
            "  },\n"
            '  "summary": "string or null",\n'
            '  "skills": ["string"],\n'
            '  "experience": [{"title": "string", "company": "string", "duration": "string", "description": "string"}],\n'
            '  "education": [{"degree": "string", "institution": "string", "year": "string"}]\n'
            "}\n"
            "Return ONLY the raw JSON object without markdown formatting."
        )

        response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=prompt,
        )
        text = (response.text or "").strip()
        if text.startswith("```json"):
            text = text[7:]
        if text.startswith("```"):
            text = text[3:]
        if text.endswith("```"):
            text = text[:-3]

        data = json.loads(text.strip())
        return ResumeProfile(**data)
    except Exception as e:
        print(f"[resume_parser] Gemini parsing error: {e}. Falling back to heuristic parser.")
        return None


def parse_and_save_resume(file_path: str, output_json_path: str = "config/resume.json") -> ResumeProfile:
    """Parse resume from PDF/DOCX/TEX/TXT file and save as config/resume.json."""
    print(f"[resume_parser] Parsing resume file: {file_path}")
    raw_text = extract_text_from_file(file_path)

    api_key = os.getenv("GEMINI_API_KEY")
    profile = None
    if api_key and api_key.strip():
        profile = parse_resume_with_llm(raw_text, api_key)

    if not profile:
        profile = heuristic_parse_text(raw_text)

    # Save to output json
    out_dir = os.path.dirname(output_json_path)
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
    with open(output_json_path, "w", encoding="utf-8") as f:
        json.dump(profile.model_dump(), f, indent=2)

    print(f"[resume_parser] Successfully parsed profile for '{profile.personal.full_name}' and saved to {output_json_path}")
    return profile
