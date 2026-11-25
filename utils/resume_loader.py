"""Resume data models and loader with schema validation."""

import json
import os
from typing import List, Optional
from pydantic import BaseModel, Field


class PersonalInfo(BaseModel):
    first_name: str = Field(..., description="Candidate first name")
    last_name: str = Field(..., description="Candidate last name")
    email: str = Field(..., description="Candidate email address")
    phone: str = Field(..., description="Candidate phone number")
    location: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    country: Optional[str] = "India"
    pincode: Optional[str] = None
    current_company: Optional[str] = None
    total_experience_years: Optional[str] = None
    current_ctc: Optional[str] = None
    expected_ctc: Optional[str] = None
    notice_period: Optional[str] = "Immediate"
    linkedin: Optional[str] = None
    github: Optional[str] = None
    portfolio: Optional[str] = None
    # Screening disclosures
    disability_status: Optional[str] = "No"
    veteran_status: Optional[str] = "No"
    work_authorization: Optional[str] = "Yes"
    requires_sponsorship: Optional[str] = "No"
    willing_to_relocate: Optional[str] = "Yes"
    gender: Optional[str] = "Prefer not to say"
    # Custom AI context & guidance
    custom_ai_instructions: Optional[str] = None
    custom_answers: Optional[dict] = Field(default_factory=dict)

    @property
    def full_name(self) -> str:
        return f"{self.first_name} {self.last_name}".strip()


class ExperienceItem(BaseModel):
    title: str
    company: str
    duration: Optional[str] = None
    description: Optional[str] = None


class EducationItem(BaseModel):
    degree: str
    institution: str
    year: Optional[str] = None


class ProjectItem(BaseModel):
    name: str
    tech: Optional[str] = None
    description: Optional[str] = None


class ResumeProfile(BaseModel):
    personal: PersonalInfo
    summary: Optional[str] = None
    experience: List[ExperienceItem] = Field(default_factory=list)
    education: List[EducationItem] = Field(default_factory=list)
    skills: List[str] = Field(default_factory=list)
    projects: List[ProjectItem] = Field(default_factory=list)
    certifications: List[str] = Field(default_factory=list)


def load_resume_profile(config_path: Optional[str] = None) -> ResumeProfile:
    """Load and validate the candidate profile from JSON file.

    Falls back to config/resume.example.json if personal config/resume.json is not found.
    """
    if config_path and os.path.exists(config_path):
        target_path = config_path
    elif os.path.exists("config/resume.json"):
        target_path = "config/resume.json"
    elif os.path.exists("config/resume.example.json"):
        print("[resume_loader] config/resume.json not found, using config/resume.example.json")
        target_path = "config/resume.example.json"
    else:
        raise FileNotFoundError("Neither config/resume.json nor config/resume.example.json found.")

    with open(target_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    profile = ResumeProfile(**data)
    print(f"[resume_loader] Loaded profile for: {profile.personal.full_name}")
    return profile


if __name__ == "__main__":
    profile = load_resume_profile()
    print("Full Name:", profile.personal.full_name)
    print("Email:", profile.personal.email)
    print("Skills Count:", len(profile.skills))

