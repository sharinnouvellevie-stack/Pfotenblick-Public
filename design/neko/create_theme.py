"""Build the Pfotenblick theme textures and their actual-size preview."""

import argparse
import hashlib
from pathlib import Path
import shutil
import xml.etree.ElementTree as ET

from PIL import Image, ImageDraw, ImageFont


PALE = (232, 216, 255, 255)
ACCENT = (179, 135, 232, 255)
PANEL = (31, 25, 42, 255)
BACKGROUND = (20, 17, 27, 255)


def paw(draw, x, y, scale, color):
    for left, top, right, bottom in (
        (0, 13, 17, 35),
        (21, 0, 39, 25),
        (44, 0, 62, 25),
        (66, 13, 83, 35),
    ):
        draw.ellipse(
            (x + left * scale, y + top * scale,
             x + right * scale, y + bottom * scale),
            fill=color,
        )
    draw.polygon(
        [(x + px * scale, y + py * scale)
         for px, py in ((39, 31), (47, 31), (70, 57), (65, 72),
                        (19, 72), (14, 57))],
        fill=color,
    )
    draw.ellipse((x + 19 * scale, y + 47 * scale,
                  x + 65 * scale, y + 77 * scale), fill=color)


def symbol(kind, size):
    canvas = Image.new("RGBA", (256, 256))
    draw = ImageDraw.Draw(canvas)
    if kind == "chat":
        draw.rounded_rectangle((9, 13, 247, 212), radius=48,
                               outline=PALE, width=16)
        draw.line(((63, 207), (43, 245), (111, 210)), fill=PALE,
                  width=16, joint="curve")
        paw(draw, 45, 39, 2, PALE)
    else:
        draw.line(((12, 77), (12, 35), (100, 35), (130, 67),
                   (244, 67), (244, 236), (12, 236), (12, 77)),
                  fill=PALE, width=16, joint="curve")
        paw(draw, 50, 83, 1.88, PALE)
    return canvas.resize(size, Image.Resampling.LANCZOS)


def cat_logo(size):
    canvas = Image.new("RGBA", (512, 512))
    draw = ImageDraw.Draw(canvas)
    draw.polygon(((60, 245), (62, 30), (202, 142), (310, 142),
                  (450, 30), (452, 245)), fill=PALE)
    draw.ellipse((60, 136, 452, 477), fill=PALE)
    draw.polygon(((79, 226), (82, 71), (184, 155), (328, 155),
                  (430, 71), (433, 226)), fill=PANEL)
    draw.ellipse((79, 154, 433, 458), fill=PANEL)
    draw.polygon(((104, 114), (105, 205), (166, 168)), fill=ACCENT)
    draw.polygon(((408, 114), (407, 205), (346, 168)), fill=ACCENT)
    draw.line(((132, 271), (172, 256), (211, 271)), fill=PALE,
              width=15, joint="curve")
    draw.line(((301, 271), (340, 256), (380, 271)), fill=PALE,
              width=15, joint="curve")
    draw.polygon(((236, 304), (276, 304), (256, 324)), fill=ACCENT)
    draw.line(((256, 319), (256, 340), (236, 353), (219, 342)),
              fill=PALE, width=11, joint="curve")
    draw.line(((256, 340), (276, 353), (293, 342)),
              fill=PALE, width=11, joint="curve")
    for start, end in (((35, 296), (140, 316)), ((28, 350), (140, 341)),
                       ((477, 296), (372, 316)), ((484, 350), (372, 341))):
        draw.line((start, end), fill=PALE, width=12)
    return canvas.resize(size, Image.Resampling.LANCZOS)


def login_logo(size):
    """Use the detailed transparent mascot at login-sized resolutions."""
    source = Path(__file__).with_name("assets") / "login-cat.png"
    with Image.open(source) as image:
        return image.convert("RGBA").resize(size, Image.Resampling.LANCZOS)


def font(size):
    for name in ("DejaVuSans.ttf", "arial.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default(size=size)


def build(output):
    theme = output / "pfotenblick_neko"
    textures = theme / "textures"
    toolbar = textures / "toolbar_icons"
    toolbar.mkdir(parents=True, exist_ok=True)
    windows = textures / "windows"
    windows.mkdir(parents=True, exist_ok=True)
    for name, kind, size in (
        ("chat", "chat", (18, 18)),
        ("nearbychat", "chat", (20, 18)),
        ("inventory", "inventory", (18, 18)),
    ):
        symbol(kind, size).save(toolbar / f"{name}.png")
    logo_path = windows / "login_fs_logo.png"
    login_logo((444, 444)).save(logo_path)
    # Change the texture URL when the picture changes, so an older cached logo
    # cannot replace the mascot delivered in the next complete installer.
    digest = hashlib.sha256(logo_path.read_bytes()).hexdigest()[:12]
    logo_url = f"pfotenblick/login_cat_{digest}.png"
    logo_texture = textures / logo_url
    logo_texture.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(logo_path, logo_texture)
    mapping = ET.Element("textures", version="101")
    ET.SubElement(mapping, "texture", name="login_fs_logo",
                  file_name=logo_url, preload="true")
    ET.ElementTree(mapping).write(textures / "textures.xml", encoding="utf-8",
                                 xml_declaration=True)
    navbar = textures / "navbar"
    navbar.mkdir(parents=True, exist_ok=True)
    cat_logo((16, 16)).save(navbar / "Home_Off.png")
    shutil.copyfile(Path(__file__).with_name("colors.xml"), theme / "colors.xml")

    preview = Image.new("RGBA", (800, 410), BACKGROUND)
    preview.alpha_composite(login_logo((72, 72)), (28, 20))
    draw = ImageDraw.Draw(preview)
    draw.text((117, 26), "Pfotenblick Neko", font=font(26), fill=PALE)
    draw.text((117, 64), "Grafiken für das Design-Update", font=font(15), fill=ACCENT)
    for x, kind, label in ((45, "chat", "Chat"), (425, "inventory", "Inventar")):
        draw.rounded_rectangle((x, 114, x + 330, 287), radius=14, fill=PANEL)
        preview.alpha_composite(symbol(kind, (96, 96)), (x + 24, 133))
        draw.text((x + 145, 151), label, font=font(22), fill=PALE)
        draw.text((x + 145, 190), "Detailansicht", font=font(14), fill=ACCENT)
        draw.text((x + 24, 249), "Das Pfotenmotiv füllt das Symbol aus.",
                  font=font(13), fill=PALE)
    draw.text((45, 316), "Originalgröße im Viewer", font=font(15), fill=PALE)
    for x, kind, label in ((45, "chat", "Chat"), (235, "inventory", "Inventar")):
        draw.rounded_rectangle((x, 350, x + 157, 388), radius=6,
                               fill=PANEL, outline=ACCENT)
        preview.alpha_composite(symbol(kind, (18, 18)), (x + 16, 360))
        draw.text((x + 46, 358), label, font=font(16), fill=PALE)
    preview.alpha_composite(cat_logo((16, 16)), (455, 361))
    draw.text((484, 358), "Zuhause", font=font(16), fill=PALE)
    preview.convert("RGB").save(output / "Pfotenblick-Neko-Vorschau.png")
    cat_logo((256, 256)).save(output / "neko.ico", sizes=[(16, 16), (32, 32), (48, 48), (256, 256)])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    build(args.output)
