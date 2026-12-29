# sg13cmos5l-loop-cap-spread

Small-signal loop stability over an assumed loop-filter capacitor spread, with
the extracted filter, plus a closed-loop transient check of the loop model
(issue #6). Results: `records/`. Scripts: `testbench/`. `pex/` holds the pinned
filter layout and its `klt pex` output; `tran/` the pre-registered transient
prediction. These benches use `klt sim` deck lists, not the `sim/harness` CLI.
