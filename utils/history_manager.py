"""Application history and tracking module.

Persists completed, skipped, and failed job applications to a local JSON
store for auditing, tracking, and dashboard reporting.
"""

from datetime import datetime
import json
import os
from typing import Any, Dict, List, Optional
from urllib.parse import urlparse
from pydantic import BaseModel, Field


class ApplicationRecord(BaseModel):
    id: str = Field(description="Unique application identifier")
    timestamp: str = Field(description="ISO timestamp of application attempt")
    job_url: str = Field(description="Target job portal URL")
    company: str = Field(default="Unknown", description="Extracted company name")
    role: str = Field(default="Job Application", description="Role or page title")
    status: str = Field(description="Outcome status: submitted, skipped, failed")
    fields_filled_count: int = Field(default=0)
    ai_answers_count: int = Field(default=0)
    notes: Optional[str] = Field(default=None)


class HistoryManager:
    """Manages reading and writing application records to local storage."""

    def __init__(self, storage_path: str = "data/applications.json"):
        self.storage_path = storage_path
        self._ensure_storage()

    def _ensure_storage(self) -> None:
        """Create storage directory and file if not present."""
        dirname = os.path.dirname(self.storage_path)
        if dirname and not os.path.exists(dirname):
            os.makedirs(dirname, exist_ok=True)
        if not os.path.exists(self.storage_path):
            with open(self.storage_path, "w", encoding="utf-8") as f:
                json.dump([], f, indent=2)

    def _extract_company_from_url(self, url: str) -> str:
        """Fallback to derive company name from domain or path."""
        try:
            parsed = urlparse(url)
            path_parts = [p for p in parsed.path.split("/") if p]
            # Greenhouse often has /company-name/jobs/123
            if "greenhouse.io" in parsed.netloc and path_parts:
                return path_parts[0].replace("-", " ").title()
            # Lever often has jobs.lever.co/company-name/123
            if "lever.co" in parsed.netloc and path_parts:
                return path_parts[0].replace("-", " ").title()
            domain = parsed.netloc.replace("www.", "").split(".")[0]
            return domain.capitalize() if domain else "Unknown"
        except Exception:
            return "Unknown"

    def record(
        self,
        job_url: str,
        status: str,
        role: str = "Job Application",
        company: Optional[str] = None,
        fields_filled_count: int = 0,
        ai_answers_count: int = 0,
        notes: Optional[str] = None,
    ) -> ApplicationRecord:
        """Record a single application attempt."""
        if not company or company == "Unknown":
            company = self._extract_company_from_url(job_url)

        records = self.get_all()
        app_id = f"app_{len(records) + 1}_{datetime.utcnow().strftime('%Y%m%d%H%M%S')}"

        record = ApplicationRecord(
            id=app_id,
            timestamp=datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S UTC"),
            job_url=job_url,
            company=company,
            role=role,
            status=status,
            fields_filled_count=fields_filled_count,
            ai_answers_count=ai_answers_count,
            notes=notes,
        )

        records.insert(0, record.model_dump())
        with open(self.storage_path, "w", encoding="utf-8") as f:
            json.dump(records, f, indent=2)

        return record

    def get_all(self) -> List[Dict[str, Any]]:
        """Retrieve all recorded applications in reverse chronological order."""
        self._ensure_storage()
        try:
            with open(self.storage_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                return data if isinstance(data, list) else []
        except (json.JSONDecodeError, OSError):
            return []

    def clear(self) -> None:
        """Clear all stored application records."""
        with open(self.storage_path, "w", encoding="utf-8") as f:
            json.dump([], f, indent=2)
