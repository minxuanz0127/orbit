"""LLM client with built-in tracing.

Every call is logged to the `runs` table: the exact prompt, the context payload,
the raw model output, the parsed result and any validation errors. This is what
the Trace page shows and what the run-reconstruction analysis relies on.

Baseline behaviour (v0): one attempt, no retry. If the output is not valid JSON
or does not match the schema, the step fails and the error is logged.
"""
from __future__ import annotations

import json
import os
import time
import uuid
from typing import Type

from pydantic import BaseModel, ValidationError

from . import db

DEFAULT_MODEL = "gemini-3.8-flash"


def _secret(name: str) -> str | None:
    if os.environ.get(name):
        return os.environ[name]
    try:
        import streamlit as st  # only available when running the app
        return st.secrets.get(name)
    except Exception:
        return None


def model_name() -> str:
    return _secret("ORBIT_MODEL") or DEFAULT_MODEL


def mock_mode() -> bool:
    return os.environ.get("ORBIT_MOCK") == "1" or not _secret("GEMINI_API_KEY")


def new_run_id() -> str:
    return uuid.uuid4().hex[:8]


def build_prompt(instructions: str, payload: dict, schema: Type[BaseModel]) -> str:
    return (
        f"{instructions.strip()}\n\n"
        f"## Output format\nReturn ONLY a JSON object that matches this JSON Schema:\n"
        f"{json.dumps(schema.model_json_schema(), ensure_ascii=False)}\n\n"
        f"## Input\n{json.dumps(payload, ensure_ascii=False, indent=2)}"
    )


TRANSIENT_CODES = {429, 500, 503}   # rate limit / overloaded: worth waiting and retrying
MAX_ATTEMPTS = 3


def _call_gemini(system: str, prompt: str) -> tuple[str, str]:
    """Call the model. Returns (text, model_used_note).

    Infrastructure safeguard (not an AI-quality change): transient API errors such as
    503 "high demand" are retried with backoff, then an optional fallback model is tried.
    Malformed or invalid JSON is NOT retried in v0 — that is left visible on purpose.
    """
    from google import genai
    from google.genai import errors, types

    client = genai.Client(api_key=_secret("GEMINI_API_KEY"))
    config = types.GenerateContentConfig(
        system_instruction=system,
        response_mime_type="application/json",
        temperature=0.2,
    )
    models = [model_name()] + ([_secret("ORBIT_FALLBACK_MODEL")] if _secret("ORBIT_FALLBACK_MODEL") else [])
    last_err = None
    for model in models:
        for attempt in range(1, MAX_ATTEMPTS + 1):
            try:
                resp = client.models.generate_content(model=model, contents=prompt, config=config)
                note = model if (model == models[0] and attempt == 1) else f"{model} (attempt {attempt})"
                return resp.text or "", note
            except errors.APIError as e:
                last_err = e
                if getattr(e, "code", None) not in TRANSIENT_CODES:
                    raise
                if attempt < MAX_ATTEMPTS:
                    time.sleep(2 ** attempt)   # 2s, 4s
    raise last_err


def call(step: str, prompt_version: str, system: str, instructions: str, payload: dict,
         schema: Type[BaseModel], run_id: str | None = None) -> tuple[BaseModel | None, str, str | None]:
    """Run one LLM step. Returns (parsed_output | None, run_id, error | None)."""
    run_id = run_id or new_run_id()
    prompt = build_prompt(instructions, payload, schema)
    t0 = time.time()
    raw, parsed, error = "", None, None
    used_model = "mock" if mock_mode() else model_name()
    try:
        if mock_mode():
            from .mock import mock_response
            raw = json.dumps(mock_response(step, payload), ensure_ascii=False)
        else:
            raw, used_model = _call_gemini(system, prompt)
        parsed = schema.model_validate_json(raw)
    except ValidationError as e:
        error = f"Schema validation failed: {e}"
    except Exception as e:  # network, quota, bad JSON...
        error = f"{type(e).__name__}: {e}"
    latency = int((time.time() - t0) * 1000)
    db.log_run(
        run_id=run_id, step=step, prompt_version=prompt_version,
        model=used_model,
        input_context=json.dumps(payload, ensure_ascii=False),
        prompt=f"[SYSTEM]\n{system}\n\n[USER]\n{prompt}",
        raw_output=raw,
        parsed_output=parsed.model_dump_json() if parsed else None,
        validation_errors=error, latency_ms=latency,
    )
    return parsed, run_id, error
