from __future__ import annotations

import io

from PIL import ImageGrab


def capture_jpeg(*, quality: int = 75, max_width: int = 1600) -> bytes:
    image = ImageGrab.grab(all_screens=True)
    image = image.convert("RGB")
    if image.width > max_width:
        height = round(image.height * max_width / image.width)
        image = image.resize((max_width, height))
    output = io.BytesIO()
    image.save(output, format="JPEG", quality=quality, optimize=True)
    return output.getvalue()
