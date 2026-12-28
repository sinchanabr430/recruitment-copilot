
"""ATS registry supporting both the new provider API and Milestone 3 clients."""
from __future__ import annotations

from src import config
from src.ats.base import ATSConfigError, ATSProvider


def configured_name() -> str:
    return (config.ATS_PROVIDER or "").strip().lower()


def is_configured() -> bool:
    return (
        configured_name() == "greenhouse"
        and bool(config.GREENHOUSE_CLIENT_ID and config.GREENHOUSE_CLIENT_SECRET)
    )


def get_provider() -> ATSProvider:
    name = configured_name()
    if not name:
        raise ATSConfigError(
            "No ATS is configured. Set ATS_PROVIDER=greenhouse and the credentials (see .env.example)."
        )

    from src.ats.http import HttpClient

    http = HttpClient(
        timeout=config.ATS_HTTP_TIMEOUT,
        max_retries=config.ATS_MAX_RETRIES,
    )

    if name == "greenhouse":
        from src.ats.greenhouse import GreenhouseProvider

        return GreenhouseProvider(
            config.GREENHOUSE_CLIENT_ID,
            config.GREENHOUSE_CLIENT_SECRET,
            api_base=config.GREENHOUSE_API_BASE,
            token_url=config.GREENHOUSE_TOKEN_URL,
            user_id=config.GREENHOUSE_USER_ID,
            http=http,
            max_pages=config.ATS_MAX_PAGES,
        )

    raise ATSConfigError(f"Unsupported ATS_PROVIDER '{name}'. Supported: greenhouse.")


# Legacy Milestone 3 registry
def _legacy_providers():
    from src.ats.demo import DemoATS
    from src.ats.greenhouse import GreenhouseClient
    from src.ats.lever import LeverClient
    from src.ats.zoho import ZohoClient
    from src.ats.workday import WorkdayClient

    return {
        "demo": DemoATS,
        "greenhouse": GreenhouseClient,
        "lever": LeverClient,
        "zoho": ZohoClient,
        "workday": WorkdayClient,
    }


PROVIDERS = _legacy_providers()


def get_client(provider: str = "demo"):
    key = (provider or "demo").strip().lower()
    if key not in PROVIDERS:
        raise KeyError(key)
    return PROVIDERS[key]()


def provider_status():
    result = []
    for key, client_class in PROVIDERS.items():
        client = client_class()
        result.append({
            "key": key,
            "label": client.label,
            "configured": client.configured(),
        })
    return result
