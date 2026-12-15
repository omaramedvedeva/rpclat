"""Latency and freshness probes for JSON-RPC endpoints."""

import json
import statistics
import time
import urllib.error
import urllib.request

DEFAULT_METHOD = "eth_blockNumber"
DEFAULT_TIMEOUT = 5.0


class ProbeError(Exception):
    """Raised when an endpoint is unreadable or returns a broken payload."""


def load_endpoints(path):
    """Read an endpoints file into a list of (name, url) pairs."""
    pairs = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split()
        if len(parts) == 1:
            pairs.append((parts[0], parts[0]))
        elif len(parts) == 2:
            pairs.append((parts[0], parts[1]))
        else:
            raise ProbeError("bad endpoint line: {0!r}".format(raw))
    if not pairs:
        raise ProbeError("endpoints file is empty")
    return pairs


def build_payload(method=DEFAULT_METHOD, params=None, req_id=1):
    """Build a JSON-RPC 2.0 request body."""
    return {"jsonrpc": "2.0", "id": req_id, "method": method, "params": params or []}


def http_fetch(url, payload, timeout=DEFAULT_TIMEOUT):
    """POST one payload and decode the JSON reply."""
    body = json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(
        url, data=body, headers={"Content-Type": "application/json"}
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.loads(response.read().decode("utf-8"))
    except (urllib.error.URLError, OSError, ValueError) as exc:
        raise ProbeError(str(exc)) from exc


def _percentile(values, fraction):
    """Nearest-rank percentile over a list of floats."""
    if not values:
        return 0.0
    ordered = sorted(values)
    index = min(len(ordered) - 1, int(round(fraction * (len(ordered) - 1))))
    return ordered[index]


def _head_from(reply):
    """Pull a block height out of a JSON-RPC reply, if present."""
    if not isinstance(reply, dict):
        return None
    result = reply.get("result")
    if isinstance(result, str) and result.startswith("0x"):
        try:
            return int(result, 16)
        except ValueError:
            return None
    if isinstance(result, int):
        return result
    return None


def measure(fetch, url, samples=5, method=DEFAULT_METHOD, timeout=DEFAULT_TIMEOUT):
    """Time a batch of calls against a single endpoint."""
    latencies = []
    errors = []
    head = None
    for index in range(samples):
        payload = build_payload(method, [], index + 1)
        started = time.perf_counter()
        try:
            reply = fetch(url, payload, timeout)
        except ProbeError as exc:
            errors.append(str(exc))
            continue
        latencies.append((time.perf_counter() - started) * 1000.0)
        head = _head_from(reply) or head
    return {
        "url": url,
        "samples": samples,
        "latencies_ms": latencies,
        "errors": errors,
        "head": head,
    }


def summarize(run, reference_head=None):
    """Reduce a raw run to the numbers that end up in the table."""
    latencies = run["latencies_ms"]
    ok = len(latencies)
    summary = {
        "ok": ok,
        "errors": run["samples"] - ok,
        "min_ms": round(min(latencies), 2) if ok else 0.0,
        "p50_ms": round(statistics.median(latencies), 2) if ok else 0.0,
        "p95_ms": round(_percentile(latencies, 0.95), 2) if ok else 0.0,
        "head": run["head"],
        "lag": None,
    }
    if reference_head is not None and run["head"] is not None:
        summary["lag"] = max(0, reference_head - run["head"])
    return summary
