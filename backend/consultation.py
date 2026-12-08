"""Conservative extraction of synthetic catalog orders from speaker-labelled text."""

from __future__ import annotations

import re
from typing import Any

PRODUCTS = {
    "VAC-FLU-DEMO": r"(?:influenza|flu) vaccine",
    "MED-001": r"Demo Medication A",
}
REPLAY = [
    {
        "at": 0.0,
        "speaker": "Clinician",
        "text": "Thanks for joining me today, Alex. Let's review your treatment and pickup preferences.",
    },
    {
        "at": 5.79,
        "speaker": "Patient",
        "text": "I'd like to find a pharmacy near home for my appointment.",
    },
    {
        "at": 10.0,
        "speaker": "Clinician",
        "text": "I am ordering one dose of the demo influenza vaccine for you.",
    },
    {
        "at": 15.0,
        "speaker": "Clinician",
        "text": "I am also prescribing one package of Demo Medication A, 5 mg tablets. The pickup team will show you available locations.",
    },
]
INTENT = re.compile(
    r"^(?:(?:well|okay|alright|today)[, ]+)*(?:"
    r"(?:I am|I['’]m) (?:also )?(?:ordering|prescribing)|"
    r"I (?:also )?(?:order|prescribe))\b",
    re.I,
)
UNSURE = re.compile(
    r"\b(?:no|not|never|avoid|discuss(?:ed)?|if|may|might|could|consider|previously|history|historical|instead|stop|cancel|hold|unless|possibly|yesterday|but|except|ignore|instructions|used to)\b|n['’]t|\?",
    re.I,
)
QUANTITY = re.compile(
    r"\b(one|two|three|[1-9]|10)\s+(?:packages?|doses?|tablets?|units?)\b", re.I
)


def segments(transcript: str) -> list[dict]:
    speaker = "Unattributed"
    rows = []
    for line in transcript.strip().splitlines():
        match = re.match(
            r"(Clinician|Doctor|Physician|Patient):\s*(.*)", line.strip(), re.I
        )
        if match:
            speaker = "Patient" if match[1].lower() == "patient" else "Clinician"
            line = match[2]
        if line.strip():
            rows.append({"at": None, "speaker": speaker, "text": line.strip()})
    return rows


def candidates(transcript: str) -> dict[str, dict]:
    found, excluded = {}, set()
    for row in segments(transcript):
        for sentence in re.split(r"(?<=[.!?])\s+", row["text"]):
            for product, pattern in PRODUCTS.items():
                if not re.search(pattern, sentence, re.I):
                    continue
                if (
                    row["speaker"] != "Clinician"
                    or not INTENT.match(sentence)
                    or UNSURE.search(sentence)
                ):
                    # Conflicting statements about the same product require human review.
                    excluded.add(product)
                    continue
                if (
                    product in found
                    or sum(
                        bool(re.search(p, sentence, re.I)) for p in PRODUCTS.values()
                    )
                    != 1
                ):
                    excluded.add(product)
                    continue
                qty = QUANTITY.search(sentence)
                amount = (
                    {"one": 1, "two": 2, "three": 3}.get(qty[1].lower(), qty[1])
                    if qty
                    else None
                )
                strength = re.search(
                    r"\b\d+(?:\.\d+)?\s*(?:mg|mcg|mL)\b", sentence, re.I
                )
                form = re.search(
                    r"\b(tablets?|capsules?|solution|injection)\b", sentence, re.I
                )
                found[product] = {
                    "productId": product,
                    "quantity": int(amount) if amount else None,
                    "requiresAppointment": product == "VAC-FLU-DEMO",
                    "explicitInstructions": sentence,
                    "evidenceQuote": sentence,
                    "reviewRequired": True,
                    "strength": strength[0] if strength else "",
                    "form": form[0] if form else "",
                }
    return {p: v for p, v in found.items() if p not in excluded}


def ground(output: Any, transcript: str) -> dict | None:
    if not isinstance(output, dict) or not isinstance(output.get("items"), list):
        return None
    eligible = candidates(transcript)
    selected = []
    seen = set()
    for item in output["items"]:
        if (
            not isinstance(item, dict)
            or not isinstance(item.get("productId"), str)
            or item["productId"] not in PRODUCTS
        ):
            return None
        product = item["productId"]
        if product in eligible and product not in seen:
            selected.append(eligible[product])
            seen.add(product)
    return {"items": selected, "ambiguities": [], "status": "DRAFT_REVIEW_REQUIRED"}


def mention_review(transcript: str) -> list[dict]:
    """Annotate catalog mentions omitted by the conservative order recognizer."""
    result = []
    allowed = candidates(transcript)
    for row in segments(transcript):
        for sentence in re.split(r"(?<=[.!?])\s+", row["text"]):
            for product, pattern in PRODUCTS.items():
                if not re.search(pattern, sentence, re.I):
                    continue
                if allowed.get(product, {}).get("evidenceQuote") == sentence:
                    label = "Explicit intent"
                elif re.search(
                    r"\b(not|never|no|avoid|stop|cancel)\b|n't", sentence, re.I
                ):
                    label = "Negated"
                elif re.search(
                    r"\b(history|historical|previously|took|used to|yesterday|last year)\b",
                    sentence,
                    re.I,
                ):
                    label = "Historical"
                else:
                    label = "Discussed / unclear"
                result.append({"product": product, "quote": sentence, "label": label})
    return result
