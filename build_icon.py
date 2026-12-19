from pathlib import Path
import cairosvg
from PIL import Image
from io import BytesIO

root = Path(__file__).resolve().parent
svg = root / "assets" / "sektant.svg"
png = cairosvg.svg2png(url=str(svg), output_width=256, output_height=256)
image = Image.open(BytesIO(png)).convert("RGBA")
image.save(root / "assets" / "sektant.ico", format="ICO",
           sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
print("Created assets/sektant.ico")
