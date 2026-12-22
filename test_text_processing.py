from research_keyword_extractor.config import TextConfig
from research_keyword_extractor.text.cleaner import TextCleaner
from research_keyword_extractor.text.normalizer import TextNormalizer
from research_keyword_extractor.text.preprocessing import TextPreprocessor


def test_preprocessor_removes_page_numbers_headers_and_repairs_words():
    config = TextConfig(repeated_header_footer_pages=2)
    raw = (
        "Running Header\n"
        "1\n"
        "Graph neural net-\n"
        "works are effective for citation prediction.\n"
        "\f"
        "Running Header\n"
        "2\n"
        "Transformer archi-\n"
        "tectures improve document representations.\n"
    )

    processed = TextPreprocessor(config).process(raw)

    assert "Running Header" not in processed
    assert "Graph neural networks" in processed
    assert "Transformer architectures" in processed
    assert "\n\n\n" not in processed


def test_normalizer_fixes_ligatures_and_spacing():
    text = "The \ufb01eld uses\u00a0semantic   embeddings.\r\n"

    normalized = TextNormalizer(TextConfig()).process(text)

    assert "field" in normalized
    assert "uses semantic embeddings" in normalized


def test_cleaner_removes_references_metadata_and_duplicates():
    text = (
        "Deep learning improves named entity recognition.\n"
        "Deep learning improves named entity recognition.\n"
        "doi:10.1000/example\n\n"
        "References\n"
        "[1] Someone. A paper.\n"
    )

    cleaned = TextCleaner(TextConfig()).process(text)

    assert "References" not in cleaned
    assert "doi:" not in cleaned
    assert cleaned.count("Deep learning improves named entity recognition.") == 1

