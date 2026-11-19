"""
LinkedIn Saved Posts Job Extractor Agent
Uses Playwright persistent context to scan saved posts, expand descriptions,
extract job links/emails using post_job_parser, and store them in data/linkedin_leads.json.
"""

import json
import logging
import os
import re
import time
from typing import Any, Dict, List, Optional
from bs4 import BeautifulSoup
from utils.post_job_parser import JobLead, parse_post

logger = logging.getLogger("linkedin_posts_agent")

LEADS_DATA_PATH = os.path.join("data", "linkedin_leads.json")
PROFILE_DIR = os.path.join("data", "linkedin_profile")


def load_leads(filepath: str = LEADS_DATA_PATH) -> List[Dict[str, Any]]:
    """Loads saved job leads from JSON file."""
    if not os.path.exists(filepath):
        return []
    try:
        with open(filepath, "r", encoding="utf-8") as f:
            data = json.load(f)
            return data if isinstance(data, list) else []
    except Exception as e:
        logger.error(f"Error loading leads from {filepath}: {e}")
        return []


def save_leads(leads: List[JobLead], filepath: str = LEADS_DATA_PATH) -> None:
    """Saves job leads to JSON file, merging with existing leads without duplicates."""
    os.makedirs(os.path.dirname(filepath), exist_ok=True)
    existing = load_leads(filepath)
    existing_map = {item.get("id"): item for item in existing}
    # Also index by post_url or text preview to avoid duplicate entries
    seen_texts = {item.get("post_text", "")[:100] for item in existing if item.get("post_text")}

    for lead in leads:
        lead_dict = lead.model_dump()
        text_preview = lead_dict.get("post_text", "")[:100]
        if lead.id not in existing_map and text_preview not in seen_texts:
            existing.append(lead_dict)
            seen_texts.add(text_preview)

    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(existing, f, indent=2, ensure_ascii=False)
    logger.info(f"Saved {len(existing)} total leads to {filepath}")


def clear_leads(filepath: str = LEADS_DATA_PATH) -> None:
    """Clears all stored leads."""
    if os.path.exists(filepath):
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump([], f)


def extract_leads_from_html(html_content: str) -> List[JobLead]:
    """
    Parses HTML content from LinkedIn saved posts or feed updates and extracts JobLead items.
    Works for offline tests and DOM parsing.
    """
    soup = BeautifulSoup(html_content, "html.parser")
    leads = []

    # Update card selectors commonly used by LinkedIn
    card_selectors = [
        "div[data-view-name='feed-full-update']",
        "li.reusable-search__result-container",
        "div.feed-shared-update-v2",
        "div.entity-result__item",
        "article",
    ]

    cards = []
    for sel in card_selectors:
        found = soup.select(sel)
        if found:
            cards.extend(found)

    # If no structural card matched, treat the whole page as a single container
    if not cards:
        cards = [soup]

    for card in cards:
        # Extract author
        author = "LinkedIn User"
        author_el = (
            card.select_one(".update-components-actor__name")
            or card.select_one(".feed-shared-actor__name")
            or card.select_one(".entity-result__title-text a")
            or card.select_one("span[dir='ltr'] span[aria-hidden='true']")
        )
        if author_el:
            author = author_el.get_text(strip=True)

        # Extract headline
        headline = None
        headline_el = (
            card.select_one(".update-components-actor__description")
            or card.select_one(".feed-shared-actor__description")
            or card.select_one(".entity-result__primary-subtitle")
        )
        if headline_el:
            headline = headline_el.get_text(strip=True)

        # Extract post URL
        post_url = None
        link_el = (
            card.select_one("a[data-control-name='post_url']")
            or card.select_one("a[href*='/feed/update/']")
            or card.select_one("a.app-aware-link[href*='activity']")
        )
        if link_el and link_el.get("href"):
            href = link_el["href"].split("?")[0]
            if href.startswith("/"):
                href = f"https://www.linkedin.com{href}"
            post_url = href

        # Extract post text
        text_el = (
            card.select_one(".feed-shared-update-v2__description")
            or card.select_one(".feed-shared-text")
            or card.select_one(".update-components-text")
            or card.select_one(".entity-result__content")
            or card.select_one("div[data-view-name='feed-full-update'] div")
        )

        post_text = text_el.get_text(separator="\n", strip=True) if text_el else card.get_text(separator="\n", strip=True)

        # Clean "see more" and other boilerplate from text
        post_text = re.sub(r"\bsee more\b", "", post_text, flags=re.IGNORECASE).strip()

        # Only process if post has substantive text (> 30 characters)
        if len(post_text) > 30:
            lead = parse_post(
                post_text=post_text,
                author=author,
                author_headline=headline,
                post_url=post_url,
            )
            # Only keep leads that have an application link, form, or email
            if lead.application_links or lead.emails or lead.lead_type != "unknown":
                leads.append(lead)

    return leads


