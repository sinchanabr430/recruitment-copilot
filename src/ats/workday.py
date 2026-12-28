"""Workday connector (template).

Workday exposes candidate data through tenant-specific REST/SOAP services, so the exact URLs differ per customer.
This connector is therefore configurable:

    WORKDAY_BASE_URL          e.g. https://wd2-impl-services1.workday.com/ccx/api/recruiting/v1/YOUR_TENANT
    WORKDAY_TOKEN             OAuth bearer token
    WORKDAY_CANDIDATES_PATH   default /candidates
    WORKDAY_STATUS_PATH       default /candidates/{id}/status   (PUT {"status": "..."})

Expected list response: {"data": [{"id", "descriptor" or "name", "email", "phone", "jobTitle", "status"}]}.
Adjust parse_candidates() if your tenant returns a different shape. Not tested against a live tenant.
"""
from __future__ import annotations

import os
from typing import List, Optional

from src.ats import base
from src.ats.base import ATSCandidate, ATSClient


def parse_candidates(payload: dict) -> List[ATSCandidate]:
    rows = payload.get("data", []) if isinstance(payload, dict) else payload
    return [ATSCandidate(external_id=str(c["id"]), name=c.get("name") or c.get("descriptor", ""), email=c.get("email", ""),
                         phone=c.get("phone", ""), job_role=c.get("jobTitle", ""), status=c.get("status", "Applied"))
            for c in rows]


class WorkdayClient(ATSClient):
    key = "workday"
    label = "Workday (configurable)"
    env_vars = ["WORKDAY_BASE_URL", "WORKDAY_TOKEN"]

    def _headers(self):
        return {"Authorization": f"Bearer {os.environ.get('WORKDAY_TOKEN', '')}"}

    def _url(self, path: str) -> str:
        return os.environ["WORKDAY_BASE_URL"].rstrip("/") + path

    def get_candidates(self) -> List[ATSCandidate]:
        data = base.http_json("GET", self._url(os.environ.get("WORKDAY_CANDIDATES_PATH", "/candidates")),
                              headers=self._headers())
        return parse_candidates(data)

    def update_status(self, external_id: str, status: str, note: str = "", extra: Optional[dict] = None) -> bool:
        path = os.environ.get("WORKDAY_STATUS_PATH", "/candidates/{id}/status").replace("{id}", external_id)
        base.http_json("PUT", self._url(path), headers=self._headers(), json={"status": status, "note": note})
        return True
