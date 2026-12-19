from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter

root = Path(__file__).resolve().parent
size = 512
scale = 2
canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
draw = ImageDraw.Draw(canvas)
draw.rounded_rectangle((16, 16, 496, 496), radius=96, fill=(3, 13, 36, 255), outline=(0, 93, 224, 255), width=5)

# Draw the angular ribbon-shaped S with a cyan-to-blue vertical gradient.
mask = Image.new("L", (size, size), 0)
md = ImageDraw.Draw(mask)
points = [
    (185, 82), (388, 82), (407, 98), (368, 158), (350, 170),
    (226, 170), (207, 179), (183, 213), (188, 229), (205, 238),
    (337, 238), (371, 254), (402, 300), (404, 321), (386, 350),
    (352, 394), (331, 410), (122, 410), (104, 394), (143, 334),
    (160, 322), (286, 322), (306, 313), (329, 280), (324, 264),
    (307, 256), (174, 256), (140, 240), (108, 194), (107, 174),
    (125, 145), (159, 101)
]
md.polygon(points, fill=255)
gradient = Image.new("RGBA", (size, size))
pix = gradient.load()
for y in range(size):
    t = y / (size - 1)
    color = (int(0 + 4*t), int(224 - 175*t), int(255 - 35*t), 255)
    for x in range(size):
        pix[x, y] = color
canvas = Image.composite(gradient, canvas, mask)
canvas = canvas.resize((256, 256), Image.Resampling.LANCZOS)
(canvas).save(root / "assets" / "sektant.ico", format="ICO",
              sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
print("Created assets/sektant.ico")
