# rpclat

Ping a list of JSON-RPC endpoints, time every call, and compare block heights so a lagging node shows up next to a healthy one. Every run is written to SQLite for later diffs.

```
python rpclat_cli.py endpoints.txt --samples 5
```

```
endpoint              ok   min    p50    p95        head   lag
local-geth             5   3.1    4.4    6.0    21883412     0
archive-eu             5  41.7   48.2   66.9    21883412     0
slow-rpc               4 910.2 1204.8 1500.3    21883390    22
```

## Endpoints file

One endpoint per line, `name url` or just `url`. Blank lines and `#` comments are skipped.

```
local-geth http://localhost:8545
http://localhost:8546
```

## Options

| flag | default | meaning |
| --- | --- | --- |
| `--samples N` | 5 | calls per endpoint |
| `--method` | `eth_blockNumber` | JSON-RPC method to call |
| `--timeout` | 5.0 | per-call timeout in seconds |
| `--db` | `rpclat.sqlite3` | sqlite file for run history |
| `--json` | off | machine-readable output |
| `--history` | off | print the last ten stored rows |

## Output

`ok` is the number of calls that answered, `errors` is the rest. `min`, `p50` and `p95` are milliseconds, measured around the HTTP round trip.

`lag` is the gap between an endpoint's head and the highest head in the run, so the freshest node is always `0`.

## How it works

Each call builds a JSON-RPC 2.0 body, posts it, and times it with `time.perf_counter()`. Replies are parsed for a `0x` block height; anything else leaves `head` empty and the row shows `-`.

## Layout

```
rpclat_probe.py       endpoint parsing, timing, summaries
rpclat_store.py       sqlite schema, inserts, recent rows
rpclat_cli.py         argparse front end and table printer
tests/test_probe.py   parsing, timing and storage tests
tests/test_cli.py     end-to-end runs with a stub transport
```

## Tests

```
python -m unittest discover -s tests -t .
```

## Limits

- HTTP POST only, one request at a time; there is no concurrency.
- Latency includes DNS and TCP setup, so first samples run high.
- Failed samples are counted, never retried.
- MIT licensed, see LICENSE.
