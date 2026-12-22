from pathlib import Path

from research_keyword_extractor.config import AppConfig
from research_keyword_extractor.models import ExtractedText, ExtractionQuality, KeywordResult
from research_keyword_extractor.nlp.pipeline import KeywordPipelineResult
from research_keyword_extractor.output.writer import JsonResultWriter
from research_keyword_extractor.pipeline import ResearchPaperKeywordPipeline


class FakePdfExtractionService:
    def extract(self, pdf_path: Path) -> ExtractedText:
        return ExtractedText(
            text=(
                "A Transformer Architecture for Named Entity Recognition\n\n"
                "Abstract\n"
                "This paper presents a transformer architecture for named entity recognition "
                "in biomedical research papers. The approach combines contextual embeddings, "
                "attention layers, and domain-specific pretraining to improve extraction of "
                "scientific entities from academic text.\n\n"
                "Keywords: Transformer Architecture; Named Entity Recognition; Biomedical NLP\n"
            ),
            method="fake",
            quality=ExtractionQuality(score=0.9),
        )


class FakeKeywordPipeline:
    def extract(self, document_text, sections, *, top_n=None):
        return KeywordPipelineResult(
            keywords=[
                KeywordResult(
                    term="Named Entity Recognition",
                    score=0.95,
                    sources=["fake"],
                )
            ],
            warnings=[],
        )


def test_pipeline_processes_one_pdf_with_injected_components(tmp_path):
    pdf_path = tmp_path / "paper.pdf"
    pdf_path.write_bytes(b"%PDF-1.4")
    config = AppConfig()

    pipeline = ResearchPaperKeywordPipeline(
        config,
        pdf_extraction_service=FakePdfExtractionService(),
        keyword_pipeline=FakeKeywordPipeline(),
    )

    result = pipeline.process_file(pdf_path)

    assert result.success
    assert result.extraction_method == "fake"
    assert result.title == "A Transformer Architecture for Named Entity Recognition"
    assert result.keywords[0].term == "Named Entity Recognition"


def test_json_writer_creates_result_file(tmp_path):
    result = KeywordResult(term="Knowledge Graphs", score=0.87, sources=["test"])
    paper_result = __import__(
        "research_keyword_extractor.models",
        fromlist=["PaperResult"],
    ).PaperResult(
        filename="paper.pdf",
        path=str(tmp_path / "paper.pdf"),
        keywords=[result],
    )

    output_path = JsonResultWriter(AppConfig().output).write_paper_result(paper_result, tmp_path)

    assert output_path.exists()
    assert output_path.suffix == ".json"
    assert "paper-" in output_path.name

