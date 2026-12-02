#!/usr/bin/env python3
"""img/share.png, the 1200 x 630 link-preview card for the site."""
from PIL import Image, ImageDraw, ImageFont
W, H = 1200, 630
im = Image.new("RGB", (W, H), (239, 236, 228)); d = ImageDraw.Draw(im)
cols = [(254,40,20),(254,140,0),(230,204,0),(95,212,20),(0,120,254),(160,40,254),(0,200,200),(254,40,160)]
for i, c in enumerate(cols): d.rectangle([i*W//8, 0, (i+1)*W//8, 12], fill=c)
F = "/usr/share/fonts/opentype/inter/"
d.text((64, 70), "Darren\nAlexander Cole", font=ImageFont.truetype(F+"Inter-SemiBold.otf", 76), fill=(22,21,15), spacing=4)
d.text((64, 270), "Tools explain practice.\nSound creates the vision.", font=ImageFont.truetype(F+"Inter-Medium.otf", 32), fill=(87,84,74), spacing=8)
x = 64
for name, f, c in [("DSS1","img/dss1.jpg",(230,168,0)),("FM-STEP","img/fmstep.png",(254,40,20)),("CineSlice","img/cineslice-lightbox.jpg",(0,120,254))]:
    t = Image.open(f).convert("RGB")
    if name == "CineSlice":
        t = t.resize((int(200*t.width/t.height), 200)); x0 = min(int(t.width*0.72) - 170, t.width - 340); t = t.crop((x0, 0, x0+340, 200))
    else:
        t = t.resize((340, int(340*t.height/t.width))).crop((0,0,340,200))
    im.paste(t, (x, 380)); d.rectangle([x, 580, x+340, 585], fill=c)
    d.text((x, 592), name, font=ImageFont.truetype(F+"Inter-SemiBold.otf", 24), fill=(22,21,15))
    x += 364
im.save("img/share.png"); print("img/share.png")
