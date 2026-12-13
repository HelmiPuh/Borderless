from PIL import Image

src = Image.open("/home/claude/sprite.png").convert("RGBA")
cat = src.crop(src.getchannel("A").getbbox())          # 39x32, без пустых полей
S = 49                                                  # нечётный холст под нечётную ширину
base = Image.new("RGBA", (S, S), (0, 0, 0, 0))
base.paste(cat, ((S - cat.width) // 2, (S - cat.height) // 2), cat)

big = base.resize((S * 10, S * 10), Image.NEAREST)

def render(size):
    if size >= S * 2:                                   # целочисленный пиксельный масштаб
        k = size // S
        img = base.resize((S * k, S * k), Image.NEAREST)
        out = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        out.paste(img, ((size - img.width) // 2, (size - img.height) // 2), img)
        return out
    return big.resize((size, size), Image.LANCZOS)

sizes = [16, 24, 32, 48, 64, 256]
imgs = {s: render(s) for s in sizes}
imgs[256].save("icon.png")
imgs[256].save("icon.ico", sizes=[(s, s) for s in sizes], append_images=[imgs[s] for s in sizes if s != 256])
