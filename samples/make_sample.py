"""Generate samples/sample_road_synthetic.jpg.

IMPORTANT: this is a SYNTHETIC test image (procedural asphalt texture with
drawn dark blobs and lines). It is NOT a real road photograph and it is only
meant to exercise the upload -> analyze -> save pipeline. A real model will not
necessarily detect anything on it. For meaningful results use your own road photos.
"""
import random
from PIL import Image, ImageDraw, ImageFilter

random.seed(7)
W, H = 1280, 720
img = Image.new("RGB", (W, H), (88, 90, 94))
px = img.load()
for y in range(H):
    for x in range(W):
        n = random.randint(-14, 14)
        base = 88 + (y // 90)
        px[x, y] = (base + n, base + 2 + n, base + 6 + n)
d = ImageDraw.Draw(img)
d.polygon([(0, 0), (W, 0), (W, 150), (0, 150)], fill=(120, 150, 175))   # sky strip
d.line([(W // 2, 160), (W // 2, H)], fill=(220, 210, 120), width=6)       # centre line
d.ellipse([360, 470, 560, 560], fill=(38, 36, 34))                          # pothole-like blob
d.ellipse([385, 485, 535, 545], fill=(24, 22, 20))
for pts in ([(800, 300), (860, 380), (900, 470), (960, 560)], [(150, 260), (260, 300), (340, 330)]):
    d.line(pts, fill=(30, 30, 30), width=5)                                  # crack-like lines
img = img.filter(ImageFilter.GaussianBlur(0.8))
img.save("samples/sample_road_synthetic.jpg", quality=90)
print("wrote samples/sample_road_synthetic.jpg")
