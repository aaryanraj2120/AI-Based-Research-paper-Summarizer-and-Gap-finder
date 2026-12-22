from research_keyword_extractor.config import NlpConfig
from research_keyword_extractor.models import DocumentSections, ExtractorKeyword
from research_keyword_extractor.nlp.candidates import CandidatePhraseGenerator
from research_keyword_extractor.nlp.postprocess import KeywordPostProcessor
from research_keyword_extractor.nlp.ranking import RankingEngine


def test_candidate_generator_uses_author_keywords_acronyms_and_ngrams():
    config = NlpConfig(use_spacy=False, use_keybert=False, use_yake=False)
    sections = DocumentSections(author_keywords=["Graph Neural Networks"])
    text = (
        "Large Language Models (LLMs) and Graph Neural Networks are used for "
        "scientific document classification with semantic embeddings."
    )

    candidates = CandidatePhraseGenerator(config).generate(text, sections)
    terms = {candidate.normalized for candidate in candidates}

    assert "graph neural network" in terms
    assert "large language model" in terms
    assert "llm" in terms
    assert "semantic embedding" in terms


def test_ranking_and_postprocessing_prioritize_technical_phrases():
    config = NlpConfig(use_spacy=False, use_keybert=False, use_yake=False, top_n_keywords=3)
    sections = DocumentSections(author_keywords=["Graph Neural Networks"])
    text = (
        "Graph Neural Networks improve scientific document classification. "
        "Semantic embeddings improve document classification."
    )
    candidates = CandidatePhraseGenerator(config).generate(text, sections)
    extractor_keywords = [
        ExtractorKeyword(term="graph neural networks", score=0.91, engine="keybert"),
        ExtractorKeyword(term="semantic embeddings", score=0.82, engine="yake"),
        ExtractorKeyword(term="paper", score=0.99, engine="yake"),
    ]

    ranked = RankingEngine(config).rank(candidates, extractor_keywords, top_n=3)
    final = KeywordPostProcessor(config).process(ranked, top_n=3)
    final_terms = [keyword.term for keyword in final]

    assert final_terms[0] == "Graph Neural Networks"
    assert "Paper" not in final_terms
    assert "Semantic Embeddings" in final_terms

