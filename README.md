# Codex Token Usage

`codex_token_usage.py` reads local Codex session JSONL logs and summarizes token usage.

By default it scans:

```bash
/home/victor/.codex/sessions
```

## Usage

Show the most recent 7 days, grouped by day:

```bash
python3 codex_token_usage.py
```

Show a single day:

```bash
python3 codex_token_usage.py --day 2026-06-18
```

Show a single month, grouped as one monthly row:

```bash
python3 codex_token_usage.py --month 2026-06 --bucket month
```

Show a custom date range, grouped by day:

```bash
python3 codex_token_usage.py --start 2026-06-01 --end 2026-06-18
```

Show a custom time range:

```bash
python3 codex_token_usage.py --start 2026-06-18T15:00:00 --end 2026-06-18T15:12:00
```

Show a custom range grouped by month:

```bash
python3 codex_token_usage.py --start 2026-06-01 --end 2026-06-18 --bucket month
```

Use a different Codex sessions directory:

```bash
python3 codex_token_usage.py --sessions-dir /path/to/.codex/sessions
```

Use a different timezone for date boundaries:

```bash
python3 codex_token_usage.py --timezone UTC
```

## Date And Time Formats

`--day` uses:

```text
YYYY-MM-DD
```

`--month` uses:

```text
YYYY-MM
```

`--start` and `--end` accept local dates:

```text
YYYY-MM-DD
```

They also accept local date-times:

```text
YYYY-MM-DDTHH:MM:SS
```

They can also include an explicit timezone offset:

```text
YYYY-MM-DDTHH:MM:SS+08:00
```

When no timezone offset is included, the script uses `--timezone`, which defaults to `Asia/Taipei`.

For date-only ranges, `--start 2026-06-01` means `2026-06-01T00:00:00`, and `--end 2026-06-18` means the end of that local day.

## Output Format

The output is human-readable:

```text
Codex Token Usage

Report
  Timezone:      Asia/Taipei
  Range:         2026-06-18T00:00:00+08:00 -> 2026-06-18T23:59:59+08:00
  Bucket:        day
  Files scanned: 19
  First event:   2026-06-18T15:01:15+08:00
  Last event:    2026-06-18T15:11:41+08:00

Total Usage
  Total tokens:        619,762
  Input tokens:        609,891
  Cached input tokens: 491,520
  Output tokens:       9,871
  Reasoning tokens:    683
  Token events:        20

Day Breakdown
  Day         Total    Input    Cached Input  Output  Reasoning  Events
  ----------  -------  -------  ------------  ------  ---------  ------
  2026-06-18  619,762  609,891       491,520   9,871        683      20
```

Fields:

- `Total tokens`: total tokens reported by Codex.
- `Input tokens`: input tokens.
- `Cached input tokens`: cached input tokens.
- `Output tokens`: output tokens.
- `Reasoning tokens`: reasoning output tokens.
- `Token events`: number of `token_count` events included.
- `Day Breakdown` or `Month Breakdown`: grouped rows based on `--bucket`.

## Notes

The script sums `last_token_usage` from Codex `token_count` events. It does not estimate usage from text length.

Only events inside the selected time range are included.
