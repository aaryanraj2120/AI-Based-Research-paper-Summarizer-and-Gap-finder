"""Application pipeline orchestration."""

from __future__ import annotations

import logging
import time
from pathlib import Path

from research_keyword_extractor.config import AppConfig
from research_keyword_extractor.models import BatchResult, DocumentSections, PaperResult
from research_keyword_extractor.nlp.pipeline import KeywordExtractionPipeline
from research_keyword_extractor.pdf.extractors import PdfExtractionService
from research_keyword_extractor.pdf.loader import discover_pdfs
from research_keyword_extractor.text.cleaner import TextCleaner
from research_keyword_extractor.text.normalizer import TextNormalizer
from research_keyword_extractor.text.preprocessing import TextPreprocessor
from research_keyword_extractor.text.structure import DocumentStructureDetector

logger = logging.getLogger(__name__)


class ResearchPaperKeywordPipeline:
    """End-to-end processing for independent research paper PDFs."""

    def __init__(
        self,
        config: AppConfig | None = None,
        pdf_extraction_service: PdfExtractionService | None = None,
        preprocessor: TextPreprocessor | None = None,
        normalizer: TextNormalizer | None = None,
        cleaner: TextCleaner | None = None,
        structure_detector: DocumentStructureDetector | None = None,
        keyword_pipeline: KeywordExtractionPipeline | None = None,
    ) -> None:
        self.config = config or AppConfig()
        self.pdf_extraction_service = pdf_extraction_service or PdfExtractionService(self.config.pdf)
        self.preprocessor = preprocessor or TextPreprocessor(self.config.text)
        self.normalizer = normalizer or TextNormalizer(self.config.text)
        self.cleaner = cleaner or TextCleaner(self.config.text)
        self.structure_detector = structure_detector or DocumentStructureDetector()
        self.keyword_pipeline = keyword_pipeline or KeywordExtractionPipeline(self.config.nlp)

    def process_file(self, pdf_path: str | Path) -> PaperResult:
        """Process one PDF and return a structured result without raising batch-stopping errors."""

        path = Path(pdf_path).expanduser().resolve()
        start_time = time.perf_counter()
        result = PaperResult(filename=path.name, path=str(path))

        try:
            extracted = self.pdf_extraction_service.extract(path)
            result.extraction_method = extracted.method
            result.extraction_quality_score = round(extracted.quality.score, 6)
            result.ocr_used = extracted.ocr_used
            result.warnings.extend(extracted.warnings)

            clean_document = self._build_clean_document(extracted.text)
            if not clean_document.strip():
                raise ValueError("cleaned document is empty")

            sections = self.structure_detector.detect(clean_document)
            result.title = sections.title or self._title_from_metadata(extracted.metadata)
            result.abstract = sections.abstract
            result.warnings.extend(sections.structure_warnings)

            # Summarization and gap finding
            from research_keyword_extractor.nlp.insights import ResearchPaperInsights
            insights_extractor = ResearchPaperInsights()
            result.summary = insights_extractor.extract_summary(clean_document, sections.abstract)
            result.gaps = insights_extractor.extract_gaps(clean_document)

            keyword_source = self._select_keyword_source(clean_document, sections)
            keyword_result = self.keyword_pipeline.extract(
                keyword_source,
                sections,
                top_n=self.config.nlp.top_n_keywords,
            )
            result.keywords = keyword_result.keywords
            result.warnings.extend(keyword_result.warnings)

            from research_keyword_extractor.nlp.domain_classifier import DomainClassifier
            classifier = DomainClassifier()
            result.domains = classifier.classify(
                [kw.term for kw in keyword_result.keywords],
                full_text=clean_document,
            )

            if self.config.output.include_cleaned_text:
                result.cleaned_text = clean_document
        except Exception as exc:
            logger.exception("Failed to process %s", path)
            result.errors.append(str(exc))
        finally:
            result.processing_time_seconds = time.perf_counter() - start_time

        return result

    def process_path(self, input_path: str | Path, output_dir: str | Path) -> BatchResult:
        """Discover PDFs under a path and process them independently."""

        pdf_paths = discover_pdfs(input_path, self.config.input)
        results = [self.process_file(path) for path in pdf_paths]
        return BatchResult(
            input_path=Path(input_path).expanduser().resolve(),
            output_dir=Path(output_dir).expanduser().resolve(),
            results=results,
        )

    def _build_clean_document(self, raw_text: str) -> str:
        preprocessed = self.preprocessor.process(raw_text)
        normalized = self.normalizer.process(preprocessed)
        return self.cleaner.process(normalized)

    def _select_keyword_source(self, clean_document: str, sections: DocumentSections) -> str:
        if sections.abstract and sections.abstract_confidence >= 0.45:
            return sections.abstract
        if sections.introduction:
            return sections.introduction
        return clean_document[: self.config.nlp.max_keyword_source_characters]

    def _title_from_metadata(self, metadata: dict[str, object]) -> str | None:
        for key in ("title", "Title"):
            value = metadata.get(key)
            if isinstance(value, str) and value.strip():
                return value.strip()
        return None

