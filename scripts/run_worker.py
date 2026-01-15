#!/usr/bin/env python3
"""Script to run background workers."""

import argparse
import logging
import sys

from infra.workers import PaymentWorker, WebhookWorker

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)


def main():
    parser = argparse.ArgumentParser(description="Run background workers")
    parser.add_argument(
        "worker_type",
        choices=["payment", "webhook"],
        help="Type of worker to run",
    )
    parser.add_argument(
        "--max-jobs",
        type=int,
        default=None,
        help="Maximum number of jobs to process (default: infinite)",
    )

    args = parser.parse_args()

    if args.worker_type == "payment":
        worker = PaymentWorker()
        worker.run(max_jobs=args.max_jobs)
    elif args.worker_type == "webhook":
        worker = WebhookWorker()
        worker.run(max_jobs=args.max_jobs)
    else:
        print(f"Unknown worker type: {args.worker_type}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
