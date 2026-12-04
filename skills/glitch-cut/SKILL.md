---
name: aicut-glitch-cut
display_name: "信号故障转场"
display_name_en: "Glitch cut transition"
description: "Signal-glitch transition: at the head of a cut the frame tears into pixelated colour blocks with RGB channel separation, scanlines, a bright horizontal sweep band and a light tremor, then decays back to the clean picture, for a corrupted-video / signal-loss cut. This skill should be used when the user asks for 信号故障 / 故障转场 / 故障切换 / 马赛克撕裂 / 画面撕裂 / 信号中断 / 画面震动 / glitch cut / glitch transition / signal break / corrupted video. The tunable parameter table must be reported before rendering, and the user confirms before anything is rendered."
description_zh: "信号故障转场特效：在镜头切换的开头画面撕裂成像素色块，伴随 RGB 通道错位、扫描线、明亮的横向扫光带和轻微画面震动，随后衰减回干净画面，做出信号丢失 / 视频损坏的切换观感。当用户说信号故障、故障转场、故障切换、马赛克撕裂、画面撕裂、信号中断、画面震动、glitch cut、glitch transition、signal break、corrupted video 时使用。渲染前必须回传可调参数表，用户确认后才渲染。"
version: 0.1.0
author: Haaan327
api_version: 1
uses: []
agent_created: true
allowed-tools: Bash, Read, Write, Edit
triggers: ["信号故障", "故障转场", "故障切换", "马赛克撕裂", "画面撕裂", "信号中断", "glitch cut", "glitch transition", "signal break", "corrupted video"]
---

# Glitch cut

A pure-filter transition at the head of a shot. `split` sends the base frame
down two paths: path B is corrupted with coarse pixel blocks, RGB channel
separation, scanlines, a bright sweeping band and a light tremor; the two
paths are mixed by `blend` with a weight that starts at 1 at `t=0` and decays
to 0 at `t=settle`, then `enable` passes the untouched base frame through. The
tremor is on path B only and carries the same decay, so it fades out with the
rest of the corruption. The viewer sees a signal-loss tear that snaps back to
a clean, steady picture just after the cut. No overlay or audio material is
read; `extra_inputs` is always empty.

## When to use

Load this skill when the user says any of the words in `triggers`, or when
their request matches this effect. Load only this directory, do not read the
other skills.

## How to use

1. Run every command from the AICUT repository root (`$AICUT_ROOT`). Start
   with `python aicut.py params --effect glitch-cut` and report the parameter
   table to the user: current value, range, affected metrics, side effects.
2. After the user answers, write the effect name into the switch that
   actually enables it: `python aicut.py plan --run <id> --effects glitch-cut`
   (or mix it with `base` so only selected cut points tear).
3. `python aicut.py render --run <id>` to render, then
   `python aicut.py qa --run <id>` for the metrics.
4. Parameter meanings, acceptance thresholds, pitfalls and boundaries live in
   `references/pitfalls.md`; knob definitions live in `references/params.yaml`.

## Parameter table to report before rendering

Execute `python aicut.py params --effect glitch-cut` to get the merged
current values and report each one: current value, range, affected metrics,
side effects. Use defaults only when the user has not stated a preference.

- `tear` defaults to 0.70, range 0.20–1.0, step 0.05, affects `laplacian_var`
  / `V`. It sets the pixel-block size (`block ≈ 8 + 22*tear` px): higher tear
  makes coarser blocks and a stronger corruption; too high drops sharpness.
- `chroma` defaults to 8, range 0–20, step 2, affects `V` / `laplacian_var`.
  It is the horizontal RGB separation in pixels (`rh=+chroma, bh=-chroma`);
  0 disables the colour fringing while keeping the block tear.
- `settle` defaults to 0.28, range 0.10–0.60, step 0.02, affects `dup_pct` /
  `motion_p50` / `laplacian_var`. It is how long the tear takes to decay back
  to the clean frame; longer means more corrupted frames per cut.
- `shake` defaults to 5, range 0–10, step 1, affects `motion_p50` / `dup_pct`.
  It is the tremor amplitude in pixels on the corrupted path; 0 disables the
  shake, above 6 is obvious. The shake uses two incommensurate frequencies
  (12Hz cosine, 9Hz sine) and carries the same decay as the tear, so it
  disappears with it.

