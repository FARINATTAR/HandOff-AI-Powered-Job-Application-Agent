"""Rule-based form filler that maps candidate resume profile data into detected form fields."""

from typing import Dict, List, Optional, Tuple
from pydantic import BaseModel, Field
from playwright.sync_api import Page
from agents.dom_scanner import FormField
from utils.resume_loader import ResumeProfile


class FilledFieldRecord(BaseModel):
    """Log record of a filled field."""
    field_name: Optional[str] = None
    label: Optional[str] = None
    selector: str
    value_filled: str
    field_type: str


class FormFillResult(BaseModel):
    """Result of form filling operation."""
    filled_fields: List[FilledFieldRecord] = Field(default_factory=list)
    unmapped_fields: List[FormField] = Field(default_factory=list)


class FormFiller:
    """Matches and fills detected form fields using candidate resume profile."""

    def __init__(self, page: Page, profile: ResumeProfile, resume_file_path: Optional[str] = None):
        self.page = page
        self.profile = profile
        self.resume_file_path = resume_file_path

    def _determine_match(self, field: FormField) -> Optional[Tuple[str, str]]:
        """Return (data_key, value_to_fill) if field matches profile data, else None."""
        text_tokens = " ".join([
            field.name or "",
            field.label or "",
            field.placeholder or "",
            field.element_id or ""
        ]).lower()

        p = self.profile.personal

        # First Name
        if any(token in text_tokens for token in ["first name", "firstname", "first_name", "given name", "fname"]):
            return ("first_name", p.first_name)

        # Last Name
        if any(token in text_tokens for token in ["last name", "lastname", "last_name", "surname", "family name", "lname"]):
            return ("last_name", p.last_name)

        # Full Name (only if not specific first/last)
        if any(token in text_tokens for token in ["full name", "your name", "candidate name", "legal name"]) or (
            "name" in text_tokens and "company" not in text_tokens and "school" not in text_tokens
        ):
            return ("full_name", p.full_name)

        # Email
        if any(token in text_tokens for token in ["email", "e-mail"]):
            return ("email", p.email)

        # Phone
        if any(token in text_tokens for token in ["phone", "mobile", "cell", "contact number", "telephone"]):
            return ("phone", p.phone)

        # LinkedIn
        if "linkedin" in text_tokens and p.linkedin:
            return ("linkedin", p.linkedin)

        # GitHub
        if "github" in text_tokens and p.github:
            return ("github", p.github)

        # Portfolio / Website
        if any(token in text_tokens for token in ["portfolio", "website", "url", "personal site"]) and p.portfolio:
            return ("portfolio", p.portfolio)

        # Expected CTC / Salary
        if any(token in text_tokens for token in ["expected ctc", "expected salary", "desired salary", "salary expectation", "ectc"]):
            if p.expected_ctc:
                return ("expected_ctc", p.expected_ctc)
            return None

        # Current CTC / Salary
        if any(token in text_tokens for token in ["current ctc", "current salary", "present salary", "present ctc", "ctc", "compensation"]):
            if p.current_ctc:
                return ("current_ctc", p.current_ctc)
            return None

        # Notice Period
        if any(token in text_tokens for token in ["notice period", "notice", "availability to join", "how soon can you join", "joining time"]):
            return ("notice_period", p.notice_period or "Immediate")

        # City
        if "city" in text_tokens:
            city_val = p.city or p.location
            if city_val:
                return ("city", city_val)

        # State
        if "state" in text_tokens and p.state:
            return ("state", p.state)

        # Country
        if "country" in text_tokens and p.country:
            return ("country", p.country)

        # Pincode / Zip
        if any(token in text_tokens for token in ["pincode", "postal code", "zip code", "zip"]) and p.pincode:
            return ("pincode", p.pincode)

        # Address / Street
        if any(token in text_tokens for token in ["address", "street", "residence", "residential address"]):
            addr_val = p.location or p.city
            if addr_val:
                return ("address", addr_val)

        # Current Company
        if any(token in text_tokens for token in ["current company", "current employer", "present employer", "current organization"]):
            comp_val = p.current_company or (self.profile.experience[0].company if self.profile.experience else None)
            if comp_val:
                return ("current_company", comp_val)

        # Years of Experience
        if any(token in text_tokens for token in ["years of experience", "total experience", "relevant experience", "experience in years"]):
            exp_val = p.total_experience_years
            if not exp_val and self.profile.experience:
                exp_val = str(len(self.profile.experience))
            if exp_val:
                return ("total_experience", exp_val)

        # Location / Address / City general
        if any(token in text_tokens for token in ["location", "current location"]) and p.location:
            return ("location", p.location)

        # Resume file upload
        if field.field_type == "file" and self.resume_file_path:
            return ("resume_file", self.resume_file_path)

        return None

    def fill_all(self, detected_fields: List[FormField]) -> FormFillResult:
        """Fill all matched fields on the page and track unmapped ones."""
        filled_records: List[FilledFieldRecord] = []
        unmapped: List[FormField] = []

        for field in detected_fields:
            if field.field_type in ["button", "submit", "reset"]:
                continue

            match = self._determine_match(field)
            if not match:
                unmapped.append(field)
                continue

            data_key, value_to_fill = match

            try:
                if field.field_type == "file":
                    self.page.set_input_files(field.selector, value_to_fill)
                elif field.field_type == "checkbox":
                    self.page.check(field.selector)
                else:
                    self.page.fill(field.selector, value_to_fill)

                record = FilledFieldRecord(
                    field_name=field.name,
                    label=field.label,
                    selector=field.selector,
                    value_filled=value_to_fill,
                    field_type=field.field_type,
                )
                filled_records.append(record)
                print(f"[form_filler] Filled '{field.label or field.name}' with '{value_to_fill}'")
            except Exception as e:
                print(f"[form_filler] Failed to fill '{field.selector}': {e}")
                unmapped.append(field)

        print(f"[form_filler] Filled {len(filled_records)} fields. Unmapped fields: {len(unmapped)}")
        return FormFillResult(filled_fields=filled_records, unmapped_fields=unmapped)

