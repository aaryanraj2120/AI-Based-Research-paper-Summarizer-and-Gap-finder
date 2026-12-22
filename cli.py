"""Command-line interface for the research keyword extractor."""

from __future__ import annotations

import argparse
import logging
from pathlib import Path

from research_keyword_extractor.config import AppConfig
from research_keyword_extractor.output.writer import JsonResultWriter
from research_keyword_extractor.pipeline import ResearchPaperKeywordPipeline
from research_keyword_extractor.utils.errors import ConfigurationError, PdfDiscoveryError
from research_keyword_extractor.utils.logging import configure_logging

logger = logging.getLogger(__name__)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="research-keyword-extractor",
        description="Extract research keywords from one PDF or a directory of PDFs.",
    )
    parser.add_argument("input_path", help="PDF file or directory containing PDFs.")
    parser.add_argument(
        "-o",
        "--output-dir",
        default="outputs",
        help="Directory where JSON results will be written.",
    )
    parser.add_argument(
        "-c",
        "--config",
        default=None,
        help="Optional YAML configuration file.",
    )
    parser.add_argument(
        "--top-n",
        type=int,
        default=None,
        help="Override the number of final keywords to return.",
    )
    parser.add_argument(
        "--include-cleaned-text",
        action="store_true",
        help="Include cleaned document text in each JSON result.",
    )
    parser.add_argument(
        "--enable-ocr",
        action="store_true",
        help="Enable OCR fallback for scanned or low-quality PDFs.",
    )
    parser.add_argument(
        "--no-recursive",
        action="store_true",
        help="Do not recursively search subdirectories for PDFs.",
    )
    parser.add_argument(
        "--log-level",
        default=None,
        help="Override logging level, for example DEBUG or INFO.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        config = AppConfig.from_yaml(args.config)
        _apply_cli_overrides(config, args)
        configure_logging(config.logging.level)

        output_dir = Path(args.output_dir).expanduser().resolve()
        pipeline = ResearchPaperKeywordPipeline(config)
        writer = JsonResultWriter(config.output)

        batch_result = pipeline.process_path(args.input_path, output_dir)
        for paper_result in batch_result.results:
            writer.write_paper_result(paper_result, output_dir)
        summary_path = writer.write_batch_summary(batch_result)

        successes = sum(result.success for result in batch_result.results)
        failures = len(batch_result.results) - successes
        logger.info(
            "Processed %d PDF(s): %d succeeded, %d failed. Output directory: %s",
            len(batch_result.results),
            successes,
            failures,
            output_dir,
        )
        if summary_path is not None:
            logger.info("Batch summary written to %s", summary_path)
        return 0 if successes else 1
    except (ConfigurationError, PdfDiscoveryError) as exc:
        configure_logging(args.log_level or "ERROR")
        logger.error("%s", exc)
        return 2


def _apply_cli_overrides(config: AppConfig, args: argparse.Namespace) -> None:
    if args.top_n is not None:
        if args.top_n <= 0:
            raise ConfigurationError("--top-n must be greater than zero")
        config.nlp.top_n_keywords = args.top_n
    if args.include_cleaned_text:
        config.output.include_cleaned_text = True
    if args.enable_ocr:
        config.pdf.enable_ocr = True
    if args.no_recursive:
        config.input.recursive = False
    if args.log_level:
        config.logging.level = args.log_level


if __name__ == "__main__":
    raise SystemExit(main())

