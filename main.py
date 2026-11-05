"""PortEasy command-line runner."""

import argparse
import time
from datetime import datetime

from logger import write_log
from output.output_manager import output_manager
from scheduler.scheduler import scheduler
from source_router import process_source


def run_porteasy():
    print("\n===================================")
    print("       PortEasy Automation")
    print("===================================\n")

    try:
        due_sources = scheduler.get_due_sources()
    except Exception as exc:
        print(f"Cannot determine due sources: {type(exc).__name__}: {exc}")
        write_log("SCHEDULER", "FAILED", exception=exc)
        return {"successful": 0, "failed": 1, "total": 1}

    if not due_sources:
        print("No sources are due for update.")
        write_log("SCHEDULER", "IDLE", message="No enabled sources are due")
        return {"successful": 0, "failed": 0, "total": 0}

    print(f"{len(due_sources)} source(s) due.\n")
    successful = 0
    failed = 0

    for source in due_sources:
        name = source["name"]
        print(f"Processing: {name}")
        write_log(name, "STARTED", message=f"type={source['type']}")

        try:
            df = process_source(source)
            result = output_manager.update_outputs(name, df)
            scheduler.mark_completed(name)
            records = result["rows"] if result else len(df)
            backup = result.get("backup") if result else None
            message = f"Workbook saved; backup={backup or 'not needed'}"
            write_log(name, "SUCCESS", records=records, message=message)
            print(f"SUCCESS: {name} ({records} rows)\n")
            successful += 1
        except Exception as exc:
            write_log(name, "FAILED", exception=exc)
            print(f"FAILED: {name} — {type(exc).__name__}: {str(exc)[:300]}")
            print(f"Details written to logs/{datetime.now():%Y-%m-%d}.log\n")
            failed += 1

    print("\n===================================")
    print("           Run Summary")
    print("===================================")
    print(f"Successful: {successful}")
    print(f"Failed: {failed}")
    print(f"Total Processed: {successful + failed}")
    print("===================================\n")
    return {
        "successful": successful,
        "failed": failed,
        "total": successful + failed,
    }


def main():
    parser = argparse.ArgumentParser(description="Run PortEasy vessel schedule updates")
    parser.add_argument(
        "--run-due",
        action="store_true",
        help="run one due-source pass (used by the Windows desktop app)",
    )
    parser.add_argument(
        "--watch",
        action="store_true",
        help="keep running and check for due sources repeatedly",
    )
    parser.add_argument(
        "--poll-seconds",
        type=int,
        default=60,
        help="seconds between scheduler checks when --watch is used (default: 60)",
    )
    args = parser.parse_args()

    if args.poll_seconds < 1:
        parser.error("--poll-seconds must be at least 1")

    if not args.watch:
        result = run_porteasy()
        raise SystemExit(1 if result["failed"] else 0)

    print(f"PortEasy continuous mode: checking every {args.poll_seconds} seconds.")
    try:
        while True:
            run_porteasy()
            time.sleep(args.poll_seconds)
    except KeyboardInterrupt:
        print("PortEasy stopped.")
        write_log("SCHEDULER", "STOPPED", message="Stopped by user")


if __name__ == "__main__":
    main()
