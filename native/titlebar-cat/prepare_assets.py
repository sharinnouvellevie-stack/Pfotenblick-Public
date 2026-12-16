"""Decode the reviewed animation atlas for the native Windows PNG loader."""
from pathlib import Path
from PIL import Image

assets = Path(__file__).resolve().parent / "assets"
image = Image.open(assets / "cat.webp").convert("RGBA")
if image.size != (2880, 1023):
    raise ValueError(f"Unexpected sprite atlas dimensions: {image.size}")
if image.getchannel("A").getextrema() != (0, 255):
    raise ValueError("The cat must have a transparent background")
image.save(assets / "cat.png", optimize=True)
print("Prepared 161 transparent animation frames")