class LinkedInPostsAgent:
    """
    Automates browsing LinkedIn Saved Posts with session persistence.
    """

    def __init__(
        self,
        user_data_dir: str = PROFILE_DIR,
        headless: bool = False,
    ):
        self.user_data_dir = os.path.abspath(user_data_dir)
        self.headless = headless
        self.context = None
        self.playwright = None

    def start_context(self):
        """Initializes persistent browser context."""
        from playwright.sync_api import sync_playwright

        os.makedirs(self.user_data_dir, exist_ok=True)
        self.playwright = sync_playwright().start()
        self.context = self.playwright.chromium.launch_persistent_context(
            user_data_dir=self.user_data_dir,
            headless=self.headless,
            viewport={"width": 1280, "height": 800},
            args=[
                "--disable-blink-features=AutomationControlled",
                "--no-sandbox",
            ],
        )

    def close(self):
        """Closes browser context and playwright."""
        if self.context:
            try:
                self.context.close()
            except Exception:
                pass
            self.context = None
        if self.playwright:
            try:
                self.playwright.stop()
            except Exception:
                pass
            self.playwright = None

    def scan_saved_posts(self, limit: int = 15) -> Dict[str, Any]:
        """
        Navigates to saved posts, checks login status, scrolls, expands "...see more",
        and extracts job leads.
        """
        try:
            self.start_context()
            page = self.context.pages[0] if self.context.pages else self.context.new_page()

            saved_url = "https://www.linkedin.com/my-items/saved-posts/"
            logger.info(f"Navigating to {saved_url}...")
            page.goto(saved_url, wait_until="domcontentloaded", timeout=45000)
            time.sleep(3)

            # Check if login is required
            current_url = page.url.lower()
            if "login" in current_url or "checkpoint" in current_url or "uas" in current_url:
                logger.warning("LinkedIn requires user login.")
                return {
                    "status": "needs_login",
                    "message": "LinkedIn authentication required. Please log into LinkedIn in the opened browser window and retry scanning.",
                    "leads": [],
                    "total": 0,
                }

            # Human-like scrolling and expanding "...see more"
            logger.info(f"Scanning saved posts up to limit={limit}...")
            scroll_count = 0
            max_scrolls = max(2, limit // 3)

            while scroll_count < max_scrolls:
                # Click any visible "...see more" buttons to expand post texts
                try:
                    see_more_buttons = page.query_selector_all("button:has-text('see more'), button:has-text('…more')")
                    for btn in see_more_buttons:
                        try:
                            if btn.is_visible():
                                btn.click(timeout=1000)
                                time.sleep(0.3)
                        except Exception:
                            pass
                except Exception:
                    pass

                # Scroll down smoothly
                page.mouse.wheel(0, 800)
                time.sleep(2)
                scroll_count += 1

            # Extract rendered HTML
            content = page.content()
            leads = extract_leads_from_html(content)
            leads = leads[:limit]

            # Save extracted leads
            save_leads(leads)

            return {
                "status": "success",
                "message": f"Successfully extracted {len(leads)} job leads from LinkedIn saved posts.",
                "leads": [lead.model_dump() for lead in leads],
                "total": len(leads),
            }

        except Exception as e:
            logger.error(f"Error scanning LinkedIn saved posts: {e}", exc_info=True)
            return {
                "status": "error",
                "message": str(e),
                "leads": [],
                "total": 0,
            }
        finally:
            self.close()
