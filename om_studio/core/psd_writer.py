"""Layered PSD writer (8-bit RGB, group sections, Unicode names, ZIP channels).

Writes a real Photoshop document that can be edited layer by layer:

* each layer can belong to a named group ("Photos", "Overlays", "Text"),
* layer names keep Unicode text (Hindi, Gujarati filenames) via a 'luni' block,
* layer channel pixels are ZIP compressed (supported by Photoshop CS and
  later, and by psd-tools), with a raw fallback when ZIP is not smaller,
* the merged composite image is stored raw for maximum reader compatibility.

Layers are given bottom -> top. Validated with psd-tools.
"""
from __future__ import annotations

import struct
import zlib
from pathlib import Path

from PIL import Image

_FLAG_VISIBLE = 0x08
_FLAG_GROUP = 0x18
_ZIP_LEVEL = 3


def _pascal_name(name: str) -> bytes:
    raw = (name or "Layer").encode("ascii", "replace")[:255]
    data = bytes([len(raw)]) + raw
    while len(data) % 4:
        data += b"\x00"
    return data


def _tagged_block(key: bytes, data: bytes) -> bytes:
    """One additional layer information block: 8BIM + key + length + data."""
    out = b"8BIM" + key + struct.pack(">I", len(data)) + data
    if len(data) % 2:
        out += b"\x00"
    return out


