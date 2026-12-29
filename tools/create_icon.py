from PIL import Image, ImageDraw
from pathlib import Path

out = Path("assets/geosection_icon.ico")
out.parent.mkdir(parents=True, exist_ok=True)
im = Image.new("RGBA", (256, 256), "#17242c")
d = ImageDraw.Draw(im)
d.rounded_rectangle((8, 8, 248, 248), radius=42, fill="#17242c")
pts = [(24,184),(24,128),(58,112),(88,124),(120,76),(148,94),(181,54),(232,78)]
d.line(pts, fill="#f5f7f8", width=10, joint="curve")
d.polygon(pts + [(232,208),(24,208)], fill="#4d8790")
d.line(pts, fill="#f5f7f8", width=8, joint="curve")
d.line((24,208,232,208), fill="#f0b84b", width=8)
for x,y in (pts[4],pts[6]):
    d.ellipse((x-7,y-7,x+7,y+7), fill="#f0b84b")
im.save(out, format="ICO", sizes=[(256,256),(128,128),(64,64),(48,48),(32,32),(16,16)])
