"""LLM configuration (Milestone 3).

The interview engine works in two modes:

* OFFLINE (default)  - built-in question bank and rule-based answer evaluation. No account, no internet.
* LLM                - Azure OpenAI (or OpenAI) writes the questions and grades the answers.

Secrets are read from environment variables or from a ``.env`` file in the project root. Never put keys in code.

    AZURE_OPENAI_API_KEY=...
    AZURE_OPENAI_ENDPOINT=https://YOUR-RESOURCE.openai.azure.com
    AZURE_OPENAI_DEPLOYMENT=gpt-4o          # the deployment name you created in Azure
    AZURE_OPENAI_API_VERSION=2024-02-01     # optional
    # or, for plain OpenAI:
    OPENAI_API_KEY=...   OPENAI_MODEL=gpt-4o-mini
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Optional

from src.config import BASE_DIR


def load_env(path: Optional[Path] = None) -> None:
    """Tiny .env reader (KEY=VALUE per line). Existing environment variables always win."""
    path = path or BASE_DIR / ".env"
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


load_env()


def llm_provider() -> str:
    """'azure', 'openai' or 'offline'."""
    if os.environ.get("AZURE_OPENAI_API_KEY") and os.environ.get("AZURE_OPENAI_ENDPOINT"):
        return "azure"
    if os.environ.get("OPENAI_API_KEY"):
        return "openai"
    return "offline"


def llm_available() -> bool:
    return llm_provider() != "offline"


def mode_label() -> str:
    return {"azure": "Azure OpenAI", "openai": "OpenAI", "offline": "Built-in offline engine"}[llm_provider()]


def chat(prompt: str, system: str = "You are an expert technical interviewer.", temperature: float = 0.4) -> str:
    """One chat completion. Raises RuntimeError when no provider is configured or the call fails."""
    provider = llm_provider()
    if provider == "offline":
        raise RuntimeError("No LLM configured")
    try:
        if provider == "azure":
            from openai import AzureOpenAI                       # pip install openai
            client = AzureOpenAI(api_key=os.environ["AZURE_OPENAI_API_KEY"],
                                 api_version=os.environ.get("AZURE_OPENAI_API_VERSION", "2024-02-01"),
                                 azure_endpoint=os.environ["AZURE_OPENAI_ENDPOINT"])
            model = os.environ.get("AZURE_OPENAI_DEPLOYMENT", "gpt-4o")
        else:
            from openai import OpenAI
            client = OpenAI(api_key=os.environ["OPENAI_API_KEY"])
            model = os.environ.get("OPENAI_MODEL", "gpt-4o-mini")
        resp = client.chat.completions.create(
            model=model, temperature=temperature,
            messages=[{"role": "system", "content": system}, {"role": "user", "content": prompt}])
        return resp.choices[0].message.content or ""
    except Exception as exc:                                     # network, auth, missing package ...
        raise RuntimeError(f"LLM call failed: {exc}") from exc
