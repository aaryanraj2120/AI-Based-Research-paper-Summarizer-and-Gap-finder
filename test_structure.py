from research_keyword_extractor.text.structure import DocumentStructureDetector


def test_structure_detector_extracts_title_abstract_keywords_and_introduction():
    text = (
        "Graph Neural Networks for Scientific Document Classification\n\n"
        "Abstract\n"
        "This paper presents a graph neural network architecture for classifying scientific "
        "documents using citation links, semantic embeddings, and section-aware textual "
        "features. We propose a representation learning strategy that combines document "
        "structure with graph-based message passing. Results show that the approach improves "
        "classification accuracy across multiple research domains.\n\n"
        "Keywords: Graph Neural Networks; Scientific Document Classification; Semantic Embeddings\n\n"
        "1 Introduction\n"
        "Scientific document classification is an important task for research paper organization. "
        "Modern systems use neural representations, citation signals, and metadata to improve "
        "semantic indexing and recommendation quality.\n\n"
        "2 Method\n"
        "The method uses graph convolution layers."
    )

    sections = DocumentStructureDetector().detect(text)

    assert sections.title == "Graph Neural Networks for Scientific Document Classification"
    assert sections.abstract is not None
    assert "graph neural network architecture" in sections.abstract
    assert "Graph Neural Networks" in sections.author_keywords
    assert sections.introduction is not None

