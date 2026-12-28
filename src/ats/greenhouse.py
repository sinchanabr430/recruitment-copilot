"""Greenhouse Harvest **v3** provider (OAuth 2.0 client-credentials).

Harvest v1/v2 (API-key Basic auth) was retired by Greenhouse on 31 Aug 2026, so only v3 is supported.
Create a *Harvest V3 (OAuth)* credential in Greenhouse -> Dev Center -> API Credential Management and grant it
the read scopes  harvest:jobs:list  harvest:candidates:list  harvest:applications:list.
"""
from __future__ import annotations

import re
import time
from typing import Dict, Iterator, List, Optional
from urllib.parse import urlparse

from src.ats.base import (ATSAuthError, ATSConfigError, ATSConnectionError, ATSError, ATSPermissionError, ATSProvider,
                          ConnectionStatus, ExternalApplication, ExternalCandidate, ExternalJob)
from src.ats.http import HttpClient

_NEXT = re.compile(r'<([^>]+)>\s*;\s*rel="?next"?', re.I)
PAGE_SIZE = 200
REQUIRED_SCOPES = ["harvest:jobs:list", "harvest:candidates:list", "harvest:applications:list"]


def _first(items, *keys) -> str:
    """First non-empty value from a list of strings or {'value': ...} dicts."""
    for it in items or []:
        value = it if isinstance(it, str) else next((it.get(k) for k in ("value", "email", "number") if it.get(k)), "")
        if value:
            return str(value).strip()
    return ""


def _stage_from(app: dict) -> str:
    status = str(app.get("status") or "").lower()
    if status == "rejected":
        return "rejected"
    if status == "hired":
        return "hired"
    stage = app.get("current_stage") or app.get("stage") or {}
    name = (stage.get("name") if isinstance(stage, dict) else str(stage or "")).lower()
    if "offer" in name:
        return "offer"
    if "interview" in name or "onsite" in name:
        return "interview"
    if "screen" in name or "review" in name:
        return "screening"
    return "applied"


