"""Optional local Ollama extraction with evidence checks and regex fallback."""
import json
import os
import re
import urllib.error
import urllib.request
from decimal import Decimal

FIELDS = ("vendor", "invoice_number", "date", "subtotal", "tax", "total", "currency")
AMOUNTS = {"subtotal", "tax", "total"}


def _evidence(text, value, key):
    value = str(value or "").strip()
    if not value or len(value) > 160:
        return None
    if key in AMOUNTS:
        from engine import parse_money
        for line in text.splitlines():
            if not re.search(r"\b(?:subtotal|sub\s*total|tax|vat|tva|total|amount\s*due)\b", line, re.I):
                continue
            for token in re.findall(r"\d[\d,. ]*\d|\d", line):
                parsed = parse_money(token)
                if parsed is not None:
                    try:
                        if Decimal(parsed) == Decimal(str(value).replace(",", "").strip()):
                            return line.strip()
                    except ArithmeticError:
                        pass
        return None
    if key == "currency":
        return next((line.strip() for line in text.splitlines() if re.search(r"\b" + re.escape(value) + r"\b", line, re.I)), None)
    if key == "invoice_number":
        # Exact full token only: reject shortened IDs like 1042 from NS-2026-1042.
        return next((line.strip() for line in text.splitlines() if re.search(r"(?<![\w/.-])" + re.escape(value) + r"(?![\w/.-])", line, re.I)), None)
    return next((line.strip() for line in text.splitlines() if value.casefold() in line.casefold()), None)


def extract_ai(text, baseline, timeout=35):
    """Return baseline unchanged if Ollama fails; never replace nonempty baseline fields."""
    fields = {key: dict(value) for key, value in baseline.items()}
    meta = {"used": False, "accepted": [], "rejected": [], "reason": ""}
    if not text.strip():
        meta["reason"] = "No text available"
        return fields, meta
    prompt = (
        "Extract invoice data ONLY from the document below. Return one JSON object with keys "
        "vendor, invoice_number, date, subtotal, tax, total, currency. "
        "Use empty strings for missing data. Preserve invoice identifiers exactly, including prefixes and hyphens. "
        "Do not invent information. Return JSON only.\nDOCUMENT:\n" + text[:18000]
    )
    request = urllib.request.Request(
        os.getenv("OLLAMA_URL", "http://127.0.0.1:11434/api/generate"),
        data=json.dumps({"model": os.getenv("OLLAMA_MODEL", "qwen2.5:3b"), "prompt": prompt, "stream": False, "format": "json", "options": {"temperature": 0}}).encode(),
        headers={"Content-Type": "application/json"}, method="POST"
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            output = json.loads(response.read().decode("utf-8"))
        proposed = json.loads(output["response"])
        if not isinstance(proposed, dict):
            raise ValueError("Model response is not an object")
        meta["used"] = True
        for key in FIELDS:
            if fields.get(key, {}).get("value"):
                continue
            candidate = proposed.get(key, "")
            if not isinstance(candidate, (str, int, float)):
                continue
            candidate = str(candidate).strip()
            from engine import parse_money
            evidence = _evidence(text, parse_money(candidate) if key in AMOUNTS else candidate, key)
            if evidence:
                if key in AMOUNTS:
                    from engine import parse_money
                    candidate = parse_money(candidate)
                if candidate:
                    fields[key] = {"value": candidate, "evidence": evidence, "status": "review"}
                    meta["accepted"].append(key)
            elif candidate:
                meta["rejected"].append(key)
    except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
        meta["reason"] = type(exc).__name__
    return fields, meta
