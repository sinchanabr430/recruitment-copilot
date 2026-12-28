"""Lever API v1 connector (https://hire.lever.co/developer/documentation). Candidates are called "opportunities".

Environment: LEVER_API_KEY, optional LEVER_USER_ID (sent as perform_as for write calls).
Not tested against a live account; the request shapes follow Lever's public documentation.
"""
from __future__ import annotations

import os
from typing import List, Optional

from src.ats import base
from src.ats.base import ATSCandidate, ATSClient

BASE_URL = os.environ.get("LEVER_BASE_URL", "https://api.lever.co/v1")


def parse_opportunities(payload: list) -> List[ATSCandidate]:
    out = []
    for o in payload:
        stage = o.get("stage")
        stage_name = stage.get("text", "") if isinstance(stage, dict) else ""
        status = "Rejected" if o.get("archived") else (stage_name or "Applied")
        phones = o.get("phones") or [{}]
        out.append(ATSCandidate(
            external_id=str(o["id"]), name=o.get("name", ""), email=(o.get("emails") or [""])[0],
            phone=phones[0].get("value", "") if isinstance(phones[0], dict) else str(phones[0]),
            job_role=o.get("headline", "") or "", status=status))
    return out


class LeverClient(ATSClient):
    key = "lever"
    label = "Lever"
    env_vars = ["LEVER_API_KEY"]

    def _auth(self):
        return (os.environ.get("LEVER_API_KEY", ""), "")

    def get_candidates(self) -> List[ATSCandidate]:
        out: List[ATSCandidate] = []
        offset = None
        for _ in range(5):
            params = {"limit": 100, "expand": "stage"}
            if offset:
                params["offset"] = offset
            data = base.http_json("GET", f"{BASE_URL}/opportunities", auth=self._auth(), params=params)
            out += parse_opportunities(data.get("data", []))
            if not data.get("hasNext"):
                break
            offset = data.get("next")
        return out

    def update_status(self, external_id: str, status: str, note: str = "", extra: Optional[dict] = None) -> bool:
        params = {}
        if os.environ.get("LEVER_USER_ID"):
            params["perform_as"] = os.environ["LEVER_USER_ID"]
        text = note or f"AI interview result: {status}"
        base.http_json("POST", f"{BASE_URL}/opportunities/{external_id}/notes", auth=self._auth(), params=params,
                       json={"value": text})
        return True
