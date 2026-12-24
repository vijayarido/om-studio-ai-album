"""Minimal layered PSD writer (8-bit RGB, raw channel data).

Writes a real Photoshop document with editable layers: a background layer, one
RGBA layer per photo and a graphics overlay layer. Validated with psd-tools.
"""
from __future__ import annotations

import struct
from pathlib import Path

from PIL import Image


def _pascal_name(name: str) -> bytes:
    raw = (name or "Layer").encode("ascii", "replace")[:255]
    data = bytes([len(raw)]) + raw
    while len(data) % 4:
        data += b"\x00"
    return data


def _layer_channel_bytes(im: Image.Image):
    """Return (channel records list, channel payloads list)."""
    rgba = im.convert("RGBA")
    bands = rgba.split()  # R, G, B, A
    order = [(-1, bands[3]), (0, bands[0]), (1, bands[1]), (2, bands[2])]
    records, payloads = [], []
    for cid, band in order:
        raw = band.tobytes()
        records.append((cid, 2 + len(raw)))
        payloads.append(struct.pack(">H", 0) + raw)
    return records, payloads


def write_psd(path: str | Path, width: int, height: int, layers: list[dict], dpi: int = 300) -> Path:
    """Write layered PSD. Layers are given bottom -> top.

    Each layer: {"name": str, "left": int, "top": int, "image": PIL RGBA}.
    """
    path = Path(path)
    width, height = int(width), int(height)
    if not layers:
        raise ValueError("PSD needs at least one layer")
    w_in, h_in = float(width), float(height)

    # Header: 8BPS, version 1, 6 reserved bytes, channels, height, width, depth, mode.
    header = b"8BPS" + struct.pack(">H", 1) + b"\x00" * 6 + \
        struct.pack(">HIIHH", 3, height, width, 8, 3)

    # Colour mode data section (empty).
    color_mode = struct.pack(">I", 0)

    # Image resources: ResolutionInfo (0x03ED).
    res = struct.pack(">IHHIHH", int(dpi) << 16, 1, 1, int(dpi) << 16, 1, 1)
    res_block = b"8BIM" + struct.pack(">H", 0x03ED) + b"\x00\x00" + struct.pack(">I", len(res)) + res
    if len(res) % 2:
        res_block += b"\x00"
    resources = struct.pack(">I", len(res_block)) + res_block

    # Layer records + channel image data.
    records, payloads = [], []
    comp = Image.new("RGBA", (width, height), (0, 0, 0, 255))
    for layer in layers:
        im = layer["image"].convert("RGBA")
        lw, lh = im.size
        left, top = int(layer["left"]), int(layer["top"])
        if lw <= 0 or lh <= 0:
            continue
        ch_recs, ch_pays = _layer_channel_bytes(im)
        rec = struct.pack(">iiii", top, left, top + lh, left + lw)
        rec += struct.pack(">h", len(ch_recs))
        for cid, length in ch_recs:
            rec += struct.pack(">hI", cid, length)
        rec += b"8BIM" + b"norm"
        rec += struct.pack(">BBBB", 255, 0, 0, 0)  # opacity, clipping, flags, filler
        extra = struct.pack(">I", 0)  # layer mask data
        extra += struct.pack(">I", 0)  # blending ranges
        extra += _pascal_name(layer.get("name", "Layer"))
        rec += struct.pack(">I", len(extra)) + extra
        records.append(rec)
        payloads.extend(ch_pays)
        comp.alpha_composite(im, (left, top))

    layer_info = struct.pack(">h", len(records)) + b"".join(records) + b"".join(payloads)
    if len(layer_info) % 2:
        layer_info += b"\x00"
    # Outer "layer and mask information" length covers the layer-info block
    # (length prefix + data) and the global layer mask info (empty, 4 bytes).
    lm_body = struct.pack(">I", len(layer_info)) + layer_info + struct.pack(">I", 0)
    layer_and_mask = struct.pack(">I", len(lm_body)) + lm_body

    # Merged image data: raw RGB, planar.
    rgb = comp.convert("RGB")
    r, g, b = rgb.split()
    image_data = struct.pack(">H", 0) + r.tobytes() + g.tobytes() + b.tobytes()

    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "wb") as f:
        f.write(header)
        f.write(color_mode)
        f.write(resources)
        f.write(layer_and_mask)
        f.write(image_data)
    return path


def spread_layers_for_psd(rendered: dict) -> list[dict]:
    """Build PSD layer list (bottom -> top) from render_layers() output."""
    W, H = rendered["size"]
    layers = [{
        "name": "Background",
        "left": 0, "top": 0,
        "image": rendered["base"].convert("RGBA"),
    }]
    layers += rendered["photos"]
    gfx = rendered["graphics"]
    bbox = gfx.getbbox()
    if bbox:
        layers.append({
            "name": "Graphics - Text and Frames",
            "left": bbox[0], "top": bbox[1],
            "image": gfx.crop(bbox),
        })
    return layers
