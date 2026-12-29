# jitter-method-known-case

The period-jitter method of
[DR-003](../../spec/decision-records/DR-003-period-jitter-supply-sensitivity-method.md)
on behavioural circuits with closed-form answers. No PDK is needed.

    python3 sim/jitter-method-known-case/testbench/run.py OUTDIR

It submits one `klt sim` deck list (backend from `$KLT_SIM_BACKEND`) and exits
non-zero if any check fails. On the batch fleet add `--wait-for-capacity 600`.
`--grade OUTDIR` re-grades a finished run. Expected values are in
`testbench/cases.py`; limits are in `testbench/run.py`.
