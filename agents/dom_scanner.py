"""DOM scanner module for extracting form fields, dropdowns, and buttons from web pages."""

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

    def scan_form_fields(self) -> List[FormField]:
        """Scan the page and return all interactive form fields."""
        js_extractor = """
        () => {
            const fields = [];
            let counter = 0;

            function findLabel(element) {
                // 1. Label tag with for attribute
                if (element.id) {
                    const labelEl = document.querySelector(`label[for="${element.id}"]`);
                    if (labelEl && labelEl.innerText.trim()) {
                        return labelEl.innerText.trim();
                    }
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
                // 4. Preceding sibling or parent container heading/text
                const prevEl = element.previousElementSibling;
                if (prevEl && (prevEl.tagName === 'LABEL' || prevEl.tagName === 'SPAN' || prevEl.tagName === 'P')) {
                    if (prevEl.innerText.trim()) return prevEl.innerText.trim();
                }

                // 5. Placeholder or name fallback
                return element.getAttribute('placeholder') || element.getAttribute('name') || '';
            }

            // Scan input, textarea, select
            const elements = document.querySelectorAll('input:not([type="hidden"]), textarea, select');
            elements.forEach((el) => {
                const tag = el.tagName.toLowerCase();
                const typeAttr = (el.getAttribute('type') || '').toLowerCase();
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
            const buttons = Array.from(document.querySelectorAll('button, input[type="submit"], input[type="button"], a[role="button"]'));
            for (const btn of buttons) {
                const text = (btn.innerText || btn.value || '').toLowerCase().trim();
                const isSubmit = btn.type === 'submit' || 
                                 text.includes('submit') || 
                                 text.includes('apply') || 
                                 text.includes('continue') || 
                                 text.includes('next');
                if (isSubmit) {
                    const selector = btn.id ? `#${CSS.escape(btn.id)}` : 
                        (btn.name ? `button[name="${CSS.escape(btn.name)}"]` : 'button[type="submit"], input[type="submit"]');
                    return {
                        element_id: btn.id || 'submit_button',
                        field_type: 'button',
                        name: btn.getAttribute('name') || '',
                        label: btn.innerText.trim() || btn.value || 'Submit',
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

