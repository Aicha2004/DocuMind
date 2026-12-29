"""Local invoice OCR and rule-based extraction baseline."""
import csv, io, os, re, shutil, subprocess, tempfile
from pathlib import Path
from decimal import Decimal, InvalidOperation
from statistics import mean
import pymupdf as fitz
from PIL import Image, ImageOps

MAX_PAGES=8
MAX_BYTES=12*1024*1024
Image.MAX_IMAGE_PIXELS=30_000_000
TESSERACT=os.getenv("TESSERACT_CMD") or shutil.which("tesseract") or (r"C:\Program Files\Tesseract-OCR\tesseract.exe" if os.name=="nt" else "tesseract")
FIELDS={"vendor":"Vendor","invoice_number":"Invoice number","date":"Invoice date","subtotal":"Subtotal","tax":"Tax","total":"Total","currency":"Currency"}
def ocr_image(image,language="eng"):
    image=ImageOps.exif_transpose(image).convert("RGB")
    image.thumbnail((2400,2400))
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp)/"page.png"; image.save(path)
        result=subprocess.run([TESSERACT,str(path),"stdout","-l",language,"--psm","6","tsv"],capture_output=True,text=True,timeout=60)
        if result.returncode: raise RuntimeError("OCR failed. Install Tesseract and the selected language data.")
    lines={}; scores=[]
    for row in csv.DictReader(io.StringIO(result.stdout),delimiter="\t"):
        word=row.get("text","").strip()
        if not word: continue
        key=tuple(row[k] for k in ("block_num","par_num","line_num"))
        lines.setdefault(key,[]).append(word)
        try:
            c=float(row["conf"])
            if c>=0:scores.append(c)
        except (ValueError,KeyError):pass
    return "\n".join(" ".join(words) for words in lines.values()),round(mean(scores),1) if scores else None

def read_document(raw,language="eng"):
    if len(raw)>MAX_BYTES: raise ValueError("File exceeds 12 MB.")
    pages=[]
    if raw.startswith(b"%PDF"):
        with fitz.open(stream=raw,filetype="pdf") as doc:
            if doc.needs_pass: raise ValueError("Password-protected PDFs are not supported.")
            if len(doc)>MAX_PAGES: raise ValueError("PDF exceeds 8 pages.")
            for page in doc:
                text=page.get_text(sort=True).strip()
                if len(text)>=30 and len(re.findall(r"[A-Za-zÀ-ÿ]",text))>=15:
                    pages.append({"text":text,"method":"PDF text","ocr_confidence":None})
                else:
                    scale=min(2.5,2400/max(page.rect.width,page.rect.height))
                    pix=page.get_pixmap(matrix=fitz.Matrix(scale,scale),alpha=False)
                    text,conf=ocr_image(Image.frombytes("RGB",(pix.width,pix.height),pix.samples),language)
                    pages.append({"text":text,"method":"OCR","ocr_confidence":conf})
    else:
        with Image.open(io.BytesIO(raw)) as im:
            if im.format not in ("PNG","JPEG","WEBP"): raise ValueError("Use PDF, PNG, JPEG or WebP.")
            text,conf=ocr_image(im,language)
            pages.append({"text":text,"method":"OCR","ocr_confidence":conf})
    return pages

def parse_money(s):
    s=re.sub(r"[^\d,.\-]","",s)
    if not s:return None
    if "," in s and "." in s:
        sep="," if s.rfind(",")>s.rfind(".") else "."
        s=s.replace("." if sep=="," else ",","").replace(sep,".")
    elif "," in s:
        s=s.replace(",",".") if len(s.rsplit(",",1)[1])==2 else s.replace(",","")
    elif "." in s and len(s.rsplit(".",1)[1])==3:s=s.replace(".","")
    try:return str(Decimal(s).quantize(Decimal("0.01")))
    except InvalidOperation:return None

