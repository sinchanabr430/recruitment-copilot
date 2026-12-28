"""HTTP client used by every ATS provider: timeouts, retries with exponential back-off, ``Retry-After`` support,
HTTPS-only (localhost allowed for tests) and no secret ever written to logs."""
from __future__ import annotations

import logging
import random
import time
from typing import Callable, Optional
from urllib.parse import urlparse

import requests

from src.ats.base import ATSConnectionError, ATSRateLimitError

logger = logging.getLogger("ats.http")
RETRY_STATUS = {429, 500, 502, 503, 504}
_LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}


class HttpClient:
    def __init__(self, timeout: int = 30, max_retries: int = 4, user_agent: str = "RecruitmentCopilot-ATS/1.0",
                 session: Optional[requests.Session] = None, sleep: Callable[[float], None] = time.sleep):
        self.timeout = timeout
        self.max_retries = max_retries
        self.session = session or requests.Session()
        self.session.headers.update({"User-Agent": user_agent, "Accept": "application/json"})
        self._sleep = sleep

    @staticmethod
    def check_url(url: str) -> None:
        parts = urlparse(url)
        if parts.scheme == "https":
            return
        if parts.scheme == "http" and (parts.hostname or "") in _LOCAL_HOSTS:
            return
        raise ATSConnectionError("Refusing to call a non-HTTPS ATS endpoint.")

    def _delay(self, attempt: int, resp: Optional[requests.Response]) -> float:
        if resp is not None:
            retry_after = resp.headers.get("Retry-After", "")
            if retry_after.isdigit():
                return min(float(retry_after), 60.0)
        return min(2 ** attempt, 30) + random.uniform(0, 0.5)

    def request(self, method: str, url: str, **kwargs) -> requests.Response:
        self.check_url(url)
        host = urlparse(url).netloc
        for attempt in range(self.max_retries + 1):
            try:
                resp = self.session.request(method, url, timeout=(10, self.timeout), **kwargs)
            except (requests.ConnectionError, requests.Timeout) as exc:
                if attempt >= self.max_retries:
                    raise ATSConnectionError(f"Could not reach {host}: {type(exc).__name__}.") from None
                logger.warning("ATS %s %s failed (%s); retry %d", method, host, type(exc).__name__, attempt + 1)
                self._sleep(self._delay(attempt, None))
                continue
            if resp.status_code in RETRY_STATUS and attempt < self.max_retries:
                logger.warning("ATS %s %s -> %s; retry %d", method, host, resp.status_code, attempt + 1)
                self._sleep(self._delay(attempt, resp))
                continue
            if resp.status_code == 429:
                raise ATSRateLimitError("The ATS is rate-limiting requests. Try again in a few minutes.")
            return resp
        raise ATSConnectionError("ATS request failed after retries.")      # pragma: no cover
