"""Run the repeatable Microsoft Intelligence Hub collector and exporter."""
import argparse
import logging
from pathlib import Path

from scraper.pipeline import run_pipeline


def main() -> int:
    parser = argparse.ArgumentParser(description="Collect public Microsoft sources and refresh the local intelligence dataset.")
    parser.add_argument("--no-collect", action="store_true", help="Reprocess/export the saved database without making network requests.")
    parser.add_argument("--log-file", help="Optional path for a UTF-8 log file; logs also go to the console.")
    args = parser.parse_args()
    handlers = [logging.StreamHandler()]
    if args.log_file:
        path = Path(args.log_file)
        path.parent.mkdir(parents=True, exist_ok=True)
        handlers.append(logging.FileHandler(path, encoding="utf-8"))
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s", handlers=handlers)
    result = run_pipeline(collect=not args.no_collect)
    print(result)
    return 0 if result["status"] in {"completed", "not_collected"} else 1


if __name__ == "__main__":
    raise SystemExit(main())