def extract_fields(text):
    lines=[re.sub(r"\s+"," ",x).strip() for x in text.splitlines() if x.strip()]
    fields={k:{"value":"","evidence":"","status":"missing"} for k in FIELDS}
    def setv(k,v,e):
        if v: fields[k]={"value":v,"evidence":e,"status":"review"}
    patterns={
      "invoice_number":r"^(?:invoice\s*(?:number|no\.?|#)|facture\s*(?:n[°ºo]|num[eé]ro|#))\s*[:#-]?\s*([\w/.-]*\d[\w/.-]*)",
      "date":r"^(?:invoice\s*date|date\s*(?:de\s*facture)?|date\s*d['’]émission)\s*[:\-]?\s*(\d{1,4}[-/.]\d{1,2}[-/.]\d{2,4})",
      "vendor":r"^(?:vendor|supplier|seller|fournisseur|vendeur|entreprise)\s*[:\-]\s*(.+)$"
    }
    for key,pattern in patterns.items():
        for line in lines:
            m=re.search(pattern,line,re.I)
            if m:
                setv(key,m.group(1).strip(),line)
                break

    # Detect invoice labels appearing after vendor/address text.
    if not fields["invoice_number"]["value"]:
        for line in lines:
            m=re.search(r"\binvoice\s*(?:number|no\.?|#)\s*[:#-]?\s*([A-Za-z0-9][\w/.-]*\d[\w/.-]*)",line,re.I)
            if m:
                setv("invoice_number",m.group(1),line)
                break

    if not fields["date"]["value"]:
        for line in lines:
            m=re.search(r"\binvoice\s*date\s*[:\-]?\s*(\d{1,4}[-/.]\d{1,2}[-/.]\d{2,4})",line,re.I)
            if m:
                setv("date",m.group(1),line)
                break

    vendor_lines = []
    for line in lines[:8]:
        if re.match(r"^(?:bill\s*to|ship\s*to|customer|client|buyer|factur[e?]\s*[a?])\b", line, re.I):
            break
        vendor_lines.append(line)

    if not fields["vendor"]["value"]:
        for line in vendor_lines:
            if re.search(r"\b(?:SARL|SAS|LLC|LTD|INC|GmbH|SA)\b",line,re.I):
                if not re.match(r"^(?:client|bill to|customer)",line,re.I):
                    setv("vendor",line,line)
                    break

    # Vendor fallback for invoices without a company suffix.
    if not fields["vendor"]["value"]:
        for line in vendor_lines:
            candidate=re.split(r"\s{2,}|\binvoice\s*(?:number|date)\s*:",line,maxsplit=1,flags=re.I)[0].strip()
            if candidate and not re.match(r"^(?:invoice|sample document|bill to|date|currency|description)",candidate,re.I):
                if not re.search(r"@|\d{1,4}[-/.]\d{1,2}[-/.]\d{2,4}",candidate):
                    setv("vendor",candidate,line)
                    break
    money={
      "subtotal":r"^(?:sub\s*total|total\s*h(?:ors)?\.?\s*t(?:axe)?\.?|montant\s*ht)\b",
      "tax":r"^(?:tax|vat|tva|sales tax)\b",
      "total":r"^(?:grand\s*total|total\s*(?:ttc|due|amount)|amount\s*due|net\s*[àa]\s*payer|total)\b"
    }
    number=r"[-+]?\d+(?:[ ,.\u202f]\d{3})*(?:[.,]\d{1,2})?"
    for key,pattern in money.items():
        for line in lines:
            m=re.search(pattern,line,re.I)
            if not m:continue
            if key=="total" and re.match(r"^total\s*(?:ht|hors|tax|tva|vat)\b",line,re.I):continue
            rest=re.sub(r"\b\d+(?:[.,]\d+)?\s*%","",line[m.end():])
            nums=re.findall(number,rest)
            if nums:
                v=parse_money(nums[-1])
                if v is not None:setv(key,v,line)
    for line in lines:
        match=re.search(r"\b(MAD|EUR|USD|GBP|DH|DHS)\b|[€$£]",line,re.I)
        if match:
            c=match.group().upper();mapped={"DH":"MAD","DHS":"MAD","€":"EUR","£":"GBP","$":"USD"}.get(c,c)
            setv("currency",mapped,line);break
    warnings=[]
    try:
        sub,tax,total=(Decimal(fields[x]["value"]) for x in ("subtotal","tax","total"))
        if abs(sub+tax-total)>Decimal("0.02"):warnings.append("Subtotal + tax differs from total. Check the original document.")
    except InvalidOperation: warnings.append("One or more amounts could not be checked.")
    warnings.append("All extracted fields require human review; OCR confidence is word recognition confidence, not field accuracy.")
    return fields,warnings

def process(raw,language="eng"):
    pages=read_document(raw,language)
    text="\n\n".join(p["text"] for p in pages)
    fields,warnings=extract_fields(text)
    ai_meta={"used":False,"accepted":[],"rejected":[],"reason":"Disabled"}
    if os.getenv("DOCUMIND_AI", "0") == "1":
        from ai_engine import extract_ai
        fields,ai_meta=extract_ai(text,fields)
    from confidence import assess_fields
    fields = assess_fields(fields)
    return {"pages":pages,"text":text,"fields":fields,"warnings":warnings,"ai":ai_meta}
