"""Command-line interface: parse resumes into structured JSON profiles.

Examples
    python main.py data/sample_resumes                 # parse a whole folder
    python main.py resume.pdf another.docx --db        # parse files and save to SQLite
    python main.py data/sample_resumes --out out/ -v   # custom output folder, verbose logs
"""
import argparse
import logging
import sys
from pathlib import Path

from src.config import PROFILES_DIR, SUPPORTED_EXTENSIONS
from src.pipeline import ResumeParsingError, parse_resume
from src.storage import db


def collect_files(paths):
    files = []
    for p in map(Path, paths):
        if p.is_dir():
            files += sorted(f for f in p.iterdir() if f.suffix.lower() in SUPPORTED_EXTENSIONS)
        else:
            files.append(p)
    return files


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Recruitment Copilot – resume parser")
    ap.add_argument("paths", nargs="+", help="resume files and/or folders (PDF, DOCX)")
    ap.add_argument("--out", default=str(PROFILES_DIR), help="folder for JSON profiles")
    ap.add_argument("--db", action="store_true", help="also save profiles to SQLite")
    ap.add_argument("-v", "--verbose", action="store_true")
    args = ap.parse_args(argv)

    logging.basicConfig(level=logging.INFO if args.verbose else logging.WARNING,
                        format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    ok = failed = 0
    for f in collect_files(args.paths):
        try:
            profile = parse_resume(f)
        except ResumeParsingError as exc:
            failed += 1
            print(f"[FAIL] {f.name}: {exc}")
            continue
        (out_dir / f"{f.stem}.json").write_text(profile.to_json(), encoding="utf-8")
        if args.db:
            db.save_profile(profile)
        ok += 1
        print(f"[ OK ] {f.name}: {profile.name or 'unknown'} | {len(profile.skills)} skills | "
              f"completeness {profile.completeness:.0%}")
        for w in profile.warnings:
            print(f"        ! {w}")
    print(f"\nParsed {ok} resume(s), {failed} failed. JSON saved in {out_dir}")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
