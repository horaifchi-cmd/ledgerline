"""Wire contract for the model narrative.

The model may only add prose. Every factual paragraph names evidence rows that
already exist in the frozen bundle, and the schema deliberately has no field for
prices, targets, probabilities, or recommendations.
"""

from __future__ import annotations

from typing import Any

NARRATIVE_SCHEMA_VERSION = "1.0"
NARRATIVE_PROMPT_VERSION = "m5-narrative-1.3"

PARAGRAPH_KINDS = (
    "summary",
    "trend",
    "regime",
    "structure",
    "levels",
    "momentum",
    "volatility",
    "volume",
    "multi_timeframe",
    "scenarios",
    "risk_notes",
    "uncertainty",
)

EVIDENCE_ID_PATTERN = r"^[A-Za-z0-9][A-Za-z0-9_.:-]{0,63}$"

_evidence_ids = {
    "type": "array",
    "minItems": 1,
    "maxItems": 6,
    "uniqueItems": True,
    "items": {"type": "string", "pattern": EVIDENCE_ID_PATTERN},
}

_paragraph = {
    "type": "object",
    "additionalProperties": False,
    "required": ["kind", "text", "evidenceIds"],
    "properties": {
        "kind": {"type": "string", "enum": list(PARAGRAPH_KINDS)},
        "text": {"type": "string", "minLength": 20, "maxLength": 1200},
        "evidenceIds": _evidence_ids,
    },
}

NARRATIVE_JSON_SCHEMA: dict[str, Any] = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "title": "LedgerlineAnalysisNarrative",
    "type": "object",
    "additionalProperties": False,
    "required": ["schemaVersion", "headline", "paragraphs"],
    "properties": {
        "schemaVersion": {"const": NARRATIVE_SCHEMA_VERSION},
        "headline": {
            "type": "object",
            "additionalProperties": False,
            "required": ["text", "evidenceIds"],
            "properties": {
                "text": {"type": "string", "minLength": 8, "maxLength": 160},
                "evidenceIds": _evidence_ids,
            },
        },
        "paragraphs": {
            "type": "array",
            "minItems": 4,
            "maxItems": 8,
            "items": _paragraph,
        },
    },
}

def completion_schema() -> dict[str, Any]:
    """Schema sent to a structured-output provider (without the meta key)."""

    return {key: value for key, value in NARRATIVE_JSON_SCHEMA.items() if key != "$schema"}


_UNSUPPORTED_BY_STRUCTURED_OUTPUTS = ("minLength", "maxLength", "maxItems", "uniqueItems", "pattern")


def structured_output_schema() -> dict[str, Any]:
    """Copy of the schema within Claude's structured-output JSON-schema limits.

    Only the request is relaxed. Every reply is still validated against the full
    NARRATIVE_JSON_SCHEMA above, so nothing the validator enforces is lost.
    """

    def relax(node: Any) -> Any:
        if isinstance(node, list):
            return [relax(item) for item in node]
        if not isinstance(node, dict):
            return node
        out = {
            key: relax(value)
            for key, value in node.items()
            if key not in _UNSUPPORTED_BY_STRUCTURED_OUTPUTS
        }
        if out.get("minItems", 0) > 1:
            out["minItems"] = 1
        if "const" in out:
            out.setdefault("type", "string")
        return out

    return relax(completion_schema())
