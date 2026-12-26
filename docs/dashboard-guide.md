# DNS Analyzer dashboard

Start the dashboard from the active project with `bash scripts/start_dashboard.sh`.
The existing results directory stays local. No sample data is installed by the update.

## Explore saved results

Overview allows navigation to four experiments. It shows a single selected run.
Filter a standard run by worker count or server before comparing transport medians.
The recorded DoH client label distinguishes an unspecified socket setting from explicit off.
Results Explorer separates standard, network cache, server cache, matched, single-worker
DoH and under-load DoH records. Use the failed-request filter to inspect missing responses.
A replay illustrates stored query outcomes. It sends no new queries.

## Make a matched comparison

With the local fixture on 15353 and AdGuard Home running, run the smoke check and choose
03 → Matched protocols → 100 queries → 4 rounds. Use one benchmark at a time.
The same task is available from the shell. Run it once by either route.

```bash
python -m edns_analyzer.cli smoke --config config/fixture-single.yaml
python -m edns_analyzer.matched --count 100 --rounds 4
python scripts/export_evaluation.py
```

The export reads the latest matched run even if it is incomplete. To choose a specific
run use `--run RUN_ID`. Each CSV contains 36 aggregate rows, the run ID, rounds and
queries per batch. No raw names, usernames, host paths or certificate files are copied.
Existing exports with different data are preserved. The export is stored separately in
`results/exports/`. UDP is measured once per level per round. Each worker level has
nine measured cases and four rounds, giving 14,400 attempts overall.

## Read the checks

The dashboard withholds matched and DoH charts on incomplete or inconsistent data.
It recomputes the median, nearest-rank P95 and completed queries per batch second.
The strict comparisons require all queries to succeed. A rejected run stays available
for troubleshooting and must be reported when discussing reliability. The strict
comparison alone cannot estimate failure probability. Standard run completion includes
failures. Cache contrasts only use verified groups. Missing or ambiguous batch timings
leave rates unavailable for standard server and concurrency comparisons.

Use the explicit off/on pair in 04 to study the socket option. Default vs NODELAY in
03 also changes the client path. Cache hits in 03 and 04 have no separate verification.
See [the evaluation protocol](final-evaluation.md) and [cache setup](cache-and-connections.md).
