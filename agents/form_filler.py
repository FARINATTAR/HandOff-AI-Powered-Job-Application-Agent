"""Rule-based form filler that maps candidate resume profile data into detected form fields."""

import re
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

        # ── LOGIN / AUTH FIELD BLACKLIST ──────────────────────────────────
        # NEVER fill password, login, signup, OTP, verification, or captcha fields
        auth_blacklist = [
            "password", "passwd", "pass_word", "confirm password", "new password",
            "login", "log in", "signin", "sign in", "sign_in",
            "otp", "verification code", "verify", "2fa", "mfa", "token",
            "captcha", "recaptcha", "g-recaptcha"
        ]
        if any(b in text_tokens for b in auth_blacklist):
            return None
        if field.field_type == "password":
            return None

        # First Name
        if any(token in text_tokens for token in ["first name", "firstname", "first_name", "given name", "fname"]):
            return ("first_name", p.first_name)

        # Last Name
        if any(token in text_tokens for token in ["last name", "lastname", "last_name", "surname", "family name", "lname"]):
            return ("last_name", p.last_name)

        # Email (Checked BEFORE Full Name to prevent 'username' from false-matching)
        if field.field_type == "email" or any(token in text_tokens for token in ["email", "e-mail", "electronic mail"]):
            return ("email", p.email)

        # Full Name (Strict phrase or explicit label to avoid matching 'username', 'filename', etc.)
        if "user" not in text_tokens and any(token in text_tokens for token in ["full name", "fullname", "full_name", "your name", "candidate name", "legal name", "applicant name", "complete name"]):
            return ("full_name", p.full_name)
        elif (field.label or "").strip().lower() in ["name", "name*", "name *", "full name", "full name*"] and "user" not in text_tokens:
            return ("full_name", p.full_name)

        # Phone / Mobile
        if field.field_type == "tel" or any(token in text_tokens for token in ["phone", "mobile", "mobile number", "cell", "contact number", "contact", "telephone", "88xx", "99xx", "xxxx"]):
            clean_digits = re.sub(r"\D", "", p.phone or "")
            if clean_digits.startswith("91") and len(clean_digits) == 12:
                ten_digits = clean_digits[2:]
            elif len(clean_digits) >= 10:
                ten_digits = clean_digits[-10:]
            else:
                ten_digits = clean_digits

            # If placeholder or pattern suggests 10 digits without country code
            if any(k in text_tokens for k in ["88xx", "99xx", "xxxx", "mobile", "10 digit"]):
                return ("phone", ten_digits)
            return ("phone", p.phone or ten_digits)

        # LinkedIn
        if "linkedin" in text_tokens and p.linkedin:
            return ("linkedin", p.linkedin)

        # GitHub
        if "github" in text_tokens and p.github:
            return ("github", p.github)

        # Portfolio / Website
        if any(token in text_tokens for token in ["portfolio", "website", "url", "personal site"]) and p.portfolio:
            return ("portfolio", p.portfolio)

        # Expected CTC / Salary (Checked BEFORE Current CTC)
        # Common-sense sanity guard: Expected CTC can NEVER be 0!
        if any(token in text_tokens for token in ["expected ctc", "expected salary", "desired salary", "salary expectation", "ectc", "expected", "desired"]):
            exp_val = str(p.expected_ctc or "").strip()
            if exp_val and exp_val != "0":
                return ("expected_ctc", exp_val)
            return None

        # Salary Breakdown: Variable Pay / Bonus
        if any(token in text_tokens for token in ["variable", "variable pay", "performance bonus", "retention bonus", "joining bonus", "bonus"]):
            var_val = getattr(p, "variable_pay", "0") or "0"
            return ("variable_pay", str(var_val))

        # Salary Breakdown: ESOPs / Stocks / Equity
        if any(token in text_tokens for token in ["esop", "esops", "stock options", "equity", "stock value", "stocks"]):
            esop_val = getattr(p, "esops", "0") or "0"
            return ("esops", str(esop_val))

        # Salary Breakdown: Fixed Salary / Base Salary
        if any(token in text_tokens for token in ["fixed salary", "base salary", "base annual salary", "fixed ctc", "base pay", "fixed"]):
            if "expected" in text_tokens or "desir" in text_tokens:
                return ("expected_fixed", str(p.expected_ctc or "7"))
            fix_val = getattr(p, "fixed_salary", None) or p.current_ctc or "0"
            return ("fixed_salary", str(fix_val))

        # Current CTC / Salary (Ensure 'expected' or 'desired' is strictly absent)
        if "expected" not in text_tokens and "desir" not in text_tokens:
            if any(token in text_tokens for token in ["current ctc", "current salary", "present salary", "present ctc", "current"]) or (
                ("ctc" in text_tokens or "salary" in text_tokens or "compensation" in text_tokens)
            ):
                if p.current_ctc is not None and str(p.current_ctc).strip() != "":
                    return ("current_ctc", str(p.current_ctc).strip())
                return None

        # Notice Period
        if any(token in text_tokens for token in ["notice period", "notice", "availability to join", "how soon can you join", "joining time"]):
            return ("notice_period", p.notice_period or "Immediate")

        # Education / Degree
        if any(token in text_tokens for token in ["education", "degree", "highest qualification", "qualification"]):
            edu_val = "Bachelors"
            if self.profile.education and len(self.profile.education) > 0:
                edu_val = self.profile.education[0].degree
            return ("education", edu_val)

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
        if any(token in text_tokens for token in ["years of experience", "total experience", "relevant experience", "experience in years", "experience", "yoe", "years"]):
            exp_val = p.total_experience_years
            if not exp_val and self.profile.experience:
                exp_val = str(len(self.profile.experience))
            if exp_val:
                return ("total_experience", str(exp_val))

        # Location / Address / City general
        if any(token in text_tokens for token in ["location", "current location"]) and p.location:
            return ("location", p.location)

        # Work Authorization
        if any(token in text_tokens for token in ["authorized to work", "legally authorized", "work authorization", "work permit", "eligible to work"]):
            return ("work_authorization", p.work_authorization or "Yes")

        # Visa Sponsorship
        if any(token in text_tokens for token in ["require sponsorship", "need sponsorship", "visa sponsorship", "future sponsorship", "require visa"]):
            return ("requires_sponsorship", p.requires_sponsorship or "No")

        # Disability Status
        if any(token in text_tokens for token in ["disability", "handicap", "physical or mental impairment", "self-identification of disability"]):
            return ("disability_status", p.disability_status or "No")

        # Veteran Status
        if any(token in text_tokens for token in ["veteran", "military service", "protected veteran", "armed forces"]):
            return ("veteran_status", p.veteran_status or "No")

        # Willingness to Relocate
        if any(token in text_tokens for token in ["willing to relocate", "open to relocate", "relocation"]):
            return ("willing_to_relocate", p.willing_to_relocate or "Yes")

        # Gender / Demographics
        if any(token in text_tokens for token in ["gender", "identify your gender", "what is your gender"]):
            return ("gender", p.gender or "Prefer not to say")

        # Custom Q&A user memory
        if getattr(p, "custom_answers", None):
            for k, val in p.custom_answers.items():
                if k.lower() in text_tokens and val:
                    return (k, str(val))

        # Cover letter - User explicitly requested to leave cover letter empty
        if any(token in text_tokens for token in ["cover letter", "cover_letter", "coverletter"]):
            return None

        # Resume file upload (exclude cover letter file inputs)
        if field.field_type == "file" and self.resume_file_path:
            if any(t in text_tokens for t in ["cover", "letter", "coverletter", "cl"]):
                print(f"[form_filler] Leaving cover letter file field '{field.selector}' empty per candidate preference.")
                return None
            return ("resume_file", self.resume_file_path)

        return None

    @staticmethod
    def _validate_value_for_field(field: FormField, data_key: str, value: str) -> bool:
        """Sanity check: does the value make sense for this field type?
        Prevents filling email fields with names, phone with emails, etc."""
        text_tokens = " ".join([
            field.name or "", field.label or "", field.placeholder or "", field.element_id or ""
        ]).lower()
        val = str(value).strip()

        # Email field must contain @ sign
        if field.field_type == "email" or data_key == "email":
            if "@" not in val:
                return False

        # Phone/tel field must be mostly digits
        if field.field_type == "tel" or data_key == "phone":
            digits = re.sub(r"\D", "", val)
            if len(digits) < 7:
                return False

        # If field asks for email but we're about to fill a name → reject
        if any(w in text_tokens for w in ["email", "e-mail"]) and "@" not in val:
            return False

        # If field asks for phone but value has @ → reject (it's an email)
        if any(w in text_tokens for w in ["phone", "mobile", "cell", "tel"]) and "@" in val:
            return False

        # If the field is a password field → never fill
        if field.field_type == "password":
            return False

        return True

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

            # Sanity guardrail: reject value if it doesn't make sense for this field type
            if not self._validate_value_for_field(field, data_key, str(value_to_fill)):
                print(f"[form_filler] SANITY REJECTED: '{data_key}' value '{value_to_fill}' doesn't match field '{field.label or field.name}' (type={field.field_type}). Skipping.")
                unmapped.append(field)
                continue

            try:
                if field.field_type == "file":
                    self.page.set_input_files(field.selector, value_to_fill, timeout=5000)
                elif field.field_type in ["checkbox", "radio"]:
                    self.page.check(field.selector)
                elif field.field_type == "select":
                    # Attempt intelligent matching against dropdown options
                    val_lower = str(value_to_fill).strip().lower()
                    matched_opt = None
                    if field.options:
                        for opt in field.options:
                            opt_clean = opt.strip().lower()
                            # Exact match or prefix match (e.g. "No" matches "No, I do not have a disability")
                            if val_lower == opt_clean or opt_clean.startswith(val_lower) or val_lower in opt_clean:
                                matched_opt = opt
                                break
                            # Education specific matching
                            if any(w in val_lower for w in ["bachelor", "graduate", "b.tech", "degree", "be", "b.s", "bs", "computer science", "bca", "engineering", "b.sc"]):
                                if any(w in opt_clean for w in ["bachelor", "b.tech", "b.e", "undergraduate", "graduate", "graduation", "degree"]):
                                    matched_opt = opt
                                    break
                    if matched_opt:
                        try:
                            self.page.select_option(field.selector, label=matched_opt, timeout=2000)
                        except Exception:
                            try:
                                self.page.select_option(field.selector, value=matched_opt, timeout=2000)
                            except Exception:
                                pass
                    else:
                        try:
                            self.page.select_option(field.selector, label=value_to_fill, timeout=2000)
                        except Exception:
                            try:
                                self.page.select_option(field.selector, value=value_to_fill, timeout=2000)
                            except Exception:
                                pass
                else:
                    try:
                        self.page.fill(field.selector, str(value_to_fill), timeout=5000)
                    except Exception as fill_err:
                        # If fill failed (e.g. phone with +91 on a number-only input), retry with clean 10 digits
                        clean_digits = re.sub(r"\D", "", str(value_to_fill))
                        if clean_digits:
                            self.page.fill(field.selector, clean_digits[-10:], timeout=5000)
                        else:
                            raise fill_err

                    # Special handling for City / Location autocomplete fields (e.g. Greenhouse, Lever, Workday)
                    is_location_field = data_key in ["city", "location", "address"] or any(
                        token in (field.name or "").lower() or token in (field.label or "").lower() or token in field.selector.lower()
                        for token in ["location", "city"]
                    )
                    if is_location_field:
                        try:
                            self.page.wait_for_timeout(400)
                            dropdown_selectors = [
                                "ul.ui-autocomplete li",
                                ".ui-menu-item",
                                "[role='listbox'] [role='option']",
                                ".pac-container .pac-item",
                                ".location-item",
                                ".select2-result",
                                ".dropdown-menu li",
                            ]
                            for d_sel in dropdown_selectors:
                                try:
                                    sug = self.page.locator(d_sel).first
                                    if sug.is_visible(timeout=300):
                                        sug.click(timeout=1000)
                                        print(f"[form_filler] Selected location autocomplete suggestion via '{d_sel}'")
                                        break
                                except Exception:
                                    continue
                        except Exception as loc_err:
                            print(f"[form_filler] Location autocomplete note: {loc_err}")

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

