import logging
import os
import shutil
import tempfile
from pathlib import Path
from typing import Any, Optional

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.staticfiles import StaticFiles
from fastapi.responses import JSONResponse

from research_keyword_extractor.config import AppConfig
from research_keyword_extractor.pipeline import ResearchPaperKeywordPipeline

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("web_server")

app = FastAPI(
    title="Research Keyword Extractor Web UI",
    description="API for uploading research paper PDFs and extracting keywords using NLP pipeline.",
)

# Cache-Busting Middleware to force browsers to reload static files
@app.middleware("http")
async def add_no_cache_headers(request, call_next):
    response = await call_next(request)
    path = request.url.path
    if path == "/" or path.endswith(".html") or path.endswith(".js") or path.endswith(".css"):
        response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
        response.headers["Pragma"] = "no-cache"
        response.headers["Expires"] = "0"
    return response

# API endpoint: Extract Keywords
@app.post("/api/extract")
async def extract_keywords(
    file: UploadFile = File(...),
    top_n: Optional[int] = Form(None),
    enable_ocr: Optional[bool] = Form(False),
):
    if not file.filename.lower().endswith(".pdf"):
        return JSONResponse(
            status_code=400,
            content={"success": False, "errors": ["Uploaded file must be a PDF."]},
        )

    # Write uploaded file to a temporary file
    temp_dir = tempfile.mkdtemp()
    temp_path = Path(temp_dir) / file.filename
    try:
        with temp_path.open("wb") as buffer:
            shutil.copyfileobj(file.file, buffer)

        # Build pipeline configuration overrides
        config = AppConfig()
        if top_n is not None:
            config.nlp.top_n_keywords = top_n
        if enable_ocr:
            config.pdf.enable_ocr = True

        pipeline = ResearchPaperKeywordPipeline(config)
        logger.info(f"Processing PDF: {file.filename}")
        
        # Run pipeline
        result = pipeline.process_file(temp_path)
        result_dict = result.to_dict()
        
        # Clean up path within the dictionary (to hide temp paths from users)
        result_dict["path"] = file.filename

        return result_dict

    except Exception as exc:
        logger.exception(f"Error processing upload: {exc}")
        return JSONResponse(
            status_code=500,
            content={"success": False, "errors": [f"Server error: {str(exc)}"]},
        )
    finally:
        # Clean up temp file and folder
        shutil.rmtree(temp_dir, ignore_errors=True)

# API endpoint: Get config values
@app.get("/api/config")
async def get_config():
    config = AppConfig()
    return {
        "top_n_keywords": config.nlp.top_n_keywords,
        "language_model": config.nlp.language_model,
        "enable_ocr": config.pdf.enable_ocr,
        "max_keyword_source_characters": config.nlp.max_keyword_source_characters,
    }

# Mount static files. Must be done last to not override /api routes
static_path = Path(__file__).parent / "static"
static_path.mkdir(exist_ok=True)
app.mount("/", StaticFiles(directory="static", html=True), name="static")

if __name__ == "__main__":
    import uvicorn
    print("Starting Web Server on http://127.0.0.1:8000")
    uvicorn.run("web_server:app", host="127.0.0.1", port=8000, reload=True)
