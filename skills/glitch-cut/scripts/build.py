# -*- coding: utf-8 -*-
"""Pure function: build(shot, params, caps) -> (extra_inputs, filter_chain_lines).

Glitch cut: split the base frame, corrupt path B with pixel blocks + RGB
separation + scanlines + a bright sweep band + a light tremor, and blend A/B
with a weight that decays from 1 to 0 over `settle` seconds after the shot
head. The tremor is on path B only and carries the same decay, so it fades
with the corruption. After that window `enable` passes the untouched base
frame through.

Contract: base chain outputs [g], last line must output [out]. No disk writes,
no processes, no global config. All filters are legacy-build compatible.
"""
import math
from typing import Any, Dict, List, Tuple

# Frame geometry is fixed by the project; these are fallback values used only
# when build() is called outside the kernel (e.g. validate-effect).
W, H = 1280, 720


def build(shot: Dict[str, Any], params: Dict[str, Any],
          caps: Dict[str, Any]) -> Tuple[List[str], List[str]]:
    geom = params.get("_geom") or {}
    w = int(geom.get("w", W))
    h = int(geom.get("h", H))

    tear = float(params.get("tear", 0.70))
    chroma = int(params.get("chroma", 8))
    settle = max(0.04, float(params.get("settle", 0.28)))
    shake = max(0.0, float(params.get("shake", 5.0)))

    # Block edge length in pixels; coarser as tear rises. Downscale to a grid
    # then upscale with neighbour so each source pixel becomes a hard block.
    block = max(4, int(round(8.0 + 22.0 * tear)))
    dw = max(2, w // block)
    dh = max(2, h // block)

    # blend reads time as upper-case T; enable / crop / drawbox / rgbashift
    # use lower-case t. The shake lives only on path B and is multiplied by
    # the same linear decay, so it fades out with the rest of the corruption.
    decay = "max(0,1-T/%.4f)" % settle
    decay_t = "max(0,1-t/%.4f)" % settle
    en = "lt(t,%.4f)" % settle

    # Two incommensurate frequencies give an irregular tremor instead of a
    # clean oscillation. Overscan by `pad` so the crop never exposes an edge.
    pad = int(max(4, math.ceil(shake)) + 4)
    ow, oh = w + 2 * pad, h + 2 * pad
    sx = "%d+%.1f*cos(%.4f*t)*%s" % (pad, shake, 2 * math.pi * 12.0, decay_t)
    sy = "%d+%.1f*sin(%.4f*t)*%s" % (pad, shake, 2 * math.pi * 9.0, decay_t)

    fx_chain = (
        # Overscan first so the jittered crop has margin, then pixel blocks,
        # R/B split, scanlines and one bright horizontal band sweeping down.
        "scale=%d:%d:flags=lanczos,"
        "crop=%d:%d:x='%s':y='%s',"
        "scale=%d:%d:flags=neighbor,scale=%d:%d:flags=neighbor,"
        "rgbashift=rh=%d:bh=-%d,"
        "drawgrid=width=iw:height=6:thickness=2:color=black@0.35,"
        "drawbox=x=0:y='mod(t*1800,ih-40)':w=iw:h=40:color=yellow@0.6:t=fill,"
        "format=yuv420p[B]"
        % (ow, oh, w, h, sx, sy, dw, dh, w, h, chroma, chroma)
    )

    lines = [
        "[g]split=2[base][fx]",
        "[fx]" + fx_chain,
        # A*(1-decay)+B*decay: 1 at t=0 (full tear), 0 at t=settle (clean).
        "[base][B]blend=all_expr='A*(1-%s)+B*%s':enable='%s',"
        "format=yuv420p[out]" % (decay, decay, en),
    ]
    return [], lines
