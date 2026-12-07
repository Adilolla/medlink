"""Fail-closed validation for native AIP extraction output."""
from __future__ import annotations
import re
from typing import Any

def validate_extraction(payload: Any, transcript: str, catalog: set[str]) -> dict[str, Any]:
    if not isinstance(payload, dict) or not isinstance(payload.get("items"), list) or not isinstance(payload.get("ambiguities", []), list):
        raise ValueError("malformed extraction")
    seen: set[str] = set()
    for item in payload["items"]:
        if not isinstance(item, dict) or item.get("productId") not in catalog or not isinstance(item.get("quantity"), int) or item["quantity"] <= 0:
            raise ValueError("invalid extracted item")
        quote = item.get("evidenceQuote")
        if not isinstance(quote, str) or not quote.strip() or not re.sub(r"\s+", " ", quote).strip() in re.sub(r"\s+", " ", transcript):
            raise ValueError("evidence quote is not in transcript")
        if item["productId"] in seen: raise ValueError("duplicate extracted product")
        seen.add(item["productId"])
    if payload.get("ambiguities") or payload.get("status") != "DRAFT_REVIEW_REQUIRED":
        # Ambiguity is valid, but it must continue to require review.
        if payload.get("status") != "DRAFT_REVIEW_REQUIRED": raise ValueError("extraction is not reviewable")
    return payload
