"""Application configuration loading and validation."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from research_keyword_extractor.utils.errors import ConfigurationError


@dataclass(slots=True)
class InputConfig:
    recursive: bool = True
    allowed_extensions: tuple[str, ...] = (".pdf",)


@dataclass(slots=True)
class PdfConfig:
    extraction_methods: list[str] = field(
        default_factory=lambda: ["pymupdf", "pdfplumber", "pdfminer", "pypdf"]
    )
    enable_ocr: bool = False
    ocr_language: str = "eng"
    ocr_dpi: int = 300
    ocr_max_pages: int | None = None
    min_text_quality_score: float = 0.45
    min_extracted_characters: int = 250


@dataclass(slots=True)
class TextConfig:
    max_cleaned_characters: int | None = None
    remove_references: bool = True
    repeated_line_min_length: int = 20
    repeated_header_footer_pages: int = 3
    preserve_section_headings: bool = True


@dataclass(slots=True)
class NlpConfig:
    top_n_keywords: int = 15
    embedding_model: str = "all-MiniLM-L6-v2"
    keyphrase_ngram_range: tuple[int, int] = (1, 4)
    language_model: str = "en_core_web_sm"
    use_keybert: bool = True
    use_yake: bool = True
    use_spacy: bool = True
    max_keyword_source_characters: int = 12000
    min_candidate_characters: int = 3
    min_candidate_words: int = 1
    max_candidate_words: int = 5
    author_keyword_boost: float = 0.25


@dataclass(slots=True)
class OutputConfig:
    include_cleaned_text: bool = False
    write_combined_summary: bool = True
    indent: int = 2


@dataclass(slots=True)
class LoggingConfig:
    level: str = "INFO"


@dataclass(slots=True)
class AppConfig:
    input: InputConfig = field(default_factory=InputConfig)
    pdf: PdfConfig = field(default_factory=PdfConfig)
    text: TextConfig = field(default_factory=TextConfig)
    nlp: NlpConfig = field(default_factory=NlpConfig)
    output: OutputConfig = field(default_factory=OutputConfig)
    logging: LoggingConfig = field(default_factory=LoggingConfig)

    @classmethod
    def from_yaml(cls, config_path: str | Path | None) -> "AppConfig":
        """Load configuration from YAML, returning defaults when no path is supplied."""

        config = cls()
        if config_path is None:
            return config

        path = Path(config_path)
        if not path.exists():
            raise ConfigurationError(f"Configuration file does not exist: {path}")

        try:
            import yaml
        except ImportError as exc:
            raise ConfigurationError("PyYAML is required to load configuration files.") from exc

        with path.open("r", encoding="utf-8") as file:
            raw_config = yaml.safe_load(file) or {}

        if not isinstance(raw_config, dict):
            raise ConfigurationError("Configuration root must be a mapping.")

        return cls.from_dict(raw_config, base=config)

    @classmethod
    def from_dict(cls, data: dict[str, Any], base: "AppConfig | None" = None) -> "AppConfig":
        """Build a config object from a nested dictionary."""

        config = base or cls()
        config.input = _update_dataclass(config.input, data.get("input", {}))
        config.pdf = _update_dataclass(config.pdf, data.get("pdf", {}))
        config.text = _update_dataclass(config.text, data.get("text", {}))
        config.nlp = _update_dataclass(config.nlp, data.get("nlp", {}))
        config.output = _update_dataclass(config.output, data.get("output", {}))
        config.logging = _update_dataclass(config.logging, data.get("logging", {}))

        if isinstance(config.nlp.keyphrase_ngram_range, list):
            config.nlp.keyphrase_ngram_range = tuple(config.nlp.keyphrase_ngram_range)  # type: ignore[assignment]
        if isinstance(config.input.allowed_extensions, list):
            config.input.allowed_extensions = tuple(config.input.allowed_extensions)  # type: ignore[assignment]

        _validate_config(config)
        return config


def _update_dataclass(instance: Any, values: dict[str, Any]) -> Any:
    if not values:
        return instance
    if not isinstance(values, dict):
        raise ConfigurationError("Configuration sections must be mappings.")
    valid_fields = set(instance.__dataclass_fields__)  # type: ignore[attr-defined]
    for key, value in values.items():
        if key not in valid_fields:
            raise ConfigurationError(f"Unknown configuration key: {key}")
        setattr(instance, key, value)
    return instance


def _validate_config(config: AppConfig) -> None:
    if config.nlp.top_n_keywords <= 0:
        raise ConfigurationError("nlp.top_n_keywords must be greater than zero.")
    if config.pdf.min_text_quality_score < 0 or config.pdf.min_text_quality_score > 1:
        raise ConfigurationError("pdf.min_text_quality_score must be between 0 and 1.")
    min_ngram, max_ngram = config.nlp.keyphrase_ngram_range
    if min_ngram <= 0 or max_ngram < min_ngram:
        raise ConfigurationError("nlp.keyphrase_ngram_range must be a valid [min, max] range.")

