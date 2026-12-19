# Compose the concept sheet (labels in Chinese). Offline renders, not game captures.
import sys, os
from PIL import Image, ImageDraw, ImageFont
D = sys.argv[1]; OUT = sys.argv[2]
F = '/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc'
f1 = ImageFont.truetype(F, 46); f2 = ImageFont.truetype(F, 26); f3 = ImageFont.truetype(F, 20)
W, H = 2800, 1900
S = Image.new('RGB', (W, H), (34, 35, 38)); d = ImageDraw.Draw(S)
d.text((60, 40), 'HAIKOU ONLINE · PROJECT HUMAN — REBIRTH', font=f2, fill=(200, 160, 120))
d.text((60, 80), '主角概念 · 陈海生（阿生） 29 岁 · 176.8 cm（含鞋）· 7.4 头身', font=f1, fill=(240, 236, 228))
d.text((60, 140), '3D 概念体块：MakeHuman CC0 人体 + 原创参数 + 布料模拟。Blender Cycles CPU 离线渲染，不是游戏截图。面部、发型、鞋为概念精度。', font=f3, fill=(170, 170, 170))
def put(name, x, y, w, label):
    p = os.path.join(D, name)
    if not os.path.exists(p): return
    im = Image.open(p).convert('RGB'); h = int(im.height * w / im.width); im = im.resize((w, h), Image.LANCZOS)
    S.paste(im, (x, y)); d.text((x, y + h + 8), label, font=f3, fill=(200, 200, 200)); return h
y0 = 200
for i, (n, l) in enumerate([('turn-front.png', '正视（正交）'), ('turn-side.png', '侧视（正交）'), ('turn-back.png', '背视（正交）'), ('turn-34.png', '3/4 透视')]):
    put(n, 60 + i * 540, y0, 520, l)
put('face-front.png', 2240, y0, 500, '面部 · 正面')
put('face-34.png', 2240, y0 + 540, 500, '面部 · 3/4')
y1 = y0 + 1090
put('detail-towel-watch.png', 2240, y1 + 40, 500, '毛巾与旧机械表')
put('detail-trousers-shoes.png', 1700, y1 + 40, 500, '裤口堆褶与帆布鞋')
put('sil-front.png', 60, y1 - 160, 230, '剪影 · 正')
put('sil-side.png', 300, y1 - 160, 230, '剪影 · 侧')
# material swatches
sw = [('皮肤 · 海南日晒暖棕', (150, 98, 66)), ('衬衫 · 铁锈橙斜纹', (176, 92, 52)), ('裤 · 水洗炭灰', (58, 61, 64)),
      ('毛巾 · 米白毛圈', (222, 214, 196)), ('帆布鞋 · 米白', (210, 203, 186)), ('鞋底 · 焦糖生胶', (122, 92, 66)),
      ('头发 · 晒过的黑', (28, 24, 22)), ('表带 · 深棕皮', (70, 42, 26))]
x, y = 600, y1 - 140
d.text((x, y - 40), '材质方向（色值为目标反照率，正式贴图另做法线 / 粗糙度 / 日晒褪色）', font=f3, fill=(220, 220, 220))
for i, (n, c) in enumerate(sw):
    cx = x + (i % 4) * 260; cy = y + (i // 4) * 210
    d.rectangle([cx, cy, cx + 220, cy + 140], fill=c); d.text((cx, cy + 150), n, font=f3, fill=(210, 210, 210))
d.text((600, y + 440), '标志物：左肩对折白毛巾（一角发黄）· 左腕父亲的旧机械表 · 袖口卷两折 · 最上一粒纽扣不扣', font=f3, fill=(230, 200, 160))
S.save(OUT, quality=90)
print('sheet', OUT)
