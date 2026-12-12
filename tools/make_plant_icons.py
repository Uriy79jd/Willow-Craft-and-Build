"""Inventory icons for plants, straight from their pixel pictures (like
Minecraft's flat flower icons). Run after make_pixel_textures.py plants."""
import glob
import os
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for path in glob.glob(os.path.join(ROOT, "textures", "plant_*.png")):
    name = os.path.basename(path)[len("plant_"):-4]
    img = Image.open(path).convert("RGBA")
    # Back to the 32-pixel picture, cropped to what's drawn.
    small = img.resize((32, 32 * img.size[1] // img.size[0]), Image.NEAREST)
    box = small.getbbox()
    small = small.crop(box)
    side = max(small.size)
    square = Image.new("RGBA", (side, side), (0, 0, 0, 0))
    square.paste(small, ((side - small.size[0]) // 2, side - small.size[1]))
    scale = 112 // side
    icon = square.resize((side * scale, side * scale), Image.NEAREST)
    out = Image.new("RGBA", (128, 128), (0, 0, 0, 0))
    out.paste(icon, ((128 - icon.size[0]) // 2, (128 - icon.size[1]) // 2))
    out.save(os.path.join(ROOT, "icons", name + ".png"))
    print("icon", name)
