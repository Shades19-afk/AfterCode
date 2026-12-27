from io import BytesIO

from PIL import Image, ImageChops, ImageDraw

from .models import Audit


def png(image: Image.Image) -> bytes:
    out = BytesIO()
    image.save(out, "PNG")
    return out.getvalue()


def marked(data: bytes, box: list[int]) -> bytes:
    image = Image.open(BytesIO(data)).convert("RGB")
    x, y, w, h = box
    # Project entirely off-screen boxes onto the nearest edge.
    a = max(0, min(x - 2, image.width - 8))
    b = max(0, min(y - 2, image.height - 8))
    c = min(image.width - 1, max(a + 6, x + w + 2))
    d = min(image.height - 1, max(b + 6, y + h + 2))
    draw = ImageDraw.Draw(image)
    draw.rectangle((a, b, c, d), outline="white", width=5)
    draw.rectangle((a, b, c, d), outline="#e40056", width=3)
    return png(image)


def compare(
    before: bytes, after: bytes, spec: Audit
) -> tuple[dict, bytes, dict | None]:
    ref = Image.open(BytesIO(before)).convert("RGB")
    current = Image.open(BytesIO(after)).convert("RGB")
    if current.size != ref.size:
        raise ValueError("Viewport mismatch")
    r, g, b = ImageChops.difference(ref, current).split()
    mask = ImageChops.lighter(ImageChops.lighter(r, g), b).point(
        lambda v: 255 if v > spec.tolerance else 0
    )
    allowed = Image.new("L", current.size, 255)
    for area in spec.ignore:
        ImageDraw.Draw(allowed).rectangle(
            (area.x, area.y, area.x + area.width - 1, area.y + area.height - 1), fill=0
        )
    mask = ImageChops.darker(mask, allowed)
    total = allowed.histogram()[255]
    count = mask.histogram()[255]
    pct = count * 100 / total if total else None
    summary = {
        "changed": count,
        "compared": total,
        "percent": round(pct, 6) if pct is not None else None,
    }
    heat = ImageChops.blend(current, Image.new("RGB", current.size, "black"), 0.55)
    heat.paste("#ff2379", mask=mask, box=(0, 0, *current.size))
    issue = None
    bounds = mask.getbbox()
    if bounds and pct is not None and pct > spec.threshold:
        x, y, end, bottom = bounds
        issue = {
            "code": "diff",
            "locator": "html",
            "box": [x, y, end - x, bottom - y],
            "observed": f"{count}/{total} pixels changed ({pct:.4f}%) above {spec.threshold}% budget at RGB tolerance {spec.tolerance}",
        }
    return summary, png(heat), issue
