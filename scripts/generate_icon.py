"""Generate the Priexo PDF to Word Converter application icon and logo.

Creates a multi-resolution Windows .ico file and high-resolution .png logo
featuring both a crimson PDF document symbol and a royal-blue Word ("W")
document symbol connected by a conversion arrow.
"""

from __future__ import annotations

from pathlib import Path
from PIL import Image, ImageDraw, ImageFont


def _load_bold_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        "C:/Windows/Fonts/segoeuib.ttf",
        "C:/Windows/Fonts/arialbd.ttf",
        "C:/Windows/Fonts/calibrib.ttf",
    ]
    for path in candidates:
        if Path(path).exists():
            return ImageFont.truetype(path, size=size)
    return ImageFont.load_default()


def _draw_folded_doc(
    draw: ImageDraw.ImageDraw,
    box: tuple[int, int, int, int],
    fill: tuple[int, int, int, int],
    fold_fill: tuple[int, int, int, int],
    border_fill: tuple[int, int, int, int],
    fold_size: int,
    radius: int,
    border_width: int,
) -> None:
    x0, y0, x1, y1 = box
    # Draw clean folded-corner document body using polygon + rounded corners
    # Top edge to (x1 - fold_size, y0), diagonal to (x1, y0 + fold_size), down to y1
    body_poly = [
        (x0 + radius, y0),
        (x1 - fold_size, y0),
        (x1, y0 + fold_size),
        (x1, y1 - radius),
        (x1 - radius, y1),
        (x0 + radius, y1),
        (x0, y1 - radius),
        (x0, y0 + radius),
    ]
    draw.polygon(body_poly, fill=fill)
    # Fill corner arcs smoothly
    for cx, cy in [
        (x0 + radius, y0 + radius),
        (x1 - radius, y1 - radius),
        (x0 + radius, y1 - radius),
    ]:
        draw.ellipse([cx - radius, cy - radius, cx + radius, cy + radius], fill=fill)

    # Outline with crisp border
    outline_pts = [
        (x0, y0 + radius),
        (x0, y1 - radius),
        (x0 + radius, y1),
        (x1 - radius, y1),
        (x1, y1 - radius),
        (x1, y0 + fold_size),
        (x1 - fold_size, y0),
        (x0 + radius, y0),
        (x0, y0 + radius),
    ]
    draw.line(outline_pts, fill=border_fill, width=border_width, joint="curve")

    # Dog-ear fold flap
    fold_poly = [
        (x1 - fold_size, y0),
        (x1, y0 + fold_size),
        (x1 - fold_size, y0 + fold_size),
    ]
    draw.polygon(fold_poly, fill=fold_fill)
    draw.line(
        [(x1 - fold_size, y0), (x1 - fold_size, y0 + fold_size), (x1, y0 + fold_size)],
        fill=border_fill,
        width=max(2, border_width // 2),
        joint="curve",
    )


def render_logo(canvas_size: int = 1024) -> Image.Image:
    s = canvas_size
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # Outer app badge (deep slate-navy with subtle cyan rim)
    pad = int(s * 0.04)
    badge_radius = int(s * 0.20)
    draw.rounded_rectangle(
        [pad, pad, s - pad, s - pad],
        radius=badge_radius,
        fill=(15, 23, 42, 255),
        outline=(56, 189, 248, 220),
        width=max(4, int(s * 0.015)),
    )

    inner_pad = int(s * 0.07)
    draw.rounded_rectangle(
        [inner_pad, inner_pad, s - inner_pad, s - inner_pad],
        radius=int(s * 0.17),
        fill=(23, 35, 58, 255),
    )

    # 1) PDF Document (top-left, crimson red) - sized & positioned so "PDF" is completely unobstructed
    pdf_x0, pdf_y0 = int(s * 0.12), int(s * 0.12)
    pdf_x1, pdf_y1 = int(s * 0.51), int(s * 0.65)
    _draw_folded_doc(
        draw,
        (pdf_x0, pdf_y0, pdf_x1, pdf_y1),
        fill=(220, 38, 38, 255),
        fold_fill=(254, 202, 202, 255),
        border_fill=(255, 255, 255, 240),
        fold_size=int(s * 0.085),
        radius=int(s * 0.038),
        border_width=max(4, int(s * 0.012)),
    )

    # White "PDF" pill banner near top-center of PDF card (fully visible above Word card)
    pill_margin = int(s * 0.04)
    pill_y0 = pdf_y0 + int((pdf_y1 - pdf_y0) * 0.18)
    pill_y1 = pdf_y0 + int((pdf_y1 - pdf_y0) * 0.48)
    draw.rounded_rectangle(
        [pdf_x0 + pill_margin, pill_y0, pdf_x1 - pill_margin - int(s * 0.02), pill_y1],
        radius=int(s * 0.024),
        fill=(255, 255, 255, 248),
    )
    pdf_font = _load_bold_font(int(s * 0.105))
    draw.text(
        ((pdf_x0 + pdf_x1 - int(s * 0.02)) // 2, (pill_y0 + pill_y1) // 2),
        "PDF",
        fill=(185, 28, 28, 255),
        font=pdf_font,
        anchor="mm",
    )

    # Stylized PDF vector lines below the PDF pill
    for idx in range(2):
        ly = pill_y1 + int(s * (0.055 + idx * 0.055))
        draw.rounded_rectangle(
            [pdf_x0 + int(s * 0.055), ly, pdf_x0 + int(s * (0.28 - idx * 0.06)), ly + int(s * 0.022)],
            radius=int(s * 0.01),
            fill=(254, 226, 226, 220),
        )

    # 2) Drop shadow under Word Document (bottom-right)
    word_x0, word_y0 = int(s * 0.46), int(s * 0.37)
    word_x1, word_y1 = int(s * 0.88), int(s * 0.88)
    shadow_off = int(s * 0.022)
    draw.rounded_rectangle(
        [word_x0 - shadow_off, word_y0 - shadow_off // 2, word_x1 + shadow_off // 2, word_y1 + shadow_off],
        radius=int(s * 0.045),
        fill=(2, 6, 23, 185),
    )

    # Word Document (bottom-right, royal blue)
    _draw_folded_doc(
        draw,
        (word_x0, word_y0, word_x1, word_y1),
        fill=(37, 99, 235, 255),
        fold_fill=(191, 219, 254, 255),
        border_fill=(255, 255, 255, 245),
        fold_size=int(s * 0.085),
        radius=int(s * 0.038),
        border_width=max(4, int(s * 0.012)),
    )

    # Word horizontal document lines on right side
    line_x0 = word_x0 + int(s * 0.19)
    line_x1 = word_x1 - int(s * 0.05)
    for idx in range(4):
        ly = word_y0 + int(s * (0.14 + idx * 0.072))
        end_x = line_x1 if idx != 3 else word_x0 + int((word_x1 - word_x0) * 0.78)
        draw.rounded_rectangle(
            [line_x0, ly, end_x, ly + int(s * 0.024)],
            radius=int(s * 0.01),
            fill=(219, 234, 254, 230),
        )

    # Bold "W" Word emblem tile on left side of Word doc
    w_box_x0 = word_x0 - int(s * 0.04)
    w_box_y0 = word_y0 + int(s * 0.13)
    w_box_x1 = w_box_x0 + int(s * 0.20)
    w_box_y1 = w_box_y0 + int(s * 0.23)
    draw.rounded_rectangle(
        [w_box_x0, w_box_y0, w_box_x1, w_box_y1],
        radius=int(s * 0.03),
        fill=(29, 78, 216, 255),
        outline=(255, 255, 255, 245),
        width=max(4, int(s * 0.011)),
    )
    w_font = _load_bold_font(int(s * 0.15))
    draw.text(
        ((w_box_x0 + w_box_x1) // 2, (w_box_y0 + w_box_y1) // 2),
        "W",
        fill=(255, 255, 255, 255),
        font=w_font,
        anchor="mm",
    )

    # "DOCX" label at bottom of Word doc
    docx_font = _load_bold_font(int(s * 0.068))
    draw.text(
        ((word_x0 + word_x1) // 2 + int(s * 0.02), word_y1 - int(s * 0.07)),
        "DOCX",
        fill=(239, 246, 255, 245),
        font=docx_font,
        anchor="mm",
    )

    # 3) Conversion Arrow Badge bridging PDF -> Word (bottom-left quadrant)
    arr_cx, arr_cy = int(s * 0.27), int(s * 0.77)
    arr_r = int(s * 0.095)
    draw.ellipse(
        [arr_cx - arr_r, arr_cy - arr_r, arr_cx + arr_r, arr_cy + arr_r],
        fill=(14, 165, 233, 255),
        outline=(255, 255, 255, 245),
        width=max(4, int(s * 0.011)),
    )
    shaft_y = arr_cy
    draw.line(
        [(arr_cx - int(arr_r * 0.46), shaft_y), (arr_cx + int(arr_r * 0.40), shaft_y)],
        fill=(255, 255, 255, 255),
        width=max(6, int(s * 0.020)),
    )
    head = int(arr_r * 0.34)
    tip_x = arr_cx + int(arr_r * 0.48)
    draw.polygon(
        [
            (tip_x, shaft_y),
            (tip_x - head, shaft_y - head),
            (tip_x - head, shaft_y + head),
        ],
        fill=(255, 255, 255, 255),
    )

    return img


def main() -> None:
    root = Path(__file__).resolve().parent.parent
    assets = root / "assets"
    assets.mkdir(parents=True, exist_ok=True)

    master = render_logo(1024)
    png_out = assets / "priexo_logo.png"
    master.resize((512, 512), Image.Resampling.LANCZOS).save(png_out, format="PNG")

    ico_out = assets / "priexo_icon.ico"
    sizes = [(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)]
    master.save(ico_out, format="ICO", sizes=sizes)
    print(f"Generated {png_out} and {ico_out}")


if __name__ == "__main__":
    main()
