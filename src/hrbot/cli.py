"""The `hrbot` command. So far: `hrbot ingest`."""

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from hrbot import __version__
from hrbot.config import Settings
from hrbot.index.store import ProviderMismatchError, SqliteVectorStore
from hrbot.ingest.pipeline import ingest
from hrbot.providers import get_provider

DEFAULT_CORPUS = Path("data/corpus")


def main(argv: Sequence[str] | None = None) -> int:
    """Run the command line and return the exit code."""
    parser = argparse.ArgumentParser(prog="hrbot", description="HR assistant")
    parser.add_argument("--version", action="version", version=f"hrbot {__version__}")
    commands = parser.add_subparsers(dest="command")
    ingest_parser = commands.add_parser(
        "ingest", help="build or update the index from a corpus directory"
    )
    ingest_parser.add_argument(
        "corpus",
        nargs="?",
        type=Path,
        default=DEFAULT_CORPUS,
        help=f"corpus root (default: {DEFAULT_CORPUS}); directories below it that start "
        "with '_' are skipped",
    )
    ingest_parser.add_argument(
        "--index",
        type=Path,
        default=None,
        help="index file (default: INDEX_PATH, which is data/index/hr-<provider>.sqlite)",
    )
    args = parser.parse_args(argv)
    if args.command == "ingest":
        return _ingest(args.corpus, args.index)
    parser.print_help()
    return 0


def _ingest(corpus: Path, index: Path | None) -> int:
    settings = Settings()  # read now, not cached: the environment decides the provider and index
    path = index if index is not None else settings.index_path
    try:
        provider = get_provider(settings)
        with SqliteVectorStore(
            path,
            provider_id=provider.provider_id,
            model_id=provider.embedding_model,
            dimension=provider.dimension,
        ) as store:
            result = ingest(corpus, store, provider)
    except (FileNotFoundError, NotImplementedError, ProviderMismatchError) as error:
        print(f"ingest: {error}", file=sys.stderr)
        return 1
    print(
        f"ingest: documents={result.documents} added={result.added} "
        f"unchanged={result.unchanged} removed={result.removed} index={path}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
