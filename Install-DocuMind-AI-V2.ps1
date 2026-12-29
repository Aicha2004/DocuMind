$ErrorActionPreference = 'Stop'
if (-not (Test-Path '.\engine.py') -or -not (Test-Path '.\main.py')) { throw 'Run this script from the DocuMind project folder.' }
$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
Copy-Item .\engine.py ".\engine.py.v1-$stamp.bak"
Copy-Item .\main.py ".\main.py.v1-$stamp.bak"
@'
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
                        if Decimal(parsed) == Decimal(value):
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
            evidence = _evidence(text, candidate, key)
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
'@ | Set-Content -Path .\ai_engine.py -Encoding utf8
@'
"""AI V2 regression tests; no Ollama connection required."""
from unittest.mock import patch
from ai_engine import _evidence, extract_ai


def test_shortened_invoice_number_rejected():
    text = 'Invoice number: NS-2026-1042'
    assert _evidence(text, '1042', 'invoice_number') is None
    assert _evidence(text, 'NS-2026-1042', 'invoice_number') == text


def test_ai_unavailable_preserves_baseline():
    baseline = {'invoice_number': {'value': 'NS-2026-1042', 'evidence': 'Invoice number: NS-2026-1042', 'status': 'review'}}
    with patch('urllib.request.urlopen', side_effect=OSError('offline')):
        result, meta = extract_ai('Invoice number: NS-2026-1042', baseline)
    assert result == baseline
    assert meta['used'] is False
'@ | Set-Content -Path .\tests\test_ai_v2.py -Encoding utf8
@'
from pathlib import Path
p = Path('engine.py')
s = p.read_text(encoding='utf-8')
old = '    fields,warnings=extract_fields(text)\n    return {"pages":pages,"text":text,"fields":fields,"warnings":warnings}'
new = '''    fields,warnings=extract_fields(text)
    ai_meta={"used":False,"accepted":[],"rejected":[],"reason":"Disabled"}
    if os.getenv("DOCUMIND_AI", "0") == "1":
        from ai_engine import extract_ai
        fields,ai_meta=extract_ai(text,fields)
    return {"pages":pages,"text":text,"fields":fields,"warnings":warnings,"ai":ai_meta}'''
if old not in s:
    raise SystemExit('STOP: engine.py has a different process() structure; original remains unchanged.')
p.write_text(s.replace(old,new,1),encoding='utf-8')
print('AI V2 files installed. AI is OFF by default.')
'@ | python -
python -m py_compile .\engine.py .\ai_engine.py
if ($LASTEXITCODE -ne 0) { throw 'Compilation failed. Restore the backup.' }
python -m pytest -q
if ($LASTEXITCODE -ne 0) { throw 'Tests failed. Inspect before enabling AI.' }
Write-Host 'DONE: AI V2 installed, tests passed. Enable for this terminal with: $env:DOCUMIND_AI="1"' -ForegroundColor Green
