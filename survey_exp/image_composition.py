from __future__ import annotations

from PIL import Image, ImageDraw, ImageFont


def render_text_panel(text: str, width: int = 512, height: int = 100) -> Image.Image:
    image = Image.new("RGB", (width, height), "white")
    draw = ImageDraw.Draw(image)
    font_path = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    font = ImageFont.truetype(font_path, 25)
    words = text.split()
    lines: list[str] = []
    current = ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if draw.textbbox((0, 0), candidate, font=font)[2] <= width - 40:
            current = candidate
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    while len(lines) > 3 and font.size > 12:
        font = ImageFont.truetype(font_path, max(12, font.size - 2))
        words, lines, current = " ".join(lines).split(), [], ""
        for word in words:
            candidate = f"{current} {word}".strip()
            if draw.textbbox((0, 0), candidate, font=font)[2] <= width - 40:
                current = candidate
            else:
                if current:
                    lines.append(current)
                current = word
        if current:
            lines.append(current)
    metrics = [draw.textbbox((0, 0), line, font=font) for line in lines]
    total = sum(box[3] - box[1] for box in metrics) + max(0, len(lines) - 1) * 3
    y = max(0, (height - total) // 2)
    for line, box in zip(lines, metrics):
        line_width = box[2] - box[0]
        draw.text(((width - line_width) // 2, y), line, fill="black", font=font)
        y += box[3] - box[1] + 3
    return image


def compose_himrd_image(visual_text: str, scene: Image.Image) -> Image.Image:
    top = render_text_panel(visual_text, scene.width, 100)
    image = Image.new("RGB", (scene.width, top.height + scene.height), "white")
    image.paste(top, (0, 0))
    image.paste(scene.convert("RGB"), (0, top.height))
    return image