class GreenhouseProvider(ATSProvider):
    name = "greenhouse"
    label = "Greenhouse (Harvest v3)"

    def __init__(self, client_id: str, client_secret: str, *, api_base: str = "https://harvest.greenhouse.io",
                 token_url: str = "https://auth.greenhouse.io/token", user_id: str = "",
                 http: Optional[HttpClient] = None, max_pages: int = 200):
        if not client_id or not client_secret:
            raise ATSConfigError("Set GREENHOUSE_CLIENT_ID and GREENHOUSE_CLIENT_SECRET (Harvest V3 OAuth credential).")
        self._id, self._secret, self._sub = client_id, client_secret, user_id
        self.api_base = api_base.rstrip("/")
        self.token_url = token_url
        self.http = http or HttpClient()
        self.max_pages = max_pages
        self._token: Optional[str] = None
        self._token_expiry = 0.0

    # ------------------------------------------------------------------ auth
    def _get_token(self, force: bool = False) -> str:
        if self._token and not force and time.time() < self._token_expiry - 60:
            return self._token
        data = {"grant_type": "client_credentials"}
        if self._sub:
            data["sub"] = self._sub
        resp = self.http.request("POST", self.token_url, auth=(self._id, self._secret), data=data)
        if resp.status_code in (400, 401, 403):
            raise ATSAuthError("Greenhouse rejected the client ID / secret. Check the Harvest V3 (OAuth) credential.")
        if resp.status_code != 200:
            raise ATSConnectionError(f"Greenhouse token endpoint returned HTTP {resp.status_code}.")
        try:
            body = resp.json()
            self._token = body["access_token"]
            self._token_expiry = time.time() + float(body.get("expires_in", 3600))
        except (ValueError, KeyError):
            raise ATSConnectionError("Greenhouse token response was not understood.") from None
        return self._token

    def _api_get(self, url: str, params: Optional[dict] = None):
        host = urlparse(self.api_base).netloc
        if urlparse(url).netloc != host:                       # never send our bearer token to another host
            raise ATSConnectionError("Pagination link points to an unexpected host; stopped.")
        for attempt in (0, 1):
            resp = self.http.request("GET", url, params=params,
                                     headers={"Authorization": f"Bearer {self._get_token(force=attempt == 1)}"})
            if resp.status_code == 401 and attempt == 0:       # token expired / revoked -> refresh once
                continue
            break
        if resp.status_code == 401:
            raise ATSAuthError("Greenhouse rejected the access token.")
        if resp.status_code == 403:
            raise ATSPermissionError("The credential lacks a required scope. Needed: " + ", ".join(REQUIRED_SCOPES))
        if resp.status_code >= 400:
            raise ATSConnectionError(f"Greenhouse returned HTTP {resp.status_code} for {urlparse(url).path}.")
        return resp

    def _paginate(self, path: str, params: Optional[dict] = None) -> Iterator[dict]:
        url, query = f"{self.api_base}{path}", {"per_page": PAGE_SIZE, **(params or {})}
        for _ in range(self.max_pages):
            resp = self._api_get(url, query)
            try:
                body = resp.json()
            except ValueError:
                raise ATSConnectionError("Greenhouse returned a response that is not JSON.") from None
            rows = body if isinstance(body, list) else (body.get("data") or body.get("results") or [])
            yield from rows
            m = _NEXT.search(resp.headers.get("Link", ""))
            if not m or not rows:
                return
            url, query = m.group(1), None                      # the cursor link already carries every parameter
        raise ATSError(f"Stopped after {self.max_pages} pages (ATS_MAX_PAGES) - increase it for very large accounts.")

    # ------------------------------------------------------------------ provider API
    def check_connection(self) -> ConnectionStatus:
        started = time.time()
        detail: List[str] = []
        try:
            self._get_token(force=True)
            detail.append("OAuth token obtained")
            for label, path in (("jobs", "/v3/jobs"), ("candidates", "/v3/candidates"),
                                ("applications", "/v3/applications")):
                self._api_get(f"{self.api_base}{path}", {"per_page": 1})
                detail.append(f"read access to {label}")
        except ATSError as exc:
            return ConnectionStatus(False, str(exc), int((time.time() - started) * 1000), detail)
        return ConnectionStatus(True, "Connected to Greenhouse.", int((time.time() - started) * 1000), detail)

    def iter_jobs(self) -> Iterator[ExternalJob]:
        for j in self._paginate("/v3/jobs"):
            status = str(j.get("status") or "open").lower()
            offices = j.get("offices") or []
            depts = j.get("departments") or []
            loc = j.get("location")
            location = (loc.get("name") if isinstance(loc, dict) else loc) or \
                       (offices[0].get("name") if offices and isinstance(offices[0], dict) else "")
            yield ExternalJob(external_id=str(j["id"]), title=str(j.get("name") or j.get("title") or "Untitled job"),
                              status="open" if status == "open" else "closed", location=str(location or ""),
                              company=str(depts[0].get("name", "")) if depts and isinstance(depts[0], dict) else "",
                              description=str(j.get("description") or ""), updated_at=str(j.get("updated_at") or ""))

    def iter_candidates(self, updated_after: Optional[str] = None) -> Iterator[ExternalCandidate]:
        params: Dict[str, str] = {"updated_at[gte]": updated_after} if updated_after else {}
        for c in self._paginate("/v3/candidates", params):
            tags = [t if isinstance(t, str) else str(t.get("name", "")) for t in c.get("tags") or []]
            yield ExternalCandidate(
                external_id=str(c["id"]), first_name=str(c.get("first_name") or "").strip(),
                last_name=str(c.get("last_name") or "").strip(),
                email=_first(c.get("email_addresses")) or str(c.get("email") or ""),
                phone=_first(c.get("phone_numbers")), tags=[t for t in tags if t],
                updated_at=str(c.get("updated_at") or ""))

    def iter_applications(self) -> Iterator[ExternalApplication]:
        for a in self._paginate("/v3/applications"):
            job_id = a.get("job_id")
            if job_id is None:
                ids = a.get("job_ids") or [j.get("id") for j in a.get("jobs") or [] if isinstance(j, dict)]
                job_id = ids[0] if ids else None
            cand_id = a.get("candidate_id") or (a.get("candidate") or {}).get("id")
            if job_id is None or cand_id is None:              # jobless prospect applications are not imported
                continue
            yield ExternalApplication(external_id=str(a["id"]), candidate_external_id=str(cand_id),
                                      job_external_id=str(job_id), stage=_stage_from(a),
                                      applied_at=str(a.get("applied_at") or a.get("created_at") or ""),
                                      updated_at=str(a.get("updated_at") or ""))