Hardcoded, not tunable: scanline gap 6px / thickness 2px / `black@0.35`,
sweep band height 40px / `yellow@0.6` / speed 1800 px/s, block scale via
`flags=neighbor`, tremor frequencies 12Hz/9Hz, overscan margin
`ceil(shake)+4` px, decay curve `max(0,1-T/settle)`, output `yuv420p`.

## Acceptance

After rendering run `python aicut.py qa --run <id>`. At least one brightness
and one sharpness metric:

- Brightness: `V` 100–160, `dark_pct < 2.0`, `bright_pct < 8.0`. The sweep
  band is bright, so watch `bright_pct` when `tear` is high.
- Motion/duplication: `dup_pct < 6.0`.
- Sharpness: `laplacian_var` is a two-sided band — not below 80% and not above
  250% of the same-material no-effect baseline. Pixel blocks push it down,
  scanlines push it up, so report the measured share and the baseline.
- Always run a no-effect control (`--effects base`, same shots) and report the
  baseline vs effected metrics; a corruption effect cannot be judged by its
  absolute numbers alone.

Measured result (`glitch10` / `glitch10-base`, 10s / 240 frames, 5
glitch-cut shots at cut points 0.58/2.42/5.21/7.08/8.46s, defaults above):

| run | V | dark_pct | bright_pct | dup_pct | laplacian_var (of baseline) | gate |
|---|---|---|---|---|---|---|
| `glitch10-base` (same shots, `base`) | 133.33 | 0.00% | 3.75% | 7.11% | 1197.3 (100%) | WARN |
| `glitch10` (effected, with `shake=5`) | 131.90 | 0.00% | 2.50% | 5.02% | 1153.5 (96.3%) | PASS |

`V` drops only 1.43; `bright_pct` falls because the short sweep band does not
push any frame over the 225 threshold. The base WARN is `dup_pct=7.11` from
25→24fps material, not the effect — the glitch/tremor displacement masks
repeated frames and lowers `dup_pct` to 5.02. `laplacian_var` sits at 96.3% of
the baseline, inside the 80%–250% band. `motion_p50` rises 7.43→7.78 from the
tremor at `shake=5` — the quantitative trace of the shake; the rest of the
metrics barely move. Audio MD5 is identical between the runs; non-glitch
windows match the base at 48dB PSNR or better.

## Known pitfalls

- `blend` expression time is the upper-case `T` (seconds); the `enable`
  expression and `drawbox` / `rgbashift` use lower-case `t`. Mixing them up
  silently freezes the decay.
- `rgbashift` shift options (`rh/rv/gh/gv/bh/bv`) are fixed integers, not
  per-frame expressions on the 2018 build, and it has no `c` option here.
  Consequently the corruption elements are static and only the blend weight
  decays with time.
- Coarse pixels come from `scale` down then up with `flags=neighbor`; the
  intermediate size must be an integer divisor-friendly value, so it is
  derived from `tear` as `1280 / block`. A dynamic scale that changes size
  per frame raises "Frame size changed without reinit" on the old build —
  keep both scale sizes constant per shot.
- Keep the sweep band at or below ~6% of frame height (40px at 720p) and cap
  its alpha, or `bright_pct` climbs above the 8% gate.
- Every filter was checked against `ffmpeg -h filter=<name>` before use. Use
  only legacy filters (`scale`, `rgbashift`, `drawgrid`, `drawbox`, `blend`,
  `eq` if needed, `format`); avoid `zoompan` (duplicate frames) and
  `blend all_mode=screen` (raises U/V and tints the frame purple) — use a
  plain `all_expr` weighted mix instead.
- The effect only touches the head of a shot. To tear only at selected cut
  points, set those shots to `glitch-cut` and the rest to `base` in the plan.
- Full detail lives in `references/pitfalls.md`.

## Current implementation boundary

The corruption is a fixed, pre-built B frame faded in and out by one global
weight; it is not a physically simulated signal breakdown. There is no
horizontal line-displacement per scanline (no `displace`/`geq` row jitter),
no progressive ramp-up before the cut, and no frame-to-frame randomisation of
the block layout — the same block pattern fades within every glitch-cut shot.
The sweep band moves once with `t` but its speed and colour are hardcoded.
`chroma` shifts red and blue in opposite horizontal directions only; there is
no vertical separation and no green shift. The decay is linear in `T`. It
reads neither `_assets` nor `_overlays`, `extra_inputs` is always empty, and
there is no material-level overlay. The no-effect baseline must be measured
separately with a `--effects base` run using identical shots.
