#!/usr/bin/env python3
"""Summarize Codex token usage from local session JSONL logs."""

from __future__ import annotations

import argparse
import json
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from pathlib import Path
from typing import Any, Literal
from zoneinfo import ZoneInfo


Bucket = Literal["day", "month"]


@dataclass
class TokenSummary:
    """Token usage counters for one aggregation bucket."""

    input_tokens: int = 0
    cached_input_tokens: int = 0
    output_tokens: int = 0
    reasoning_output_tokens: int = 0
    total_tokens: int = 0
    events: int = 0

    def add_usage(self, usage: dict[str, Any]) -> None:
        """Add a Codex token usage payload to this summary."""
        self.input_tokens += int(usage.get("input_tokens") or 0)
        self.cached_input_tokens += int(usage.get("cached_input_tokens") or 0)
        self.output_tokens += int(usage.get("output_tokens") or 0)
        self.reasoning_output_tokens += int(
            usage.get("reasoning_output_tokens") or 0
        )
        self.total_tokens += int(usage.get("total_tokens") or 0)
        self.events += 1


def parse_codex_timestamp(timestamp: str, timezone_name: str) -> datetime:
    """Parse a Codex UTC timestamp and convert it to the requested timezone."""
    return datetime.fromisoformat(timestamp.replace("Z", "+00:00")).astimezone(
        ZoneInfo(timezone_name)
    )


def parse_local_datetime(value: str, timezone_name: str, end_of_day: bool) -> datetime:
    """Parse a CLI date/time value using the configured timezone when omitted."""
    zone = ZoneInfo(timezone_name)
    if len(value) == 10:
        parsed_date = date.fromisoformat(value)
        parsed_time = time.max if end_of_day else time.min
        return datetime.combine(parsed_date, parsed_time, tzinfo=zone)

    parsed_datetime = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed_datetime.tzinfo is None:
        return parsed_datetime.replace(tzinfo=zone)
    return parsed_datetime.astimezone(zone)


def month_start(value: datetime) -> datetime:
    """Return the first instant of the month for a datetime."""
    return value.replace(day=1, hour=0, minute=0, second=0, microsecond=0)


def next_month_start(value: datetime) -> datetime:
    """Return the first instant of the month after the given datetime."""
    if value.month == 12:
        return value.replace(
            year=value.year + 1,
            month=1,
            day=1,
            hour=0,
            minute=0,
            second=0,
            microsecond=0,
        )
    return value.replace(
        month=value.month + 1,
        day=1,
        hour=0,
        minute=0,
        second=0,
        microsecond=0,
    )


def resolve_time_range(args: argparse.Namespace) -> tuple[datetime, datetime]:
    """Resolve CLI range options into inclusive start and end datetimes."""
    zone = ZoneInfo(args.timezone)
    now = datetime.now(zone)

    if args.start or args.end:
        start_time = (
            parse_local_datetime(args.start, args.timezone, end_of_day=False)
            if args.start
            else datetime.min.replace(tzinfo=zone)
        )
        end_time = (
            parse_local_datetime(args.end, args.timezone, end_of_day=True)
            if args.end
            else now
        )
    elif args.month:
        selected_month = datetime.strptime(args.month, "%Y-%m").replace(tzinfo=zone)
        start_time = month_start(selected_month)
        end_time = next_month_start(selected_month) - timedelta(microseconds=1)
    elif args.day:
        selected_day = date.fromisoformat(args.day)
        start_time = datetime.combine(selected_day, time.min, tzinfo=zone)
        end_time = datetime.combine(selected_day, time.max, tzinfo=zone)
    else:
        start_time = now - timedelta(days=args.days)
        end_time = now

    if start_time > end_time:
        raise ValueError("start time must be earlier than or equal to end time")
    return start_time, end_time


def bucket_key(event_time: datetime, bucket: Bucket) -> str:
    """Return the aggregation key for an event time."""
    if bucket == "month":
        return event_time.strftime("%Y-%m")
    return event_time.date().isoformat()


def read_token_usage(
    sessions_dir: Path,
    start_time: datetime,
    end_time: datetime,
    timezone_name: str,
    bucket: Bucket,
) -> tuple[
    dict[str, TokenSummary],
    TokenSummary,
    datetime | None,
    datetime | None,
    int,
]:
    """Read Codex sessions and aggregate last-token-usage records."""
    buckets: dict[str, TokenSummary] = defaultdict(TokenSummary)
    total = TokenSummary()
    first_event: datetime | None = None
    last_event: datetime | None = None
    files_scanned = 0

    for path in sessions_dir.rglob("*.jsonl"):
        files_scanned += 1
        with path.open("r", encoding="utf-8") as session_file:
            for line in session_file:
                try:
                    entry = json.loads(line)
                except json.JSONDecodeError:
                    continue

                if entry.get("type") != "event_msg":
                    continue

                payload = entry.get("payload") or {}
                if payload.get("type") != "token_count":
                    continue

                info = payload.get("info") or {}
                usage = info.get("last_token_usage")
                timestamp = entry.get("timestamp")
                if not isinstance(usage, dict) or not isinstance(timestamp, str):
                    continue

                event_time = parse_codex_timestamp(timestamp, timezone_name)
                if event_time < start_time or event_time > end_time:
                    continue

                buckets[bucket_key(event_time, bucket)].add_usage(usage)
                total.add_usage(usage)
                first_event = (
                    min(first_event, event_time) if first_event else event_time
                )
                last_event = max(last_event, event_time) if last_event else event_time

    return buckets, total, first_event, last_event, files_scanned