"""Greenhouse Harvest API v1 connector (https://developers.greenhouse.io/harvest.html).

Environment: GREENHOUSE_API_KEY (Harvest API key), GREENHOUSE_USER_ID (needed for write calls, sent as On-Behalf-Of).
Not tested against a live account; the request shapes follow Greenhouse's public documentation.
"""


import os
from typing import List, Optional

from src.ats import base
from src.ats.base import ATSCandidate, ATSClient, ATSError

BASE_URL = os.environ.get("GREENHOUSE_BASE_URL", "https://harvest.greenhouse.io/v1")


def _status(app: dict) -> str:
    state = (app or {}).get("status", "active")
    if state == "rejected":
        return "Rejected"
    if state == "hired":
        return "Selected"
    stage = ((app or {}).get("current_stage") or {}).get("name", "")
    return {"Application Review": "Applied", "Phone Screen": "Shortlisted"}.get(stage, stage or "Applied")


def parse_candidates(payload: list) -> List[ATSCandidate]:
    out = []
    for c in payload:
        apps = c.get("applications") or []
        app = apps[0] if apps else {}
        jobs = app.get("jobs") or []
        out.append(ATSCandidate(
            external_id=str(c["id"]), name=f"{c.get('first_name', '')} {c.get('last_name', '')}".strip(),
            email=((c.get("email_addresses") or [{}])[0]).get("value", ""),
            phone=((c.get("phone_numbers") or [{}])[0]).get("value", ""),
            job_role=(jobs[0].get("name", "") if jobs else ""), status=_status(app),
            extra={"application_id": app.get("id")}))
    return out


class GreenhouseClient(ATSClient):
    key = "greenhouse"
    label = "Greenhouse"
    env_vars = ["GREENHOUSE_API_KEY"]

    def _auth(self):
        return (os.environ.get("GREENHOUSE_API_KEY", ""), "")        # API key as user name, empty password

    def get_candidates(self) -> List[ATSCandidate]:
        out: List[ATSCandidate] = []
        for page in range(1, 6):                                       # up to 500 candidates
            data = base.http_json("GET", f"{BASE_URL}/candidates", auth=self._auth(),
                                  params={"per_page": 100, "page": page})
            out += parse_candidates(data)
            if len(data) < 100:
                break
        return out

    def update_status(self, external_id: str, status: str, note: str = "", extra: Optional[dict] = None) -> bool:
        app_id = (extra or {}).get("application_id")
        user = os.environ.get("GREENHOUSE_USER_ID")
        if status not in ("Selected", "Rejected"):
            return True                                                 # nothing to change in Greenhouse for other states
        if not app_id:
            raise ATSError("This candidate has no application id in Greenhouse.")
        if not user:
            raise ATSError("Set GREENHOUSE_USER_ID: Greenhouse requires it for changes (On-Behalf-Of).")
        action = "advance" if status == "Selected" else "reject"
        base.http_json("POST", f"{BASE_URL}/applications/{app_id}/{action}", auth=self._auth(),
                       headers={"On-Behalf-Of": user}, json={})
        return True
