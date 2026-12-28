
"""Shared ATS contracts plus backward-compatible Milestone 3 interfaces."""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Iterator, List, Optional

import requests

STATUSES = ["Applied", "Shortlisted", "Interview scheduled", "Interview in progress", "Selected", "On hold", "Rejected"]


class ATSError(Exception):
    """Base ATS error."""


class ATSConfigError(ATSError):
    pass


class ATSAuthError(ATSError):
    pass


class ATSPermissionError(ATSError):
    pass


class ATSRateLimitError(ATSError):
    pass


class ATSConnectionError(ATSError):
    pass


@dataclass
class ConnectionStatus:
    ok: bool
    message: str
    latency_ms: int = 0
    detail: List[str] = field(default_factory=list)


@dataclass
class ExternalJob:
    external_id: str
    title: str
    status: str = "open"
    location: str = ""
    company: str = ""
    description: str = ""
    updated_at: str = ""


@dataclass
class ExternalCandidate:
    external_id: str
    first_name: str = ""
    last_name: str = ""
    email: str = ""
    phone: str = ""
    tags: List[str] = field(default_factory=list)
    updated_at: str = ""

    @property
    def full_name(self) -> str:
        return " ".join(p for p in (self.first_name, self.last_name) if p).strip()


@dataclass
class ExternalApplication:
    external_id: str
    candidate_external_id: str
    job_external_id: str
    stage: str = "applied"
    applied_at: str = ""
    updated_at: str = ""


class ATSProvider(ABC):
    name: str = ""
    label: str = ""

    @abstractmethod
    def check_connection(self) -> ConnectionStatus:
        ...

    @abstractmethod
    def iter_jobs(self) -> Iterator[ExternalJob]:
        ...

    @abstractmethod
    def iter_candidates(self, updated_after: Optional[str] = None) -> Iterator[ExternalCandidate]:
        ...

    @abstractmethod
    def iter_applications(self) -> Iterator[ExternalApplication]:
        ...


# ------------------------------------------------------------------
# Legacy Milestone 3 compatibility
# ------------------------------------------------------------------

@dataclass
class ATSCandidate:
    external_id: str
    name: str
    email: str = ""
    phone: str = ""
    job_role: str = ""
    status: str = "Applied"
    extra: dict = field(default_factory=dict)


class ATSClient:
    key: str = ""
    label: str = "ATS"
    env_vars: List[str] = []

    def configured(self) -> bool:
        import os
        return all(os.environ.get(name) for name in self.env_vars)

    def test_connection(self):
        if not self.configured():
            missing = [name for name in self.env_vars if not __import__("os").environ.get(name)]
            return False, f"Missing configuration: {', '.join(missing)}"
        try:
            self.get_candidates()
            return True, f"Connected to {self.label}."
        except ATSError as exc:
            return False, str(exc)
        except Exception as exc:
            return False, f"Connection failed ({type(exc).__name__})."

    def get_candidates(self) -> List[ATSCandidate]:
        raise NotImplementedError

    def update_status(self, external_id: str, status: str, note: str = "",
                      extra: Optional[dict] = None) -> bool:
        raise NotImplementedError


def http_json(method: str, url: str, **kwargs):
    """Legacy JSON HTTP helper used by the Milestone 3 connectors."""
    try:
        response = requests.request(method, url, timeout=30, **kwargs)
    except requests.RequestException as exc:
        raise ATSError(f"ATS connection failed: {type(exc).__name__}.") from None

    if response.status_code >= 400:
        if response.status_code in (401, 403):
            raise ATSError(f"ATS authentication or permission error (HTTP {response.status_code}).")
        raise ATSError(f"ATS request failed (HTTP {response.status_code}).")

    if not getattr(response, "content", b""):
        return {}

    try:
        return response.json()
    except (ValueError, AttributeError):
        return {}
