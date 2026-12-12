"""Makes the Willow start-screen logo: the crafting table over the word Willow,
on a transparent background (the cream comes from the screen behind it).
    python3 tools/make_splash.py table.png ui/splash.png
"""
import sys
from PIL import Image, ImageDraw, ImageFont, ImageFilter

table = Image.open(sys.argv[1]).convert("RGBA")
W, H = 900, 900
out = Image.new("RGBA", (W, H), (0, 0, 0, 0))
tw = 420
table = table.resize((tw, int(table.height * tw / table.width)), Image.LANCZOS)
ty = 90
# soft shadow under the table
shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
d = ImageDraw.Draw(shadow)
cx = W // 2
sy = ty + table.height + 24
d.ellipse((cx - 170, sy - 18, cx + 170, sy + 18), fill=(90, 60, 40, 90))
shadow = shadow.filter(ImageFilter.GaussianBlur(14))
out.alpha_composite(shadow)
out.alpha_composite(table, (cx - tw // 2, ty))
font = ImageFont.truetype("ui/fonts/InterDisplay-ExtraBold.otf", 150)
text = "Willow"
d = ImageDraw.Draw(out)
box = d.textbbox((0, 0), text, font=font)
x = cx - (box[2] - box[0]) // 2 - box[0]
y = sy + 50
d.text((x, y + 6), text, font=font, fill=(150, 110, 70, 120))
d.text((x, y), text, font=font, fill=(84, 120, 64, 255))
small = ImageFont.truetype("ui/fonts/InterDisplay-SemiBold.otf", 40)
sub = "CRAFT AND BUILD"
b2 = d.textbbox((0, 0), sub, font=small)
d.text((cx - (b2[2] - b2[0]) // 2 - b2[0], y + 185), sub, font=small, fill=(130, 96, 64, 255))
out.save(sys.argv[2])
print("saved", sys.argv[2])
