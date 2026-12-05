# Return Chain Audit

Return Chain Audit is a Python command-line tool for checking daily simple returns before using an equity-price panel in analysis. It compares each reported return with `current adjusted close / previous adjusted close - 1` for the same asset. It reports mismatches and ambiguous input rows in JSON with their source line numbers.

## Run the audit

Use Python 3.10 or later. The tool uses the standard library.

```sh
python audit_returns.py prices.csv
python audit_returns.py prices.csv --tolerance 0.00005
```

Save this synthetic data as `prices.csv` to try it. Returns use decimal notation, where `0.05` means 5%. The rows can appear in any order.

```csv
asset,date,adjusted_close,reported_return
DEMO,2026-01-05,100,
DEMO,2026-01-06,105,0.05
DEMO,2026-01-07,102,0.02
```

The report finds one `return_mismatch` on line 4. The return implied by the adjusted closes is about −2.86%. The default absolute tolerance is `0.0001`, or one basis point. An error equal to the tolerance is accepted.

The exit code is `0` when the audit finds no issues, `1` when it reports at least one issue, and `2` when it cannot process the input. A zero-comparison report gives no evidence about return agreement.

## How the checks work

- Rows are sorted by date within each asset. A comparison uses consecutive observed dates. Supply a trading calendar separately if missing sessions matter.
- The first usable price in a chain establishes its baseline. A duplicate asset-date or unusable price breaks the chain so the next usable price starts a fresh one.
- Use an adjustment convention consistent with the reported returns. The tool checks arithmetic consistency and has no independent market data for verifying the adjustment factors.

The prototype and synthetic example were developed with Codex assistance.
