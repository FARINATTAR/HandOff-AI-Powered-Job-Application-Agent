"""Test suite for browser agent navigation and screenshot capture."""

import os
from agents.browser_agent import BrowserAgent


def test_browser_agent_lifecycle():
    """Verify browser agent can start, navigate, take screenshot, and close."""
    agent = BrowserAgent(headless=True)
    screenshot_file = "test_screenshot_output.png"

    try:
        agent.start()
        # Test with a lightweight inline data URL to avoid external network reliance
        test_url = "data:text/html,<html><head><title>Test HandOff Form</title></head><body><h1>Ready</h1></body></html>"
        title = agent.navigate(test_url)

        assert title == "Test HandOff Form", f"Expected 'Test HandOff Form', got '{title}'"

        output_path = agent.capture_screenshot(screenshot_file)
        assert os.path.exists(output_path), "Screenshot file was not created"
        assert os.path.getsize(output_path) > 0, "Screenshot file is empty"
        print("[test] Browser lifecycle test passed successfully.")
    finally:
        agent.close()
        if os.path.exists(screenshot_file):
            os.remove(screenshot_file)


if __name__ == "__main__":
    test_browser_agent_lifecycle()

