"""Command-line interface for querying the annual-report RAG index."""

import argparse


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Answer a question using Aditya Birla Capital annual reports."
    )
    parser.add_argument("question", help="Question to answer")
    parser.add_argument(
        "--year",
        action="append",
        choices=("2023-24", "2024-25", "2025-26"),
        help="Restrict retrieval to a fiscal year; repeat to select several years.",
    )
    parser.add_argument(
        "--basis",
        choices=("standalone", "consolidated"),
        help="Restrict financial-statement retrieval to an accounting basis.",
    )
    parser.add_argument(
        "--no-rewrite", action="store_true", help="Do not rewrite the question for search."
    )
    args = parser.parse_args()

    from .generator import Generator
    from .retriever import Retriever
    from .rewriter import make_rewriter

    retriever = Retriever(rewriter=None if args.no_rewrite else make_rewriter())
    answer = Generator().answer(
        args.question,
        retriever.retrieve(
            args.question, years=args.year, basis=args.basis, rewrite=not args.no_rewrite
        ),
    )
    print(answer.text)
    if answer.cited:
        print("\nSources:")
        for number in answer.cited:
            metadata = answer.sources[number]
            print(
                f"[{number}] FY {metadata['fiscal_year']} | {metadata['basis']} "
                f"| PDF page {metadata['pdf_page']}"
            )
    if answer.invalid:
        print("\nWarning: invalid excerpt citations:", ", ".join(map(str, answer.invalid)))
    return 0
