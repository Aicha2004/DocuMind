# DocuMind — Intelligent Invoice Processing (v0.1)
**CodeByAisha | AI engineering portfolio project**

A local-first invoice processing prototype with real OCR (Tesseract LSTM), native PDF extraction, an editable seven-field extraction baseline, evidence, amount reconciliation, and JSON/CSV export. This is an initial MVP, not a trained invoice-understanding model or production service.

## Quick start (Windows PowerShell)
1. Install Python 3.11 or 3.12 and Tesseract OCR, including English and optional French language data. Verify: `python --version` and `tesseract --list-langs`. If Tesseract is installed at its standard Windows path, the application will also try that path.
2. Extract the ZIP; open PowerShell inside the enclosed `DocuMind` directory.
3. Run:
```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m uvicorn main:app --reload --host 127.0.0.1 --port 8000
```
4. Open http://127.0.0.1:8000 and click **Try sample invoice**. Then upload `samples/demo_invoice.png` to exercise the OCR path.
5. Use English language mode by default. French requires the French Tesseract language pack. If needed set `$env:TESSERACT_CMD = "C:\Program Files\Tesseract-OCR\tesseract.exe"` before launching.

## Linux / macOS
Install Tesseract with English and optional French language data using the system package manager.
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
python -m uvicorn main:app --host 127.0.0.1 --port 8000
```

## Docker (if installed)
```bash
docker build -t documind .
docker run --rm -p 127.0.0.1:8000:8000 documind
```
Use the browser at http://127.0.0.1:8000. A public deployment requires a server/container host with native Tesseract; static web hosting alone cannot execute the backend. Add authentication, rate limits, upload handling, security review and a privacy policy before public use. A Dockerfile is supplied but the Docker image was not built in the development environment.

## Architecture
PDF/image upload → validation → native PDF extraction or Tesseract OCR → English/French label matching → amount normalization and reconciliation → human review → CSV/JSON.
Tesseract is a pretrained OCR engine; there is no invoice model fine-tuning yet. Extracted field values are rule-based, and all require review. OCR confidence is a recognition signal, not calibrated field-level probability. Files are not persistently stored by the app; temporary image files are removed at the end of OCR. Do not run with sensitive customer documents on an untrusted host.

## Tests
```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```
Five automated tests check extraction from a synthetic PDF, OCR of a synthetic image, currency number formats, French field labels, successful API response and rejection of invalid input. The bundled invoice is fictional; no real-data accuracy metric is claimed.

## Roadmap: turn this into a serious AI portfolio project
1. Build a labeled dataset of legally usable invoices. Record ground truth for vendor, invoice number, date, subtotal, tax, total and currency; include language, layout and scan quality. Split by vendor/template to prevent leakage.
2. Measure the baseline using exact/normalized field-level match, precision/recall/F1 for present fields, per-field error rate and end-to-end latency. Retain a held-out test set.
3. Fine-tune a document understanding model (e.g., LayoutLMv3) on word boxes and token labels; compare against this baseline on identical test records. Do not claim improvements until measured.
4. Add document classification, robust tables and multi-document handling. Add confidence calibration and failure analysis.
5. Containerize, add deployment security, publish a model card and reproducible evaluation report, and build the portfolio case study.

## Limitations
- Invoices with complex tables, unusual labels, ambiguous currencies, mixed languages or multiple totals may be incorrectly parsed.
- Amount arithmetic checks only subtotal + tax = total; discounts, shipping and rounding may differ.
- The dollar sign is provisionally interpreted as USD; verify currency.
- PDF scan decision uses a text-length heuristic; mixed text/image pages may need explicit OCR.
- Not a legal/accounting system. Human review is required.
