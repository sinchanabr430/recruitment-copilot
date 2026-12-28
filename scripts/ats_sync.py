"""Run one ATS sync from the command line - schedule this with cron / Task Scheduler / a CI job.

    python scripts/ats_sync.py                # incremental (changes since the last successful run)
    python scripts/ats_sync.py --full         # re-read everything
    python scripts/ats_sync.py --check        # only test the connection

Exit code 0 = success, 1 = failure (so a scheduler can alert on it).
"""
import argparse
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.ats import ATSError  # noqa: E402
from src.ats.registry import get_provider  # noqa: E402
from src.ats.sync import run_sync  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description="Sync jobs, candidates and applications from the ATS")
    ap.add_argument("--full", action="store_true", help="ignore the last-sync watermark")
    ap.add_argument("--check", action="store_true", help="test the connection and exit")
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    try:
        provider = get_provider()
        if args.check:
            status = provider.check_connection()
            print(("[ OK ] " if status.ok else "[FAIL] ") + status.message)
            for d in status.detail:
                print("       -", d)
            return 0 if status.ok else 1
        s = run_sync(provider, trigger="scheduled", full=args.full)
    except ATSError as exc:
        print(f"[FAIL] {exc}")
        return 1
    print(f"[ OK ] jobs +{s.jobs_created}/~{s.jobs_updated}  candidates +{s.candidates_created}/~{s.candidates_updated}"
          f"  applications +{s.applications_created}/~{s.applications_updated}")
    for w in s.warnings:
        print("[WARN]", w)
    return 0


if __name__ == "__main__":
    sys.exit(main())