def format_count(value: int) -> str:
    """Format a token counter with thousands separators."""
    return f"{value:,}"


def format_event_time(value: datetime | None) -> str:
    """Format an event timestamp for human-readable output."""
    if value is None:
        return "-"
    return value.isoformat(timespec="seconds")


def print_total_summary(total: TokenSummary) -> None:
    """Print the total token usage summary."""
    print("Total Usage")
    print(f"  Total tokens:        {format_count(total.total_tokens)}")
    print(f"  Input tokens:        {format_count(total.input_tokens)}")
    print(f"  Cached input tokens: {format_count(total.cached_input_tokens)}")
    print(f"  Output tokens:       {format_count(total.output_tokens)}")
    print(f"  Reasoning tokens:    {format_count(total.reasoning_output_tokens)}")
    print(f"  Token events:        {format_count(total.events)}")


def print_usage_table(bucket: Bucket, buckets: dict[str, TokenSummary]) -> None:
    """Print token usage rows in an aligned table."""
    label = "Month" if bucket == "month" else "Day"
    rows = [
        (
            key,
            format_count(summary.total_tokens),
            format_count(summary.input_tokens),
            format_count(summary.cached_input_tokens),
            format_count(summary.output_tokens),
            format_count(summary.reasoning_output_tokens),
            format_count(summary.events),
        )
        for key, summary in sorted(buckets.items())
    ]
    headers = (
        label,
        "Total",
        "Input",
        "Cached Input",
        "Output",
        "Reasoning",
        "Events",
    )
    widths = [
        max(len(str(row[index])) for row in (headers, *rows))
        if rows
        else len(headers[index])
        for index in range(len(headers))
    ]

    print(f"{label} Breakdown")
    print(
        "  "
        + "  ".join(
            str(header).ljust(widths[index])
            for index, header in enumerate(headers)
        )
    )
    print("  " + "  ".join("-" * width for width in widths))
    for row in rows:
        print(
            "  "
            + "  ".join(
                str(value).rjust(widths[index])
                if index
                else str(value).ljust(widths[index])
                for index, value in enumerate(row)
            )
        )
    if not rows:
        print("  No token usage events found in this range.")


def build_parser() -> argparse.ArgumentParser:
    """Create the command-line argument parser."""
    parser = argparse.ArgumentParser(
        description="Summarize Codex token usage from session logs."
    )
    parser.add_argument(
        "--sessions-dir",
        type=Path,
        default=Path.home() / ".codex" / "sessions",
        help="Codex sessions directory containing rollout JSONL files.",
    )
    parser.add_argument(
        "--days",
        type=int,
        default=7,
        help="Number of trailing days to include when no explicit range is set.",
    )
    parser.add_argument(
        "--day",
        help="Single local day to report, format YYYY-MM-DD.",
    )
    parser.add_argument(
        "--month",
        help="Single local month to report, format YYYY-MM.",
    )
    parser.add_argument(
        "--start",
        help="Range start, format YYYY-MM-DD or YYYY-MM-DDTHH:MM:SS.",
    )
    parser.add_argument(
        "--end",
        help="Range end, format YYYY-MM-DD or YYYY-MM-DDTHH:MM:SS.",
    )
    parser.add_argument(
        "--bucket",
        choices=("day", "month"),
        default="day",
        help="Aggregation bucket used for output rows.",
    )
    parser.add_argument(
        "--timezone",
        default="Asia/Taipei",
        help="Timezone used for day boundaries and printed timestamps.",
    )
    return parser


def validate_args(args: argparse.Namespace) -> None:
    """Validate mutually exclusive range selectors."""
    selectors = sum(
        bool(selector)
        for selector in (
            args.day,
            args.month,
            args.start or args.end,
        )
    )
    if selectors > 1:
        raise ValueError("use only one of --day, --month, or --start/--end")
    if args.days <= 0:
        raise ValueError("--days must be greater than 0")


def main() -> int:
    """Run the token usage report."""
    parser = build_parser()
    args = parser.parse_args()

    try:
        validate_args(args)
        start_time, end_time = resolve_time_range(args)
    except ValueError as error:
        parser.error(str(error))

    buckets, total, first_event, last_event, files_scanned = read_token_usage(
        args.sessions_dir,
        start_time,
        end_time,
        args.timezone,
        args.bucket,
    )

    print("Codex Token Usage")
    print()
    print("Report")
    print(f"  Timezone:      {args.timezone}")
    print(
        "  Range:         "
        f"{start_time.isoformat(timespec='seconds')} -> "
        f"{end_time.isoformat(timespec='seconds')}"
    )
    print(f"  Bucket:        {args.bucket}")
    print(f"  Files scanned: {format_count(files_scanned)}")
    print(f"  First event:   {format_event_time(first_event)}")
    print(f"  Last event:    {format_event_time(last_event)}")
    print()
    print_total_summary(total)
    print()
    print_usage_table(args.bucket, buckets)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
