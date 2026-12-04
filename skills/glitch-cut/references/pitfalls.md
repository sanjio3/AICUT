# glitch-cut — parameters and pitfalls

This file is the detailed version of SKILL.md, for the agent or developer who
needs to tune parameters deeply or change the implementation. SKILL.md only
covers when to use the skill and how; the detail lives here.

## Parameter table

Consistent with `python aicut.py params --effect glitch-cut`.

| key | default | range | step | affects | side effect |
|---|---|---|---|---|---|
| `tear` | 0.70 | 0.20–1.0 | 0.05 | `laplacian_var`, `V` | Block edge ≈ 8+22*tear px. Higher tear makes coarser blocks and a stronger tear but drops sharpness; 1.0 gives ~30px blocks. |
| `chroma` | 8 | 0–20 | 2 | `V`, `laplacian_var` | R/B horizontal separation. 0 keeps only the block tear; above ~14 the red/blue fringes start to cover detail. |
| `settle` | 0.28 | 0.10–0.60 | 0.02 | `dup_pct`, `motion_p50`, `laplacian_var` | Decay window in seconds. Short looks like a snap but can raise `dup_pct`; long leaves more corrupted frames per cut. |
| `shake` | 5 | 0–10 | 1 | `motion_p50`, `dup_pct` | Tremor amplitude in px on path B, scaled by the same decay. 0 disables it; above 6 is obvious and needs a wider overscan. |

Hardcoded, not tunable: scanline gap 6px / thickness 2px / `black@0.35`,
sweep band height 40px / `yellow@0.6` / speed 1800 px/s, `flags=neighbor`,
tremor frequencies 12Hz (cosine, x) and 9Hz (sine, y), overscan margin
`ceil(shake)+4` px, linear decay `max(0,1-T/settle)`, output `yuv420p`.

## Acceptance thresholds

Follow the metric names in `lib/qa.py`; global gates live in the root
`params.yaml` and are not changed by this skill.

- Brightness: `V` 100–160, `dark_pct < 2.0`, `bright_pct < 8.0`.
- Motion/duplication: `dup_pct < 6.0`.
- Sharpness: `laplacian_var` must be not below 80% and not above 250% of the
  same-material no-effect baseline (`--effects base`, identical shots). Pixel
  blocks push it down and scanlines push it up, so a one-sided bound is
  useless — report the measured share of the baseline.
- Always run the identical-shot `base` control and report baseline vs
  effected; absolute numbers alone cannot judge a corruption effect.

Measured result (`glitch10`, 5 glitch-cut shots, defaults):

| run | V | dark_pct | bright_pct | dup_pct | laplacian_var (baseline, share) | gate |
|---|---|---|---|---|---|---|
| `glitch10-base` (control) | 133.33 | 0.00% | 3.75% | 7.11% | 1197.3 (100%) | WARN |
| `glitch10` (effected, `shake=5`) | 131.90 | 0.00% | 2.50% | 5.02% | 1153.5 (96.3%) | PASS |

The base WARN is `dup_pct=7.11` (25→24fps material), not the effect; glitch
displacement masks repeated frames and lowers it to 5.02. `motion_p50` rises
7.43→7.78 from the tremor at `shake=5`. Audio MD5 identical; non-glitch
windows match the base at 48dB+ PSNR.

## Known pitfalls

- `blend` reads time as upper-case `T`; `enable` and `drawbox` / `rgbashift`
  use lower-case `t`. Using `T` in `enable` or `t` in `all_expr` silently
  freezes the decay to the first frame.
- `rgbashift` shift options are fixed integers on the 2018 build and the
  filter has no `c` option here (only `rh/rv/gh/gv/bh/bv/ah/av/edge`). So the
  corruption frame is static and only the blend weight decays.
- Hard pixel blocks come from `scale` down then up with `flags=neighbor`.
  Both sizes are constant per shot (derived from `tear`). A scale that changes
  size per frame raises "Frame size changed without reinit" on the old build.
- The band uses `mod(t*1800,ih-40)` so it is not clipped at the bottom edge.
  Keep it at or below ~6% of frame height and cap alpha at 0.6 or `bright_pct`
  can exceed the 8% gate.
- The tremor is a `crop` with a time-varying x/y offset on path B only. It
  needs an overscan: scale the frame to `w+2*pad, h+2*pad` first (pad =
  `ceil(shake)+4`) or the jittered crop exposes a black edge. Do not make the
  crop w/h time-dependent — the old build raises "Frame size changed without
  reinit"; only x/y may use `t`.
- The shake offset and the blend weight both multiply `max(0,1-t/settle)`, so
  the tremor reaches zero at the same instant the blend passes the untouched
  base through. If the shake did not carry this decay, the frame would jump
  when `enable` switches off.
- Use only legacy filters (`scale`, `rgbashift`, `drawgrid`, `drawbox`,
  `blend`, `format`). Do not use `zoompan` (duplicate frames) or
  `blend all_mode=screen` (raises U/V and tints the frame purple) — a plain
  `all_expr` weighted mix keeps chroma correct.
- Each filter was checked with `ffmpeg -h filter=<name>` before use. Local
  9.1 option names match the older build for these filters; that does not
  make newer filters safe to add.
- `split=2` must consume `[g]` and the final `blend` must output `[out]`;
  dropping either label fails the kernel contract.

## Current implementation boundary

The corruption is one fixed, pre-built B frame faded in and out by a single
global weight — not a physically simulated signal breakdown. There is no
per-scanline horizontal displacement (no `displace`/`geq` row jitter), no
progressive ramp-up before the cut, and no frame-to-frame randomisation of
the block layout: the same block pattern fades within every glitch-cut shot.
The sweep band moves once with `t` but its speed and colour are hardcoded.
`chroma` shifts red and blue in opposite horizontal directions only; there is
no vertical separation and no green shift. Decay is linear in `T`. It reads
neither `_assets` nor `_overlays`, `extra_inputs` is always empty, and there
is no material-level overlay. The no-effect baseline must be measured
separately with a `--effects base` run using identical shots.
