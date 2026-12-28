"""Demo ATS: a local sandbox that behaves like a real ATS, so the integration can be shown without credentials."""
from __future__ import annotations

import json
from pathlib import Path
from typing import List, Optional

from src.config import DATA_DIR
from src.ats.base import ATSCandidate, ATSClient, ATSError

_SEED = [
    ("D-1001", "Kavya Nair", "kavya.nair@example.com", "+91 98450 11001", "Machine Learning Engineer", "Interview scheduled"),
    ("D-1002", "Arjun Mehta", "arjun.mehta@example.com", "+91 99001 22002", "Full Stack Developer", "Shortlisted"),
    ("D-1003", "Sneha Patil", "sneha.patil@example.com", "+91 97411 33003", "Data Analyst", "Interview scheduled"),
    ("D-1004", "Vikram Singh", "vikram.singh@example.com", "+91 98860 44004", "DevOps Engineer", "Interview in progress"),
    ("D-1005", "Rohan Desai", "rohan.desai@example.com", "+91 90360 55005", "Data Scientist", "Applied"),
    ("D-1006", "Meera Iyer", "meera.iyer@example.com", "+91 98800 66006", "Frontend Developer", "Applied"),
    ("D-1007", "Imran Khan", "imran.khan@example.com", "+91 95350 77007", "DevOps Engineer", "Applied"),
    ("D-1008", "Lakshmi Gowda", "lakshmi.gowda@example.com", "+91 94480 88008", "Java Backend Developer", "Applied"),
    ("D-1009", "Deepak Kumar", "deepak.kumar@example.com", "+91 91080 99009", "Data Analyst", "Applied"),
]


class DemoATS(ATSClient):
    key = "demo"
    label = "Demo ATS (local sandbox)"
    env_vars: List[str] = []

    def __init__(self, path: Optional[Path] = None):
        self.path = Path(path or DATA_DIR / "demo_ats.json")

    def _load(self) -> list:
        if not self.path.exists():
            data = [dict(id=i, name=n, email=e, phone=p, job_role=r, status=s, notes=[]) for i, n, e, p, r, s in _SEED]
            self._save(data)
            return data
        return json.loads(self.path.read_text(encoding="utf-8"))

    def _save(self, data: list) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(data, indent=2), encoding="utf-8")

    def configured(self) -> bool:
        return True

    def get_candidates(self) -> List[ATSCandidate]:
        return [ATSCandidate(c["id"], c["name"], c["email"], c["phone"], c["job_role"], c["status"]) for c in self._load()]

    def update_status(self, external_id: str, status: str, note: str = "", extra: Optional[dict] = None) -> bool:
        data = self._load()
        for c in data:
            if c["id"] == external_id:
                c["status"] = status
                if note:
                    c["notes"].append(note)
                self._save(data)
                return True
        raise ATSError(f"Candidate {external_id} not found in the demo ATS.")
