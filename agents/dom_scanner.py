"""DOM scanner module for extracting form fields, dropdowns, and buttons from web pages."""

import os
from typing import List, Optional
from pydantic import BaseModel, Field
from playwright.sync_api import Page


class FormField(BaseModel):
    """Represents a single interactive form element on the page."""
    element_id: str = Field(default="")
    field_type: str = Field(..., description="text, email, tel, file, textarea, select, checkbox, radio, button")
    name: Optional[str] = None
    label: Optional[str] = None
    placeholder: Optional[str] = None
    required: bool = False
    options: List[str] = Field(default_factory=list)
    selector: str = Field(..., description="Unique CSS selector or xpath to locate the element")
    current_value: Optional[str] = None


class DOMScanner:
    """Scans and extracts structured form elements from a Playwright page."""

    def __init__(self, page: Page):
        self.page = page

    def reveal_form_if_needed(self) -> bool:
        """If on a landing page, resume gateway, or where form is hidden behind a button, reveal it."""
        try:
            # 1. Dismiss cookie banners if present so they don't block interactions
            cookie_triggers = [
                'button#onetrust-accept-btn-handler',
                'button:has-text("Accept all")',
                'button:has-text("Accept All")',
                'button:has-text("Accept Cookies")',
                'button:has-text("I Agree")',
                'button:has-text("Allow All")',
                '#cookie-accept',
            ]
            for sel in cookie_triggers:
                try:
                    loc = self.page.locator(sel).first
                    if loc.is_visible(timeout=300):
                        loc.click(timeout=1000)
                        self.page.wait_for_timeout(400)
                        break
                except Exception:
                    pass

            # 2. Check for Resume Gateway / Method Selection (e.g. Phenom People / MetLife 'ApplicationMethods', Workday 'Select Your Resume')
            is_resume_gateway = False
            try:
                curr_url = (self.page.url or "").lower()
                page_text = self.page.evaluate("() => (document.body ? document.body.innerText.toLowerCase() : '')")
                if "applicationmethods" in curr_url or "first time here" in page_text or "select your resume" in page_text or "choose a method" in page_text:
                    is_resume_gateway = True
            except Exception:
                pass

            if is_resume_gateway:
                # Find candidate resume file in uploads/
                resume_file = None
                if os.path.exists("uploads"):
                    resumes = []
                    for fname in os.listdir("uploads"):
                        fn_lower = fname.lower()
                        if fn_lower.endswith((".pdf", ".docx")) and not any(b in fn_lower for b in ["test", "sample", "dummy"]):
                            resumes.append(os.path.join("uploads", fname))
                    if resumes:
                        resumes.sort(key=lambda x: (1 if "farin" in os.path.basename(x).lower() else 0, os.path.getmtime(x)), reverse=True)
                        resume_file = os.path.abspath(resumes[0])

                if resume_file:
                    print(f"[dom_scanner] Detected Resume Gateway. Auto-uploading '{resume_file}' via 'From Device' to advance to application form...")
                    try:
                        # Method A: Set input file directly if input[type="file"] exists
                        file_inputs = self.page.locator('input[type="file"]')
                        if file_inputs.count() > 0:
                            file_inputs.first.set_input_files(resume_file)
                            self.page.wait_for_timeout(1000)

                        # Method B: Trigger via 'From Device' button click or file chooser
                        from_dev_btn = self.page.locator('button:has-text("From Device"), [aria-label*="From Device" i], div:has-text("From Device"), button:has-text("Upload Resume"), a:has-text("From Device")').last
                        if from_dev_btn.is_visible(timeout=1000):
                            try:
                                with self.page.expect_file_chooser(timeout=2000) as fc_info:
                                    from_dev_btn.click(timeout=1500)
                                fc = fc_info.value
                                fc.set_files(resume_file)
                            except Exception:
                                pass

                        # Wait for portal to process resume and advance to Step 2 (e.g. 'My Information')
                        print("[dom_scanner] Resume attached to gateway. Waiting for application form to load...")
                        for _ in range(8):
                            self.page.wait_for_timeout(1500)
                            u = (self.page.url or "").lower()
                            has_real_fields = self.page.evaluate("""
                                () => {
                                    const inputs = Array.from(document.querySelectorAll('input:not([type="hidden"]), textarea'));
                                    const joined = inputs.map(i => (i.name + ' ' + (i.placeholder || '') + ' ' + (i.id || '') + ' ' + (i.getAttribute('aria-label') || '')).toLowerCase()).join(' ');
                                    return joined.includes('first') || joined.includes('last') || joined.includes('phone') || joined.includes('address') || joined.includes('city');
                                }
                            """)
                            if "applicationmethods" not in u or has_real_fields:
                                print(f"[dom_scanner] Successfully advanced past gateway to: {self.page.url}")
                                return True
                    except Exception as e:
                        print(f"[dom_scanner] Resume gateway note: {e}")

            # 3. Check if actual application form fields already exist (ignoring existing-user login boxes)
            has_form_fields = self.page.evaluate("""
                () => {
                    const inputs = Array.from(document.querySelectorAll('input:not([type="hidden"]), textarea, select')).filter(el => {
                        const loginBox = el.closest('form, div[class*="login" i], div[id*="login" i], div[class*="registered" i]');
                        if (loginBox && loginBox.querySelector('input[type="password"]')) {
                            const cText = (loginBox.innerText || '').toLowerCase();
                            if (cText.includes('already registered') || cText.includes('existing user') || cText.includes('already have an account')) {
                                return false;
                            }
                        }
                        return true;
                    });
                    const joined = inputs.map(i => (i.name + ' ' + (i.placeholder || '') + ' ' + (i.id || '')).toLowerCase()).join(' ');
                    return joined.includes('name') || joined.includes('email') || joined.includes('phone') || joined.includes('resume');
                }
            """)
            if has_form_fields:
                return False

            triggers = [
                'button:has-text("Apply for This Job")',
                'a:has-text("Apply for This Job")',
                'button:has-text("Apply for this job")',
                'a:has-text("Apply for this job")',
                'button:has-text("Apply Now")',
                'a:has-text("Apply Now")',
                'button:has-text("Apply")',
                'a[href*="#apply"]',
                '[data-qa="apply-button"]',
                '#apply-btn',
            ]
            if is_resume_gateway:
                return False

            sso_skip = ("linkedin", "seek", "indeed", "google", "apple", "facebook", "sign in", "log in")
            for sel in triggers:
                try:
                    loc = self.page.locator(sel).first
                    if loc.is_visible(timeout=500):
                        btn_txt = (loc.inner_text(timeout=500) or "").lower()
                        if any(s in btn_txt for s in sso_skip):
                            continue
                        print(f"[dom_scanner] Detected landing page apply trigger: '{sel}'. Clicking to open form...")
                        loc.click()
                        self.page.wait_for_timeout(2000)
                        return True
                except Exception:
                    continue
        except Exception as e:
            print(f"[dom_scanner] Form reveal check note: {e}")
        return False

    def scan_form_fields(self) -> List[FormField]:
        """Scan the page and return all interactive form fields."""
        self.reveal_form_if_needed()

        js_extractor = """
        () => {
            const fields = [];
            let counter = 0;

            function findLabel(element) {
                // 1. Label tag with for attribute
                if (element.id) {
                    try {
                        const labelEl = document.querySelector(`label[for="${CSS.escape(element.id)}"]`);
                        if (labelEl && labelEl.innerText.trim()) {
                            return labelEl.innerText.trim();
                        }
                    } catch (e) {}
                }
                // 2. Parent label tag
                const parentLabel = element.closest('label');
                if (parentLabel && parentLabel.innerText.trim()) {
                    return parentLabel.innerText.trim();
                }
                // 3. Aria attributes
                if (element.getAttribute('aria-label')) {
                    return element.getAttribute('aria-label').trim();
                }
                const ariaLabelledBy = element.getAttribute('aria-labelledby');
                if (ariaLabelledBy) {
                    const byEl = document.getElementById(ariaLabelledBy);
                    if (byEl && byEl.innerText.trim()) {
                        return byEl.innerText.trim();
                    }
                }
                // 4. Preceding siblings of element
                let prev = element.previousElementSibling;
                while (prev) {
                    const txt = prev.innerText ? prev.innerText.trim() : '';
                    if (txt && txt.length < 80) return txt;
                    prev = prev.previousElementSibling;
                }
                // 5. Look inside the immediate field container without crossing into sibling fields
                let curr = element.parentElement;
                while (curr && curr.tagName !== 'FORM' && curr.tagName !== 'BODY') {
                    // Check if current wrapper has a label or title that specifically belongs to this field
                    const labels = curr.querySelectorAll('label, [class*="label" i], [class*="title" i], [class*="heading" i], [data-qa*="label" i]');
                    if (labels.length === 1 && !labels[0].contains(element) && labels[0] !== element) {
                        const txt = labels[0].innerText ? labels[0].innerText.trim() : '';
                        if (txt && txt.length < 80) return txt;
                    }
                    // Check if current container has a previous element sibling with label text
                    if (curr.previousElementSibling) {
                        const pPrev = curr.previousElementSibling;
                        if (pPrev.tagName === 'LABEL' || pPrev.matches?.('[class*="label" i]')) {
                            const txt = pPrev.innerText ? pPrev.innerText.trim() : '';
                            if (txt && txt.length < 80) return txt;
                        }
                    }
                    // If curr contains multiple inputs, stop walking up so we don't grab a sibling field's label
                    if (curr.querySelectorAll('input:not([type="hidden"]), textarea, select').length > 1) {
                        break;
                    }
                    curr = curr.parentElement;
                }

                // 6. Placeholder or name fallback
                return element.getAttribute('placeholder') || element.getAttribute('name') || '';
            }

            // Scan input, textarea, select (excluding password, hidden, and login fields)
            const elements = document.querySelectorAll('input:not([type="hidden"]):not([type="password"]), textarea, select');
            elements.forEach((el) => {
                const tag = el.tagName.toLowerCase();
                const typeAttr = (el.getAttribute('type') || '').toLowerCase();

                // Skip invisible/hidden elements (e.g., inactive steps in multi-step SPAs)
                // Keep file inputs even if visually hidden behind a custom upload button
                if (typeAttr !== 'file') {
                    const style = window.getComputedStyle(el);
                    if (style.display === 'none' || style.visibility === 'hidden' || el.offsetParent === null) {
                        return;
                    }
                }

                // Ignore inputs inside an "already registered" login box if it contains a password field
                const loginContainer = el.closest('form, div[class*="login" i], div[id*="login" i], div[class*="registered" i]');
                if (loginContainer && loginContainer.querySelector('input[type="password"]')) {
                    const cText = (loginContainer.innerText || '').toLowerCase();
                    if (cText.includes('already registered') || cText.includes('existing user') || cText.includes('already have an account')) {
                        return;
                    }
                }

                let fieldType = 'text';

                if (tag === 'textarea') {
                    fieldType = 'textarea';
                } else if (tag === 'select') {
                    fieldType = 'select';
                } else if (typeAttr) {
                    fieldType = typeAttr;
                }

                // Collect select options
                const options = [];
                if (tag === 'select') {
                    Array.from(el.querySelectorAll('option')).forEach(opt => {
                        const val = opt.text.trim() || opt.value.trim();
                        if (val) options.push(val);
                    });
                }

                counter++;
                const uniqueSelector = el.id ? `#${CSS.escape(el.id)}` : 
                    (el.name ? `${tag}[name="${CSS.escape(el.name)}"]` : `${tag}:nth-of-type(${counter})`);

                fields.push({
                    element_id: el.id || `field_${counter}`,
                    field_type: fieldType,
                    name: el.getAttribute('name') || '',
                    label: findLabel(el),
                    placeholder: el.getAttribute('placeholder') || '',
                    required: el.required || el.getAttribute('aria-required') === 'true',
                    options: options,
                    selector: uniqueSelector,
                    current_value: el.value || ''
                });
            });

            return fields;
        }
        """

        raw_fields = self.page.evaluate(js_extractor)
        parsed_fields = [FormField(**field_dict) for field_dict in raw_fields]
        print(f"[dom_scanner] Detected {len(parsed_fields)} form fields on page.")
        return parsed_fields

    def find_submit_button(self) -> Optional[FormField]:
        """Detect primary submit or continue button on the form."""
        js_btn_extractor = """
        () => {
            const buttons = Array.from(document.querySelectorAll('button, input[type="submit"], input[type="button"], a[role="button"]')).filter(btn => {
                const style = window.getComputedStyle(btn);
                return style.display !== 'none' && style.visibility !== 'hidden' && btn.offsetParent !== null;
            });
            
            // Priority 1: True submit buttons or explicit submit text
            for (const btn of buttons) {
                const text = (btn.innerText || btn.value || '').toLowerCase().trim();
                if (text.includes('log in') || text.includes('sign in') || text === 'login' || text === 'signin') {
                    continue;
                }
                const isExplicitSubmit = btn.type === 'submit' || 
                                         text === 'submit application' || 
                                         text === 'submit' || 
                                         text.includes('submit application') ||
                                         text.includes('complete application') ||
                                         text.includes('send application');
                if (isExplicitSubmit) {
                    const rawText = btn.innerText ? btn.innerText.trim() : (btn.value || 'Submit Application');
                    const selector = btn.id ? `#${CSS.escape(btn.id)}` : 
                        (btn.name ? `button[name="${CSS.escape(btn.name)}"]` : 
                        (btn.type === 'submit' ? 'button[type="submit"], input[type="submit"]' : `button:has-text("${rawText}")`));
                    return {
                        element_id: btn.id || 'submit_button',
                        field_type: 'button',
                        name: btn.getAttribute('name') || '',
                        label: rawText,
                        placeholder: '',
                        required: false,
                        options: [],
                        selector: selector,
                        current_value: ''
                    };
                }
            }

            // Priority 2: General apply or continue buttons
            for (const btn of buttons) {
                const text = (btn.innerText || btn.value || '').toLowerCase().trim();
                if (
                    text.includes('log in') || text.includes('sign in') ||
                    text === 'login' || text === 'signin' ||
                    text.includes('linkedin') || text.includes('seek') ||
                    text.includes('indeed') || text.includes('google')
                ) {
                    continue;
                }
                const isGeneral = text.includes('submit') || text.includes('apply') || text.includes('continue') || text.includes('next');
                if (isGeneral) {
                    const rawText = btn.innerText ? btn.innerText.trim() : (btn.value || 'Apply');
                    const selector = btn.id ? `#${CSS.escape(btn.id)}` : 
                        (btn.name ? `button[name="${CSS.escape(btn.name)}"]` : 
                        (rawText ? `button:has-text("${rawText}")` : 'button[type="submit"], input[type="submit"]'));
                    return {
                        element_id: btn.id || 'submit_button',
                        field_type: 'button',
                        name: btn.getAttribute('name') || '',
                        label: rawText,
                        placeholder: '',
                        required: false,
                        options: [],
                        selector: selector,
                        current_value: ''
                    };
                }
            }
            return null;
        }
        """
        raw_btn = self.page.evaluate(js_btn_extractor)
        if raw_btn:
            btn = FormField(**raw_btn)
            print(f"[dom_scanner] Found submit button: '{btn.label}' (selector: {btn.selector})")
            return btn
        return None

