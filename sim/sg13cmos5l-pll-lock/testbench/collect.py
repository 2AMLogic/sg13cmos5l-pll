#!/usr/bin/env python3
"""Archive one run.sh pass under records/run-<workdir name>/.

    python3 collect.py <workdir> NAME=REPORT [NAME=REPORT ...]

Check the report's circuit against the deck, local netlists and locked sibling
inputs. Grade the staged copies with lock.py before publishing the whole record.
"""
import argparse
import gzip
import hashlib
import itertools
import json
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path

from gen import LOCAL_NETLISTS, PINNED_NETLISTS

BENCH = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BENCH.parent))
from harness import reuse  # noqa: E402


def request_identity(request):
    """klt's measurement-definition digest, when present in the report."""
    fields = {k: v for k, v in request.items()
              if k not in ("corners", "exclude", "backend", "remote", "batch")}
    options = dict(fields.pop("options", None) or {})
    options.pop("require_pdk_match", None)
    if options:
        fields["options"] = options
    if isinstance(fields.get("measurements"), list):
        fields["measurements"] = [{k: v for k, v in m.items() if k != "on_unreached"}
                                  if isinstance(m, dict) else m
                                  for m in fields["measurements"]]
    data = json.dumps(fields, sort_keys=True, separators=(",", ":")).encode()
    return "sha256:" + hashlib.sha256(data).hexdigest()


def corner_key(process, temperature, supply, params):
    return (process, temperature, tuple(sorted(supply.items())), tuple(sorted(params.items())))


def check_corners(name, request, rows):
    """One report row per requested operating condition, counting repeats.

    Neither the deck hash nor `request_identity` covers these.
    """
    corners = request["corners"]
    unsupported = sorted(set(corners) - {"process", "temperature_c", "params"})
    if unsupported:
        raise ValueError(f"{name}: cannot check request corner keys {unsupported}")
    params = corners.get("params", {})
    wanted = Counter(
        corner_key(process["name"], temperature, {}, dict(zip(params, values)))
        for process, temperature, *values in itertools.product(
            corners["process"], corners["temperature_c"], *params.values()))
    got = Counter(corner_key(row["process"], row["temperature_c"], row["supply_v"],
                             row["params"]) for row in rows)
    if wanted != got:
        def describe(keys):
            return [f"{process} {temperature}C {dict(supply) or ''} {dict(values)}"
                    for process, temperature, supply, values in keys.elements()]
        raise ValueError(f"{name}: report corner rows differ from the request: "
                         f"missing {describe(wanted - got)}, "
                         f"not requested {describe(got - wanted)}")


def stage_run(stage, source, report_path, pins):
    name = source.name
    report = report_path.read_bytes()
    if report_path.suffix == ".gz":
        report = gzip.decompress(report)
    parsed = json.loads(report)
    environment = parsed["environment"]
    request_bytes = (source / f"{name}.request.json").read_bytes()
    request = json.loads(request_bytes)
    if request.get("netlist") != "tb.sp":
        raise ValueError(f"{name}: request must reference tb.sp")
    if ("request_identity" in environment
            and environment["request_identity"] != request_identity(request)):
        raise ValueError(f"{name}: report request_identity differs from the request")
    check_corners(name, request, parsed.get("corners") or [])

    deck = (source / "tb.sp").read_bytes()
    deck_hash = hashlib.sha256(deck).hexdigest()
    if environment.get("netlist_sha256") != deck_hash:
        raise ValueError(f"{name}: report netlist_sha256 differs from tb.sp")
    local = {file: (source / file).read_bytes() for file in LOCAL_NETLISTS}
    # klt reports the deck first, then includes in discovery order. Paths can
    # be redacted on the fleet. The generator writes these includes in order.
    expected = {"tb.sp": deck_hash}
    for pin in pins:
        path = source / Path(pin.path).name
        reuse.verify(pin, path.read_bytes(), path)
        expected[path.name] = pin.sha256
    expected.update({file: hashlib.sha256(data).hexdigest() for file, data in local.items()})
    closure = environment.get("netlist_closure")
    if not isinstance(closure, list) or len(closure) != len(expected):
        raise ValueError(f"{name}: expected {len(expected)} entries in report netlist_closure")
    for (file, digest), entry in zip(expected.items(), closure):
        if not isinstance(entry, dict) or entry.get("sha256") != digest:
            raise ValueError(f"{name}: report netlist_closure hash differs for {file}")

    target = stage / "reports" / f"{name}.sim.json.gz"
    target.write_bytes(gzip.compress(report, mtime=0))
    (stage / "reports" / f"{name}.request.json").write_bytes(request_bytes)
    snapshots = stage / "netlist-snapshots"
    (snapshots / f"{name}.tb.spice").write_bytes(deck)
    for file, data in local.items():
        (snapshots / f"{name}.{file}").write_bytes(data)
    return target


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("work", type=Path)
    parser.add_argument("reports", nargs="+", metavar="NAME=REPORT")
    parser.add_argument("--window", action="append", default=[], metavar="NAME=SECONDS")
    parser.add_argument("--fref", action="append", default=[], metavar="NAME=HZ")
    args = parser.parse_args()
    runs = {}
    for item in args.reports:
        name, sep, path = item.partition("=")
        if not sep or not path or not name or Path(name).name != name or name == "..":
            parser.error(f"expected NAME=REPORT with a single run name, got {item!r}")
        if name in runs:
            parser.error(f"duplicate run name {name!r}")
        runs[name] = Path(path)
    flags = []
    for flag, overrides in (("--window", args.window), ("--fref", args.fref)):
        for value in overrides:
            if value.partition("=")[0] not in runs:
                parser.error(f"{flag} {value!r} does not name a collected run")
            flags.extend((flag, value))

    work = args.work.resolve()
    archive = BENCH / "records"
    record = archive / f"run-{work.name}"
    entries = reuse.lock_entries()
    pins = [entries[path] for path in PINNED_NETLISTS]
    archive.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".collect-", dir=archive) as tmp:
        stage = Path(tmp) / "record"
        (stage / "reports").mkdir(parents=True)
        (stage / "netlist-snapshots").mkdir()
        collected = []
        for name, report in runs.items():
            target = stage_run(stage, work / name, report, pins)
            collected.append(f"{name}={target}")
        verdicts = stage / "reports/verdicts.json"
        output = subprocess.check_output([sys.executable, BENCH / "testbench/lock.py",
                                          *collected, *flags, "-o", verdicts])
        if record.exists():
            raise FileExistsError(f"{record} already exists")
        # Same filesystem. A concurrent rename cannot replace a nonempty record.
        stage.rename(record)
    print(f"Archived {record}", file=sys.stderr)
    sys.stdout.buffer.write(output)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as exc:
        sys.exit(f"collect: {exc}")
