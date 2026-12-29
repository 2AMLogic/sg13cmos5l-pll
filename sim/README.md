# sim

Testbenches and PVT corner results (ngspice). `harness/` carries the generic
sim-harness-core (see [harness/README.md](harness/README.md)), extended for
SG13CMOS5L: per-family corner libraries (`mos_*`, `res_*`, `cap_*`), OSDI
preload, a dropped-model check and hash-locked sibling netlists.

## Pins

| File | Pins |
|---|---|
| `toolchain.json` | IHP-Open-PDK commit `f7bca32694fe3d58be0cc7d9df4b9f5db7161a14`, ngspice >= 46, Python >= 3.10 |
| `pdk.json` | the corner libraries and OSDI objects the decks load |
| `../reuse.lock.json` | the six sub-block netlists, their schematics and symbols, plus the VCO layout inputs of `sg13cmos5l-vco-range` (SHA-256), at one `sg13g2-pll` commit |

The PDK commit is the one the siblings use, so numbers are comparable with
`sg13g2-pll` records. The newer `v.0.4.0` release also ships CMOS5L and was not
adopted: moving would change the models under every reference number, and no
result here needs it yet. ngspice 46 is the oldest major a sibling has verified
with OSDI; the distro's ngspice 42 cannot load these objects.

## Cold start

1. Combined PDK tree. `ihp-sg13cmos5l` needs its sibling `ihp-sg13g2`: in git,
   the MOS and resistor corner files and several Verilog-A directories are
   symlinks into it.

   ```sh
   git init IHP-Open-PDK && cd IHP-Open-PDK
   git remote add origin https://github.com/IHP-GmbH/IHP-Open-PDK
   git sparse-checkout set ihp-sg13g2/libs.tech/{verilog-a,ngspice} \
                           ihp-sg13cmos5l/libs.tech/{verilog-a,ngspice}
   git fetch --depth 1 --filter=blob:none origin f7bca32694fe3d58be0cc7d9df4b9f5db7161a14
   git checkout FETCH_HEAD
   export PDK_ROOT=$PWD
   ```

2. OSDI objects, with the PDK's own script and `openvaf-r` on `PATH`:

   ```sh
   cd $PDK_ROOT/ihp-sg13cmos5l/libs.tech/verilog-a && bash openvaf-compile-va.sh
   ```

   The harness bootstrap was verified on Linux x86_64 with OpenVAF-Reloaded `v24.0.1mob`
   (`openvaf-r-v24.0.1mob-linux-x86_64.tar.gz`, SHA-256
   `3297e32f68becf5e0d4709d7f731d7d26f87f88dc136041334677d3ab36279e3`). That
   build also needs `libLLVM.so.21.1` on `LD_LIBRARY_PATH`; the checksum-pinned
   `.deb` is listed in `sg13g2-bandgap` `sim/tools/build-osdi.sh`.

   For the bias-trim runs, use OpenVAF-Reloaded `v24.0.2mob`. The Linux archive
   `openvaf-r-v24.0.2mob-linux-x86_64.tar.gz` has SHA-256
   `b12b7b1726d103e18c2588c3a1f91f8475cf03df8a3bde14d919797d221e3110`.
   Its binary requires `libLLVM.so.18.1` and targets the build host's CPU by
   default. [Compiler release](https://github.com/OpenVAF/OpenVAF-Reloaded/releases/tag/v24.0.2mob).

   The bias-trim records used the same four OSDI objects. Each report lists
   their SHA-256 hashes in `environment.osdi_preload`.
   [First-sizing DC run](sg13cmos5l-bias-trim/records/20261228-224900-5679548.md) ·
   [Final DC runs](sg13cmos5l-bias-trim/records/20261228-231800-ce4b8a0.md) ·
   [Monte Carlo and startup runs](sg13cmos5l-bias-trim/records/20261229-140923-c2f7f02.md).

3. Sub-block netlists and VCO layout inputs (into the git-ignored `sim/build/reuse/`; `--from-clone
   <dir>` reads a local `sg13g2-pll` clone instead of GitHub):

   ```sh
   python3 sim/tools/fetch-reuse.py
   ```

The harness finds the tree through `PDK_ROOT`, `SG13CMOS5L_PDK_PATH` or the
usual prefixes. It reads the revision from `SOURCES`, `.pdk-revision`, an
artifact-store `.pdk-store.json`, or the checkout's git HEAD. A git checkout
with uncommitted changes to tracked files reports `<HEAD>-dirty` and fails the
pin check; the untracked OSDI objects do not count.

## Run

From the repo root:

```sh
python3 -m sim.harness.cli run sim/sg13cmos5l-vco-smoke --no-write   # smoke
python3 -m unittest discover -s sim/tests -t .                       # tests
```

A recorded run of the smoke covers one point, so it needs `--subset-reason`.
Never pass `--allow-toolchain-drift` for evidence. Points run single-threaded by
default: on a loaded host, ngspice's OpenMP threading took this circuit from
about 5 s to past the 300 s timeout.
