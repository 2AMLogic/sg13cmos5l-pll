# RECORD-005: the lock bench on the fleet's default profile (issue #54)

Exploratory. No spec row is claimed, ratified or changed. RECORD-002 stands.
Its four requests were run again, with the same decks, on the only fleet route
klt accepts for this PDK.

**All six starts finished, each as a job of its own, in 1697 to 1853 s: about
half of the 3600 s job bound.** Every graded number equals RECORD-002's.

## Why the requests changed

`testbench/gen.py` asked for `image_profile: simlong`, a 7000 s simulator
timeout, a 7200 s job bound and up to four starts per job. klt now refuses that
profile for `ihp-sg13cmos5l` before anything is submitted: `simlong` runs on an
image that does not carry this PDK. All four requests were refused
(`batch_image_profile_invalid`, `reports/lock-fleet-simlong-refused.err`). The
image that does carry the PDK has only the default profile, which kills a job
at 3600 s. A longer route is
[klayout-tools#12107](https://github.com/2AMLogic/klayout-tools/issues/12107).

| Request field | RECORD-002 | Now |
|---|---|---|
| `batch.image_profile` | `simlong` | not set |
| `batch.job_timeout_s` | 7200 | 3600 |
| `options.timeout_s` | 7000 | 3400 |
| `batch.max_units_per_job` | 4 | 1 |

Nothing else in a request changed. The decks and both local netlists are
byte-identical to RECORD-002's snapshots: 10 µs at a 100 ps maximum step, four
ngspice threads per start.

Each start is a job of its own because of the times in RECORD-002. Alone, a
start took 1708 to 1947 s. The three starts of `trim-code3` shared one job and
took 2687 to 2777 s each, a job time of 2791 s. That is 78 % of the 3600 s
bound, and a job killed there loses all three starts.

## Preflight

```sh
python3 sim/sg13cmos5l-pll-lock/testbench/gen.py "$work"     # a new directory
klt sim --batch-set "$work"/*/*.request.json --dry-run --format json
```

Client klt 0.10.19.dev196+g24795d255fd2, 2027-01-01. Exit status 0. The result
is `reports/lock-fleet-dry-run.json`: `status` `pass`, `submitted` 0, `refused`
0, no warnings. It plans six jobs for the six starts: three for `trim-code3`
and one for each other request.

## Fleet runs

`testbench/run.sh` submitted the four requests together at 20:11 UTC on
2027-01-01, at this commit's `gen.py`.

| Request | Start | Job | Instance | Launched (UTC) | Simulator (s) | Job (s) | Of the 3600 s bound |
|---|---|---|---|---|---|---|---|
| `trim-code3` | operating point | `klt-sim-2d39cae7a77de7e91c68b0c520cf` | c7i.4xlarge | 20:43:04 | 1697 | 1711 | 48 % |
| `trim-code3` | cold, ground | `klt-sim-2d39cae7a77de7e9932dabeaf7c6` | c6i.4xlarge | 20:27:48 | 1841 | 1853 | 51 % |
| `trim-code3` | cold, supply | `klt-sim-2d39cae7a77de7e9bddb55322949` | c7i.4xlarge | 21:37:13 | 1698 | 1710 | 48 % |
| `trim-code7-wrong` | operating point | `klt-sim-2a590ec8017a5f2dd74ba0cbdcc6` | c7i.4xlarge | 20:21:27 | 1719 | 1734 | 48 % |
| `rule-code2` | operating point | `klt-sim-261dcbec149b10a6d71951c3333a` | c7i.4xlarge | 20:23:18 | 1700 | 1747 | 49 % |
| `rule-code7-wrong` | operating point | `klt-sim-868c509c522fd5bb7ec9fb086d09` | c7i.4xlarge | 20:23:10 | 1684 | 1697 | 47 % |

Simulator time is the report's `runtime_s` and job time its `elapsed_seconds`.
Each job held one start, with a 3400 s simulator timeout inside a 3600 s job
bound, which is the fleet's ceiling. Every report gives
`environment.remote.image_profile` as `sim`, the default profile. Simulator:
ngspice 47, runner klt 0.10.0, client klt 0.10.19.dev196+g24795d255fd2.

All six returned `pass` with the informational diagnostic
`dc_homotopy_recovery`, as in RECORD-002. Each report also carries the client's
warnings that this runner did not confirm the model sections or the
`ngspice_init` lines; RECORD-004's reports carry the same ones.

The pass is archived by `testbench/collect.py` in
[`run-20270101-201121-dxKqR4/`](run-20270101-201121-dxKqR4/). The three
single-start reports state their bounds in `environment.remote.job_ceiling`. The
`trim-code3` report was merged by a re-attach (see the run history) and has
neither that field nor launch times; those are in its shard map,
`reports/lock-fleet-trim-code3-shards.json`.

## Results

The criterion is RECORD-002's, and so are the columns except the last.

| Run | Start | Verdict | Longest run / cycles | Lock time (µs) | Last 20: max \|Δf\|/f_ref | Static phase offset (% of T_ref) | Last 20: max \|phase\| / T_ref | f_CLK (MHz) | f_fb (MHz) | `vctrl` avg (min to max), 8 to 10 µs (V) | Same as RECORD-002 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| `trim-code3` | operating point | **locked** | 91 / 93 | 0.32 | 0.060 % | 1.85 | 1.89 % | 600.01 | 9.375 | 1.190 (1.169 to 1.299) | identical |
| `trim-code3` | cold, ground | **locked** | 79 / 93 | 1.60 | 0.059 % | 1.84 | 1.88 % | 600.01 | 9.375 | 1.190 (1.170 to 1.300) | identical |
| `trim-code3` | cold, supply | **locked** | 81 / 93 | 1.39 | 0.069 % | 1.84 | 1.90 % | 599.99 | 9.375 | 1.190 (1.169 to 1.301) | identical |
| `trim-code7-wrong` | operating point | **not locked** | 0 / 93 | none | 41.8 % | not locked | 20.42 % | 609.41 | 9.375 | 1.073 (-0.003 to 3.261) | identical |
| `rule-code2` | operating point | **locked** | 87 / 89 | 0.33 | 0.068 % | 3.63 | 3.68 % | 594.00 | 9.000 | 1.161 (1.141 to 1.269) | identical |
| `rule-code7-wrong` | operating point | **not locked** | 0 / 89 | none | 40.8 % | not locked | 21.28 % | 594.05 | 9.077 | 0.981 (-0.004 to 3.215) | identical |

The last column compares the verdict, every graded number and every `.meas`
value with `reports/verdicts-20261229.json`. Same decks and the same simulator
version, so equality is what should happen; it shows that the route changed
nothing in the measurement. Both wrong-code controls still fail to lock, and
`LOCK` never crossed 1.65 V in any run, as before.

## Run history

The fleet refused launches for capacity throughout the pass
(`batch_no_capacity`, limit `shared_vcpu_budget`). The six jobs were submitted
by 20:12 UTC and launched between 20:21 and 21:37. The cold start from the supply used up its
1800 s capacity wait; klt retried it once the other two `trim-code3` jobs had
finished, and it launched 85 minutes after submission. Six launches instead of
RECORD-002's four make such a wait more likely.

`run.sh` did not run to its end. The session that started it stopped it at
21:46 UTC, when five jobs were collected and the sixth was running
(`reports/lock-fleet-batch-set.json`: three requests `pass`, `trim-code3`
`set_interrupted`). The sixth job was not disturbed. Its report was collected,
and the `trim-code3` report merged, with

```sh
klt sim trim-code3/trim-code3.request.json --backend batch \
    --attach out/trim-code3/batch-shards.json -o out/trim-code3
```

So `run.sh`'s own grading step did not run in this pass. The verdicts are from
`collect.py`, which applies the same `lock.py` to the same four reports.

## Limits

The limits of RECORD-002 apply unchanged: nominal corner, one band, two N,
schematic only, ideal reference current.

The job times are one pass. Five instances were c7i.4xlarge and one
c6i.4xlarge, which was the slowest at 1853 s. The profile can also assign
m6i.4xlarge and m7i.4xlarge, where a start alone took 1729 to 1995 s of job
time in RECORD-002. So a start has had 1600 to 1900 s to spare before the job
bound. Nothing here measures how much of that a corner or an extracted netlist
would use.

## Reproduce

```sh
export PDK_ROOT=/path/to/pinned/IHP-Open-PDK
sim/sg13cmos5l-pll-lock/testbench/run.sh
# re-grade the archived reports
python3 sim/sg13cmos5l-pll-lock/testbench/lock.py \
    $(for r in trim-code3 trim-code7-wrong rule-code2 rule-code7-wrong; do
        echo "$r=sim/sg13cmos5l-pll-lock/records/run-20270101-201121-dxKqR4/reports/$r.sim.json.gz"; done)
```
