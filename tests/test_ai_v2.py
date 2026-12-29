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


def test_amount_with_currency_evidence():
    assert _evidence('Subtotal: 4000.00 MAD', '4000.00', 'subtotal') == 'Subtotal: 4000.00 MAD'

def test_ai_amounts_with_currency():
    import json
    from unittest.mock import MagicMock

    text = (
        "Subtotal: 4000.00 MAD\n"
        "Tax: 800.00 MAD\n"
        "Total: 4800.00 MAD"
    )

    baseline = {
        key: {"value": "", "evidence": "", "status": "missing"}
        for key in ("subtotal", "tax", "total")
    }

    response = MagicMock()
    response.read.return_value = json.dumps({
        "response": json.dumps({
            "subtotal": "4000.00 MAD",
            "tax": "800.00 MAD",
            "total": "4800.00 MAD"
        })
    }).encode("utf-8")

    with patch("urllib.request.urlopen") as mock_urlopen:
        mock_urlopen.return_value.__enter__.return_value = response
        fields, meta = extract_ai(text, baseline)

    assert fields["subtotal"]["value"] == "4000.00"
    assert fields["tax"]["value"] == "800.00"
    assert fields["total"]["value"] == "4800.00"
    assert meta["rejected"] == []
