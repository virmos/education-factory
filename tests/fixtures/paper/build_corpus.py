from __future__ import annotations

import io
import json
from pathlib import Path

from PIL import Image, ImageDraw

from tests.fixtures.paper.form_spec import FORM, anchor_box, bubble_center

HERE = Path(__file__).resolve().parent
MANIFEST_PATH = HERE / "manifest.json"
IMAGES = HERE / "images"


def load_manifest() -> dict:
    return json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))


def _render_page(page_index: int, case: dict) -> Image.Image:
    image = Image.new("L", FORM["page_size"], 255)
    draw = ImageDraw.Draw(image)
    for anchor in FORM["anchors"]:
        draw.rectangle(anchor_box(anchor), fill=0)
    radius = FORM["bubble_radius"]
    for mark in case.get("marks", []):
        if int(mark["page"]) != page_index:
            continue
        center_x, center_y = bubble_center(mark["row"], mark["choice"])
        fill = int(mark.get("fill", 0))
        draw.ellipse([center_x - radius, center_y - radius, center_x + radius, center_y + radius], fill=fill)
        erase = mark.get("erase_radius")
        if erase is not None:
            erase_radius = int(erase)
            draw.ellipse([center_x - erase_radius, center_y - erase_radius,
                          center_x + erase_radius, center_y + erase_radius], fill=255)
    return image


def _apply_transform(image: Image.Image, transform: str) -> Image.Image:
    if transform == "identity":
        return image
    kind, _, rest = transform.partition(":")
    if kind == "rotate":
        return image.rotate(float(rest), resample=Image.BICUBIC, fillcolor=255)
    if kind == "translate":
        offset_x, offset_y = (int(value) for value in rest.split(":"))
        shifted = Image.new("L", image.size, 255)
        shifted.paste(image, (offset_x, offset_y))
        return shifted
    if kind == "scale_crop":
        factor, crop = (float(value) for value in rest.split(":"))
        crop = int(crop)
        width, height = image.size
        scaled = image.resize((int(width * factor), int(height * factor)), resample=Image.BICUBIC)
        canvas = Image.new("L", image.size, 255)
        canvas.paste(scaled, ((width - scaled.width) // 2, (height - scaled.height) // 2))
        kept = canvas.crop((crop, crop, width, height))
        output = Image.new("L", image.size, 255)
        output.paste(kept, (0, 0))
        return output
    raise ValueError(f"unknown transform {transform}")


def _encode(images: list[Image.Image]) -> bytes:
    frames = [image.convert("RGB") for image in images]
    buffer = io.BytesIO()
    if len(frames) == 1:
        frames[0].save(buffer, format="TIFF", compression="tiff_deflate")
    else:
        frames[0].save(buffer, format="TIFF", save_all=True, append_images=frames[1:],
                       compression="tiff_deflate")
    return buffer.getvalue()


def build_case(case: dict) -> bytes:
    sequence = case.get("page_sequence") or list(range(1, int(case["page_count"]) + 1))
    images = [_apply_transform(_render_page(int(page), case), case.get("transform", "identity"))
              for page in sequence]
    return _encode(images)


def build(force: bool = False) -> dict:
    IMAGES.mkdir(parents=True, exist_ok=True)
    manifest = load_manifest()
    written = {}
    for name, case in manifest["cases"].items():
        target = IMAGES / case["file"]
        if force or not target.is_file():
            target.write_bytes(build_case(case))
        written[name] = target
    return written


def ensure_corpus() -> dict:
    return build(force=False)


def image_bytes(case: dict) -> bytes:
    target = IMAGES / case["file"]
    if not target.is_file():
        build(force=False)
    return target.read_bytes()
