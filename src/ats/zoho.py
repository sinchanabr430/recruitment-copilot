"""Zoho Recruit API v2 connector (https://www.zoho.com/recruit/developer-guide/apiv2/).

Environment: ZOHO_RECRUIT_TOKEN (OAuth access token), optional ZOHO_RECRUIT_DOMAIN (default https://recruit.zoho.com;
use https://recruit.zoho.in for the India data centre).  ZOHO_STATUS_SELECTED / _REJECTED / _HOLD let you map our
statuses to the Candidate Status picklist values used in your account.
Not tested against a live account; the request shapes follow Zoho's public documentation.
"""
from __future__ import annotations

import os
from typing import List, Optional

from src.ats import base
from src.ats.base import ATSCandidate, ATSClient


def _domain() -> str:
    return os.environ.get("ZOHO_RECRUIT_DOMAIN", "https://recruit.zoho.com").rstrip("/")


def parse_candidates(payload: list) -> List[ATSCandidate]:
    out = []
    for c in payload:
        name = c.get("Full_Name") or f"{c.get('First_Name', '') or ''} {c.get('Last_Name', '') or ''}".strip()
        out.append(ATSCandidate(
            external_id=str(c["id"]), name=name, email=c.get("Email") or "", phone=c.get("Mobile") or c.get("Phone") or "",
            job_role=c.get("Current_Job_Title") or "", status=c.get("Candidate_Status") or "Applied"))
    return out


class ZohoClient(ATSClient):
    key = "zoho"
    label = "Zoho Recruit"
    env_vars = ["ZOHO_RECRUIT_TOKEN"]

    def _headers(self):
        return {"Authorization": f"Zoho-oauthtoken {os.environ.get('ZOHO_RECRUIT_TOKEN', '')}"}

    def get_candidates(self) -> List[ATSCandidate]:
        out: List[ATSCandidate] = []
        for page in range(1, 6):
            data = base.http_json("GET", f"{_domain()}/recruit/v2/Candidates", headers=self._headers(),
                                  params={"page": page, "per_page": 200})
            rows = data.get("data", []) if isinstance(data, dict) else []
            out += parse_candidates(rows)
            if not (data.get("info", {}) if isinstance(data, dict) else {}).get("more_records"):
                break
        return out

    def update_status(self, external_id: str, status: str, note: str = "", extra: Optional[dict] = None) -> bool:
        mapping = {"Selected": os.environ.get("ZOHO_STATUS_SELECTED", "Qualified"),
                   "Rejected": os.environ.get("ZOHO_STATUS_REJECTED", "Rejected"),
                   "On hold": os.environ.get("ZOHO_STATUS_HOLD", "On-Hold")}
        value = mapping.get(status, status)
        base.http_json("PUT", f"{_domain()}/recruit/v2/Candidates/{external_id}", headers=self._headers(),
                       json={"data": [{"Candidate_Status": value}]})
        return True
