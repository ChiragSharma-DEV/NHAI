from __future__ import annotations

import argparse
import hashlib
import json
import logging
from collections import Counter
from pathlib import Path

from app.schemas import DocKind
from pipeline.extract import extract_document
from pipeline.ingest import classify


def _doc_id_for_path(path: Path) -> str:
    digest = hashlib.sha256(str(path.resolve()).encode("utf-8")).hexdigest()[:8]
    return f"DOC-{digest}"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="python -m pipeline.extract.cli",
        description="Extract Facts and Evidence from a DPR document and print coverage summary.",
    )
    parser.add_argument("path", type=Path, help="Path to a document in data/sample/<file>")
    parser.add_argument(
        "--kind",
        type=str,
        choices=[k.value for k in DocKind],
        default=None,
        help="Override document classification kind.",
    )
    parser.add_argument("--doc-id", type=str, default=None, help="Explicit document_id.")
    parser.add_argument("--json", action="store_true", help="Print JSON summary.")
    args = parser.parse_args(argv)

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")

    target: Path = args.path
    if not target.exists() and not target.is_absolute():
        repo_relative = Path(__file__).resolve().parents[3] / target
        if repo_relative.exists():
            target = repo_relative
    if not target.exists():
        print(f"Error: file not found: {target}")
        return 1

    kind = DocKind(args.kind) if args.kind else classify(target)
    doc_id = args.doc_id or _doc_id_for_path(target)

    facts, evidence = extract_document(target, document_id=doc_id, kind=kind)
    fact_counts = dict(sorted(Counter(f.kind for f in facts).items()))
    pages_no_text = sorted(
        {ev.page for ev in evidence if ev.attrs.get("no_text_layer") is True}
    )

    if args.json:
        payload = {
            "file": str(target),
            "document_id": doc_id,
            "kind": kind.value,
            "evidence_count": len(evidence),
            "fact_count": len(facts),
            "fact_counts_by_kind": fact_counts,
            "pages_without_text_layer": pages_no_text,
        }
        print(json.dumps(payload, indent=2))
    else:
        print(f"File: {target}")
        print(f"Document ID: {doc_id}")
        print(f"Classified Kind: {kind.value}")
        print(f"Evidence Count: {len(evidence)}")
        print(f"Total Facts: {len(facts)}")
        print("Fact Counts by Kind:")
        if fact_counts:
            for k, v in fact_counts.items():
                print(f"  - {k}: {v}")
        else:
            print("  (none)")
        print(
            "Pages Without Text Layer: "
            + (", ".join(str(p) for p in pages_no_text) if pages_no_text else "none")
        )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
