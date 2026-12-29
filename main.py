from pathlib import Path
import os
from fastapi import FastAPI, File, UploadFile, Form, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool
from PIL import UnidentifiedImageError, Image
import subprocess
import pymupdf as fitz
from engine import process, MAX_BYTES

ROOT=Path(__file__).resolve().parent
app=FastAPI(title="DocuMind",version="0.1.0",description="Local OCR and invoice extraction baseline")
app.mount("/static",StaticFiles(directory=ROOT/"static"),name="static")
@app.get("/")
def home():return FileResponse(ROOT/"static/index.html")
@app.get("/sample")
def sample():return FileResponse(ROOT/"samples/demo_invoice.pdf",media_type="application/pdf",filename="demo_invoice.pdf")
@app.post("/api/extract")
async def extract(file:UploadFile=File(...), language:str=Form("eng")):
    if language not in ("eng","fra","eng+fra"):raise HTTPException(400,"Unsupported OCR language.")
    raw=await file.read(MAX_BYTES+1)
    if len(raw)>MAX_BYTES:raise HTTPException(413,"Maximum size is 12 MB.")
    if not raw:raise HTTPException(400,"Empty file.")
    try:return await run_in_threadpool(process,raw,language)
    except (ValueError,UnidentifiedImageError,fitz.FileDataError,Image.DecompressionBombError) as e:raise HTTPException(400,"Invalid or unsupported document. Use a readable PDF or image within the file and page limits.") from e
    except (FileNotFoundError,RuntimeError,subprocess.TimeoutExpired) as e:raise HTTPException(503,"OCR unavailable or timed out. Verify Tesseract and language packs.") from e
