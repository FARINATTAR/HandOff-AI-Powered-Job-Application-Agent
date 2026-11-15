"""Test suite for Vision AI fallback and field deduplication."""

import os
from agents.dom_scanner import FormField
from agents.vision_agent import VisionAgent


def test_vision_field_merge_and_deduplication():
    # Simulated DOM fields
    dom_fields = [
        FormField(element_id="f1", field_type="text", name="first_name", label="First Name", selector="#first-name"),
        FormField(element_id="f2", field_type="email", name="email", label="Email Address", selector="#email"),
    ]

    # Simulated Vision fields (one duplicate, one newly discovered field)
    vision_fields = [
        FormField(element_id="v1", field_type="text", name="first_name", label="First Name", selector="text='First Name'"),
        FormField(element_id="v2", field_type="tel", name="phone_number", label="Phone Number", selector="text='Phone Number'"),
    ]

    merged = VisionAgent.merge_fields(dom_fields, vision_fields)

    # Count should be 3 (First Name deduped, Email retained, Phone Number added)
    assert len(merged) == 3, f"Expected 3 merged fields, got {len(merged)}"

    merged_labels = [f.label for f in merged]
    assert "First Name" in merged_labels
    assert "Email Address" in merged_labels
    assert "Phone Number" in merged_labels

    print("[test] Vision field deduplication and merge passed successfully.")


def test_vision_file_not_found():
    agent = VisionAgent()
    try:
        agent.analyze_screenshot("non_existent_image_123.png")
        assert False, "Should raise FileNotFoundError"
    except FileNotFoundError:
        print("[test] Non-existent image exception caught correctly.")


if __name__ == "__main__":
    test_vision_field_merge_and_deduplication()
    test_vision_file_not_found()

