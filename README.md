# Research Keyword Extractor

A modular Python application for extracting high-quality research keywords from academic PDF papers.

The project is designed as an open-source style library and CLI, not as a one-off script. Each PDF is processed independently, failures are captured per document, and batch processing continues when one file fails.

## Architecture

```text
PDF input
  -> PDF discovery
  -> multi-method text extraction
  -> extraction quality scoring
  -> optional OCR fallback
  -> preprocessing
  -> normalization
  -> cleaning
  -> document structure detection
  -> NLP keyword pipeline
  -> JSON output
```

## Updated Text Processing Design

The text stage is intentionally split into distinct responsibilities:

```text
Raw extracted text
  -> preprocessing.py
  -> normalizer.py
  -> cleaner.py
  -> clean document
```

`text/preprocessing.py`

- Removes page numbers.
- Removes repeated headers and footers.
- Removes excessive blank lines.
- Repairs line breaks.
- Joins hyphenated words split across lines.
- Performs basic document formatting cleanup.

`text/normalizer.py`

- Performs Unicode normalization.
- Fixes ligatures.
- Uses `ftfy` when available for broken text encodings.
- Normalizes whitespace.
- Standardizes common quote, dash, and spacing characters.

`text/cleaner.py`

- Removes references and bibliography sections.
- Removes publisher metadata.
- Removes conference and copyright notices.
- Removes duplicated lines or paragraphs.
- Removes remaining extraction artifacts such as `(cid:123)`.

## Updated NLP Pipeline Design

The NLP layer is a replaceable pipeline:

```text
Document
  -> candidate phrase generation
  -> candidate pool
  -> keyword extraction engines
      -> KeyBERT
      -> YAKE
      -> future extractors
  -> ranking engine
  -> keyword post-processing
  -> final keywords
```

`nlp/candidates.py`

- Extracts spaCy noun chunks when a spaCy model is available.
- Detects named entities.
- Preserves technical multi-word phrases.
- Handles acronym/expansion pairs such as `Large Language Models (LLMs)`.
- Generates meaningful n-grams.
- Incorporates author-provided keywords when available.

`nlp/extractors.py`

- Runs KeyBERT for semantic relevance.
- Runs YAKE for statistical single-document keyphrase extraction.
- Keeps extractor implementations behind a shared interface so new engines can be added later.

`nlp/ranking.py`

- Combines scores from multiple extractors.
- Uses candidate-source priors.
- Prioritizes author keywords, technical phrases, acronyms, and domain-specific terms.
- Produces a ranked intermediate list.

`nlp/postprocess.py`

- Normalizes capitalization.
- Removes generic academic vocabulary.
- Removes duplicate and redundant subphrases.
- Preserves meaningful multi-word technical terms.

## Library Choices

PDF extraction uses multiple open-source libraries because no single extractor is best for every academic PDF:

- PyMuPDF for fast high-quality text extraction.
- pdfplumber for layout-aware extraction.
- pdfminer.six for difficult PDFs where lower-level extraction helps.
- pypdf as a lightweight fallback and metadata reader.

Keyword extraction uses a hybrid NLP strategy:

- KeyBERT provides embedding-based semantic relevance.
- sentence-transformers supplies the embedding model used by KeyBERT.
- YAKE adds statistical document-specific keywords without training.
- spaCy improves phrase quality through tokenization, noun chunks, entities, and linguistic structure.

The hybrid approach is preferable because research keywords should be both semantically representative and locally important in the paper.

## Installation

Create and activate a virtual environment:

```bash
python -m venv .venv
.venv\Scripts\activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Install the spaCy English model:

```bash
python -m spacy download en_core_web_sm
```

Install the package in editable mode:

```bash
pip install -e .
```

## OCR Setup

OCR is disabled by default because it requires a local Tesseract installation and is slower than text-layer extraction.

To enable OCR:

1. Install Tesseract OCR for your operating system.
2. Make sure the `tesseract` executable is on your `PATH`.
3. Run the CLI with `--enable-ocr`, or set `pdf.enable_ocr: true` in YAML.

## Usage

Process one PDF:

```bash
research-keyword-extractor path\to\paper.pdf --output-dir outputs
```

Process a directory recursively:

```bash
research-keyword-extractor examples\input --output-dir examples\output --config config\default.yaml
```

Return a custom number of keywords:

```bash
research-keyword-extractor papers --top-n 12
```

Include cleaned text in the JSON output:

```bash
research-keyword-extractor papers --include-cleaned-text
```

Run as a Python module:

```bash
python -m research_keyword_extractor papers --output-dir outputs
```

## JSON Output

Each PDF produces an individual JSON file:

```json
{
  "filename": "paper.pdf",
  "title": "Detected Paper Title",
  "abstract": "Detected abstract text...",
  "keywords": [
    {
      "term": "Graph Neural Networks",
      "score": 0.91,
      "sources": ["keybert", "noun_chunk", "yake"]
    }
  ],
  "processing_time_seconds": 4.28,
  "text_extraction": {
    "method": "pymupdf",
    "quality_score": 0.87,
    "ocr_used": false
  },
  "warnings": [],
  "errors": [],
  "success": true
}
```

When `output.write_combined_summary` is true, the CLI also writes `batch-summary.json`.

## Configuration

See `config/default.yaml` for the full sample configuration.

Important options:

- `pdf.extraction_methods`: order of PDF extractors to try.
- `pdf.enable_ocr`: enables OCR fallback.
- `pdf.min_text_quality_score`: threshold used to decide whether text extraction is poor.
- `nlp.top_n_keywords`: final number of keywords to return.
- `nlp.embedding_model`: sentence-transformers model used by KeyBERT.
- `output.include_cleaned_text`: controls whether cleaned text is included in JSON.

## Module Guide

`config.py` loads and validates YAML configuration.

`models.py` defines typed dataclasses shared across the system.

`pdf/loader.py` discovers input PDFs.

`pdf/extractors.py` runs multiple extraction backends and selects the best result.

`pdf/quality.py` scores extraction quality using PDF artifact heuristics.

`pdf/ocr.py` provides optional Tesseract-backed OCR fallback.

`text/preprocessing.py` repairs page and paragraph formatting.

`text/normalizer.py` handles Unicode and whitespace normalization.

`text/cleaner.py` removes references, duplicated material, and publisher artifacts.

`text/structure.py` detects title, abstract, author keywords, and introduction.

`nlp/candidates.py` builds the candidate phrase pool.

`nlp/extractors.py` runs KeyBERT, YAKE, and future extractor implementations.

`nlp/ranking.py` merges candidate priors and extractor scores.

`nlp/postprocess.py` produces final clean keyword terms.

`pipeline.py` orchestrates the complete per-PDF workflow.

`output/writer.py` writes structured JSON.

`cli.py` provides the command-line interface.

## Development

Install development dependencies:

```bash
pip install -r requirements-dev.txt
```

Run tests:

```bash
pytest
```

## Design Principles

- Every PDF is processed independently.
- Optional dependencies fail gracefully where possible.
- Text extraction quality is measured before choosing the extraction result.
- The abstract is preferred for keyword extraction because it usually carries the strongest topic signal.
- If no abstract is detected, the pipeline falls back to the introduction, then cleaned full text.
- Components are small and replaceable.
- Batch processing continues even when one PDF fails.

