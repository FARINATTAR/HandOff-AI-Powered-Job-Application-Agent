"""Vision AI agent for visual form inspection and fallback field detection."""

import json
import os
from typing import List, Optional
from dotenv import load_dotenv
from agents.dom_scanner import FormField

load_dotenv()


class VisionAgent:
    """Uses multimodal Vision models to identify form elements visually when DOM fails."""

    def __init__(self, api_key: Optional[str] = None, model_name: str = "gemini-2.5-flash"):
        self.api_key = api_key or os.getenv("GEMINI_API_KEY")
        self.model_name = model_name
        self.client = None

        if self.api_key and self.api_key.strip():
            try:
                from google import genai
                self.client = genai.Client(api_key=self.api_key)
            except Exception as e:
                print(f"[vision_agent] Warning initializing Gemini Vision client: {e}")

    def analyze_screenshot(self, screenshot_path: str) -> List[FormField]:
        """Analyze a page screenshot to identify visible input fields and buttons."""
        if not os.path.exists(screenshot_path):
            raise FileNotFoundError(f"Screenshot file not found: {screenshot_path}")

        if not self.client:
            print("[vision_agent] Vision client not active (no API key). Returning empty fallback list.")
            return []

        try:
            from PIL import Image
            image = Image.open(screenshot_path)

            prompt = (
                "Analyze this screenshot of a job application web page.\n"
                "Extract all visible form input fields, textareas, dropdowns, and submit buttons.\n"
                "Return a strict JSON array of objects with keys:\n"
                "- 'label': string (text label of the field)\n"
                "- 'field_type': string ('text', 'email', 'tel', 'file', 'textarea', 'select', 'checkbox', 'button')\n"
                "- 'placeholder': string (or empty)\n"
                "- 'required': boolean\n"
                "Return ONLY the raw JSON array without markdown formatting or codeblocks."
            )

            response = self.client.models.generate_content(
                model=self.model_name,
                contents=[prompt, image],
            )
            raw_text = (response.text or "").strip()
            if raw_text.startswith("```json"):
                raw_text = raw_text[7:]
            if raw_text.startswith("```"):
                raw_text = raw_text[3:]
            if raw_text.endswith("```"):
                raw_text = raw_text[:-3]

            data = json.loads(raw_text.strip())
            fields: List[FormField] = []
            for i, item in enumerate(data):
                label = item.get("label", f"Field_{i+1}")
                fields.append(
                    FormField(
                        element_id=f"vision_field_{i+1}",
                        field_type=item.get("field_type", "text"),
                        name=label.lower().replace(" ", "_"),
                        label=label,
                        placeholder=item.get("placeholder", ""),
                        required=bool(item.get("required", False)),
                        selector=f"text='{label}'",
                    )
                )
            print(f"[vision_agent] Vision AI detected {len(fields)} fields from screenshot.")
            return fields

        except Exception as e:
            print(f"[vision_agent] Vision analysis error: {e}")
            return []

    @staticmethod
    def merge_fields(dom_fields: List[FormField], vision_fields: List[FormField]) -> List[FormField]:
        """Merge DOM detected fields with Vision fallback fields, removing duplicates."""
        merged: List[FormField] = list(dom_fields)
        existing_labels = {
            (f.label or f.name or "").strip().lower()
            for f in dom_fields
            if (f.label or f.name)
        }

        for vf in vision_fields:
            vf_label = (vf.label or vf.name or "").strip().lower()
            if vf_label and vf_label not in existing_labels:
                merged.append(vf)
                existing_labels.add(vf_label)
                print(f"[vision_agent] Added missing field from Vision: '{vf.label}'")

        return merged

