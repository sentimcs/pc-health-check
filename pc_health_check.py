"""PC Health Check - command-line interface."""

import argparse
import json
import logging
import sys
from pathlib import Path

from checks import DEFAULT_THRESHOLDS, HealthChecker, build_html_report, build_text_report

__version__ = "2.0.0"

log = logging.getLogger("pc_health_check")


def save_report(content, path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    log.info("Report saved to %s", path)
    # stderr, so `--json` output on stdout stays valid JSON.
    print(f"Report saved to {path}", file=sys.stderr)


def setup_logging(log_file=None, verbose=False):
    handlers = []
    if verbose:
        handlers.append(logging.StreamHandler(sys.stderr))
    if log_file:
        handlers.append(logging.FileHandler(log_file, encoding="utf-8"))
    if not handlers:
        handlers.append(logging.NullHandler())
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(levelname)s - %(message)s",
        handlers=handlers,
    )


def parse_args(argv=None):
    parser = argparse.ArgumentParser(
        prog="pc-health-check",
        description="PC Health Check - system diagnostics tool",
    )
    parser.add_argument("--save-txt", action="store_true", help="save the report as text")
    parser.add_argument("--save-json", action="store_true", help="save the report as JSON")
    parser.add_argument("--save-html", action="store_true", help="save the report as HTML")
    parser.add_argument(
        "-o", "--output-dir", default=".", metavar="DIR",
        help="folder for saved reports (default: current folder)",
    )
    parser.add_argument(
        "--json", action="store_true",
        help="print the report as JSON to stdout instead of text",
    )
    parser.add_argument(
        "--quick", action="store_true",
        help="skip the slow Windows checks (GPU, Windows Update, Event Log)",
    )
    parser.add_argument(
        "--no-prompt", action="store_true",
        help="never ask whether to save the report",
    )
    parser.add_argument(
        "--log", nargs="?", const="pc_health_check.log", metavar="FILE",
        help="append log messages to FILE (default: pc_health_check.log)",
    )
    parser.add_argument("-v", "--verbose", action="store_true", help="print log messages to stderr")
    for key, default in DEFAULT_THRESHOLDS.items():
        parser.add_argument(
            f"--{key}-threshold", type=float, default=default, metavar="PCT",
            help=f"warn when {key} usage is above PCT%% (default: {default})",
        )
    parser.add_argument(
        "--fail-on-issues", action="store_true",
        help="exit with status 1 if any issue is found (useful in scripts)",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    setup_logging(args.log, args.verbose)
    log.info("Starting PC health check")

    thresholds = {key: getattr(args, f"{key}_threshold") for key in DEFAULT_THRESHOLDS}
    checker = HealthChecker(thresholds=thresholds, include_windows_checks=not args.quick)
    data = checker.run_check()

    if args.json:
        print(json.dumps(data, indent=2))
    else:
        print(build_text_report(data))

    out = Path(args.output_dir)
    saved = False
    if args.save_txt:
        save_report(build_text_report(data), out / "pc_health_report.txt")
        saved = True
    if args.save_json:
        save_report(json.dumps(data, indent=2), out / "pc_health_report.json")
        saved = True
    if args.save_html:
        save_report(build_html_report(data), out / "pc_health_report.html")
        saved = True

    # Only ask when a person is at the keyboard and didn't choose a format.
    if not saved and not args.no_prompt and not args.json and sys.stdin.isatty():
        try:
            choice = input("Save text report to file? (y/n): ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            choice = ""
            print()
        if choice in ("y", "yes"):
            save_report(build_text_report(data), out / "pc_health_report.txt")

    log.info("PC health check completed")

    return 1 if args.fail_on_issues and data["issues_found"] else 0


if __name__ == "__main__":
    sys.exit(main())