def _luni_block(name: str) -> bytes:
    """Unicode layer name block ('luni')."""
    text = (name or "Layer")[:255]
    utf16 = text.encode("utf-16-be")
    data = struct.pack(">I", len(utf16) // 2) + utf16
    while len(data) % 4:
        data += b"\x00"
    return _tagged_block(b"luni", data)


def _lsct_block(kind: int, blend: bytes | None = None) -> bytes:
    """Section divider block ('lsct'): 1 open folder, 3 bounding divider."""
    data = struct.pack(">I", kind)
    if blend:
        data += b"8BIM" + blend
    return _tagged_block(b"lsct", data)


def _encode_band(raw: bytes) -> bytes:
    """Compression word + channel bytes (ZIP when smaller, else raw)."""
    packed = zlib.compress(raw, _ZIP_LEVEL)
    if len(packed) < len(raw):
        return struct.pack(">H", 2) + packed
    return struct.pack(">H", 0) + raw


def _layer_channel_bytes(im: Image.Image):
    """Return (channel records list, channel payloads list)."""
    rgba = im.convert("RGBA")
    bands = rgba.split()  # R, G, B, A
    order = [(-1, bands[3]), (0, bands[0]), (1, bands[1]), (2, bands[2])]
    records, payloads = [], []
    for cid, band in order:
        payload = _encode_band(band.tobytes())
        records.append((cid, len(payload)))
        payloads.append(payload)
    return records, payloads


def _lyid_block(uid: int) -> bytes:
    """Unique layer id block ('lyid')."""
    return _tagged_block(b"lyid", struct.pack(">I", int(uid)))


def _layer_record(name: str, top: int, left: int, bottom: int, right: int,
                  ch_recs, blend: bytes = b"norm", opacity: int = 255,
                  flags: int = _FLAG_VISIBLE, blocks: bytes = b"", uid: int = 0) -> bytes:
    rec = struct.pack(">iiii", top, left, bottom, right)
    rec += struct.pack(">h", len(ch_recs))
    for cid, length in ch_recs:
        rec += struct.pack(">hI", cid, length)
    rec += b"8BIM" + blend
    rec += struct.pack(">BBBB", int(opacity), 0, flags, 0)
    extra = struct.pack(">I", 0)  # layer mask data (none)
    extra += struct.pack(">I", 0)  # blending ranges
    extra += _pascal_name(name)
    extra += _luni_block(name)
    if uid:
        extra += _lyid_block(uid)
    extra += blocks
    while len(extra) % 4:
        extra += b"\x00"
    return rec + struct.pack(">I", len(extra)) + extra


def _group_marker(name: str, kind: int, blend: bytes, payload: bytes, length: int, uid: int = 0):
    """Folder open marker (kind=1) or bounding divider (kind=3), no pixels."""
    rec = _layer_record(name, 0, 0, 0, 0, [(-1, length), (0, length), (1, length), (2, length)],
                        blend=blend, opacity=255, flags=_FLAG_GROUP,
                        blocks=_lsct_block(kind, blend if kind == 1 else None), uid=uid)
    return rec, [payload] * 4


def _flatten_layers(layers: list[dict]):
    """Yield record groups bottom -> top, wrapping consecutive layers in a group."""
    i = 0
    n = len(layers)
    empty = struct.pack(">H", 0)  # raw, zero bytes of pixel data
    while i < n:
        group = str(layers[i].get("group") or "")
        if not group:
            yield [layers[i]]
            i += 1
            continue
        j = i
        while j < n and str(layers[j].get("group") or "") == group:
            j += 1
        yield [{"__marker__": ("</Layer group>", 3, b"norm")}] + layers[i:j] + \
            [{"__marker__": (group, 1, b"pass")}]
        i = j


def write_psd(path: str | Path, width: int, height: int, layers: list[dict], dpi: int = 300) -> Path:
    """Write a layered PSD. Layers are given bottom -> top.

    Each layer: {"name": str, "left": int, "top": int, "image": PIL RGBA,
                 "group": optional str}.
    Consecutive layers with the same non-empty "group" become one PSD folder.
    """
    path = Path(path)
    width, height = int(width), int(height)
    if not layers:
        raise ValueError("PSD needs at least one layer")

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
    comp = Image.new("RGB", (width, height), (255, 255, 255))
    empty_payload = struct.pack(">H", 0)
    uid = 0
    for item in _flatten_layers(layers):
        for layer in item:
            uid += 1
            marker = layer.get("__marker__")
            if marker:
                rec, pays = _group_marker(marker[0], marker[1], marker[2],
                                          empty_payload, len(empty_payload), uid=uid)
                records.append(rec)
                payloads.extend(pays)
                continue
            im = layer["image"].convert("RGBA")
            lw, lh = im.size
            left, top = int(layer["left"]), int(layer["top"])
            if lw <= 0 or lh <= 0:
                continue
            ch_recs, ch_pays = _layer_channel_bytes(im)
            rec = _layer_record(layer.get("name", "Layer"), top, left, top + lh, left + lw,
                                ch_recs, opacity=int(layer.get("opacity", 255)), uid=uid)
            records.append(rec)
            payloads.extend(ch_pays)
            comp.paste(im, (left, top), im)

    layer_info = struct.pack(">h", len(records)) + b"".join(records) + b"".join(payloads)
    if len(layer_info) % 2:
        layer_info += b"\x00"
    # Outer "layer and mask information" length covers the layer-info block
    # (length prefix + data) and the global layer mask info (empty, 4 bytes).
    lm_body = struct.pack(">I", len(layer_info)) + layer_info + struct.pack(">I", 0)
    layer_and_mask = struct.pack(">I", len(lm_body)) + lm_body

    # Merged image data: raw RGB, planar.
    r, g, b = comp.split()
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
    """Build PSD layer list (bottom -> top) from render_layers() output.

    Groups: Background (single layer), Photos, Overlays (scrim + frames) and
    Text (title + subtitle), so every element can be edited on its own layer.
    """
    layers = [{
        "name": "Background",
        "left": 0, "top": 0,
        "image": rendered["base"].convert("RGBA"),
    }]
    for layer in rendered["photos"]:
        layers.append({**layer, "group": "Photos"})
    overlays = rendered.get("overlays") or []
    if not overlays and rendered.get("graphics") is not None:
        # Backward compatibility with older rendered dicts.
        gfx = rendered["graphics"]
        bbox = gfx.getbbox()
        if bbox:
            overlays = [{
                "name": "Graphics - Text and Frames",
                "left": bbox[0], "top": bbox[1],
                "image": gfx.crop(bbox), "group": "Overlays",
            }]
    for layer in overlays:
        layers.append({**layer, "group": layer.get("group") or "Overlays"})
    return layers
