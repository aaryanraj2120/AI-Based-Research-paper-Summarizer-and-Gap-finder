"""Shared domain models for the keyword extraction pipeline."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass(slots=True)
class ExtractionQuality:
    """Quality assessment for extracted PDF text."""

    score: float
    metrics: dict[str, float] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)


@dataclass(slots=True)
class ExtractedText:
    """Raw text extracted from a PDF by a specific extraction strategy."""

    text: str
    method: str
    page_count: int = 0
    quality: ExtractionQuality = field(default_factory=lambda: ExtractionQuality(score=0.0))
    ocr_used: bool = False
    metadata: dict[str, Any] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)


@dataclass(slots=True)
class DocumentSections:
    """Important structural regions detected in a research paper."""

    title: str | None = None
    abstract: str | None = None
    author_keywords: list[str] = field(default_factory=list)
    introduction: str | None = None
    abstract_confidence: float = 0.0
    structure_warnings: list[str] = field(default_factory=list)


@dataclass(slots=True)
class KeywordCandidate:
    """A phrase that may become a final keyword."""

    phrase: str
    normalized: str
    sources: set[str] = field(default_factory=set)
    frequency: int = 1
    weight: float = 0.0
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class ExtractorKeyword:
    """Raw keyword score emitted by one keyword extraction engine."""

    term: str
    score: float
    engine: str


@dataclass(slots=True)
class KeywordResult:
    """Final ranked keyword returned to callers."""

    term: str
    score: float
    sources: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "term": self.term,
            "score": round(float(self.score), 6),
            "sources": self.sources,
        }


@dataclass(slots=True)
class PaperResult:
    """Structured processing result for one PDF."""

    filename: str
    path: str
    title: str | None = None
    abstract: str | None = None
    summary: str | None = None
    gaps: list[str] = field(default_factory=list)
    keywords: list[KeywordResult] = field(default_factory=list)
    domains: list[str] = field(default_factory=list)
    processing_time_seconds: float = 0.0
    extraction_method: str | None = None
    extraction_quality_score: float | None = None
    ocr_used: bool = False
    cleaned_text: str | None = None
    warnings: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)

    @property
    def success(self) -> bool:
        return not self.errors

    def to_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "filename": self.filename,
            "path": self.path,
            "title": self.title,
            "abstract": self.abstract,
            "summary": self.summary,
            "gaps": self.gaps,
            "keywords": [keyword.to_dict() for keyword in self.keywords],
            "domains": self.domains,
            "processing_time_seconds": round(float(self.processing_time_seconds), 3),
            "text_extraction": {
                "method": self.extraction_method,
                "quality_score": self.extraction_quality_score,
                "ocr_used": self.ocr_used,
            },
            "warnings": self.warnings,
            "errors": self.errors,
            "success": self.success,
        }
        if self.cleaned_text is not None:
            payload["cleaned_text"] = self.cleaned_text
        return payload


@dataclass(slots=True)
class BatchResult:
    """Summary for one batch run."""

    input_path: Path
    output_dir: Path
    results: list[PaperResult]

    def to_dict(self) -> dict[str, Any]:
        return {
            "input_path": str(self.input_path),
            "output_dir": str(self.output_dir),
            "total_documents": len(self.results),
            "successful_documents": sum(result.success for result in self.results),
            "failed_documents": sum(not result.success for result in self.results),
            "results": [result.to_dict() for result in self.results],
        }

