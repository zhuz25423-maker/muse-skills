# -*- coding: utf-8 -*-
"""按范文（品茗/GMJ软件）风格绘制黑白工程线图：计算简图、弯矩图、挠度图。
数值标注从 results.json 自动读取，换工程时图随结果变化。

用法：python draw_figs.py <results.json> <output_dir>
输出：8 张 png + figs_manifest.json（供插图脚本用）
"""
import os
import sys
import json
from PIL import Image, ImageDraw, ImageFont

BLACK = (0, 0, 0)
WHITE = (255, 255, 255)


def font(sz):
    # 先找 Linux 中文字体（本机有 Noto Sans/Serif CJK），再找 Windows 字体；
    # 都找不到才落到默认位图字体——注意默认字体没有中文字形，中文标注会消失，
    # 所以出图前务必确认这里命中了某个中文字体文件。
    candidates = [
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/opentype/noto/NotoSerifCJK-Regular.ttc",
        "/home/hatch/.fonts/NotoSansCJKsc-Regular.ttf",
        "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc",
        "C:/Windows/Fonts/simsun.ttc", "C:/Windows/Fonts/msyh.ttc", "C:/Windows/Fonts/arial.ttf",
    ]
    for p in candidates:
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, sz)
            except Exception:
                pass
    return ImageFont.load_default()


F16, F14 = font(16), font(14)


def canvas(w=920, h=250):
    im = Image.new("RGB", (w, h), WHITE)
    return im, ImageDraw.Draw(im)


def arrow_down(d, x, ytop, ybot):
    d.line([(x, ytop), (x, ybot)], fill=BLACK, width=1)
    d.polygon([(x, ybot), (x - 4, ybot - 8), (x + 4, ybot - 8)], fill=BLACK)


def support_pin(d, x, y):
    d.polygon([(x, y), (x - 12, y + 18), (x + 12, y + 18)], outline=BLACK)
    d.line([(x - 18, y + 20), (x + 18, y + 20)], fill=BLACK, width=1)
    for k in range(-14, 15, 7):
        d.line([(x + k, y + 20), (x + k - 5, y + 26)], fill=BLACK, width=1)


def support_roller(d, x, y):
    d.polygon([(x, y), (x - 10, y + 14), (x + 10, y + 14)], outline=BLACK)
    d.ellipse([x - 12, y + 14, x - 4, y + 22], outline=BLACK)
    d.ellipse([x + 4, y + 14, x + 12, y + 22], outline=BLACK)
    d.line([(x - 18, y + 24), (x + 18, y + 24)], fill=BLACK, width=1)


def dim(d, x1, x2, y, text):
    d.line([(x1, y), (x2, y)], fill=BLACK, width=1)
    d.line([(x1, y - 6), (x1, y + 6)], fill=BLACK, width=1)
    d.line([(x2, y - 6), (x2, y + 6)], fill=BLACK, width=1)
    tw = d.textlength(text, font=F14)
    d.text(((x1 + x2 - tw) / 2, y - 20), text, fill=BLACK, font=F14)


def udl(d, x1, x2, ybeam, label):
    ytop = ybeam - 55
    d.line([(x1, ytop), (x2, ytop)], fill=BLACK, width=1)
    for x in range(x1 + 8, x2 - 2, 16):
        arrow_down(d, x, ytop + 2, ybeam - 2)
    tw = d.textlength(label, font=F16)
    d.text(((x1 + x2 - tw) / 2, ytop - 24), label, fill=BLACK, font=F16)


def beam_simple(path, q_label, span_label):
    im, d = canvas()
    x1, x2, y = 130, 800, 150
    support_pin(d, x1, y)
    support_roller(d, x2, y)
    d.line([(x1, y), (x2, y)], fill=BLACK, width=2)
    udl(d, x1 + 6, x2 - 6, y, q_label)
    dim(d, x1, x2, y + 60, span_label)
    im.save(path)


def moment_simple(path, mmax, span_label):
    im, d = canvas()
    x1, x2, y0 = 130, 800, 150
    d.line([(x1, y0), (x2, y0)], fill=BLACK, width=1)
    support_pin(d, x1, y0)
    support_roller(d, x2, y0)
    amp = 55
    pts = []
    n = 60
    for i in range(n + 1):
        t = i / n
        x = x1 + (x2 - x1) * t
        yy = y0 - amp * (4 * t * (1 - t))
        pts.append((x, yy))
    d.line(pts, fill=BLACK, width=2)
    for x, yy in pts[1:-1]:
        d.line([(x, y0), (x, yy)], fill=BLACK, width=1)
    tw = d.textlength(mmax, font=F16)
    d.text(((x1 + x2 - tw) / 2, y0 - amp - 26), mmax, fill=BLACK, font=F16)
    dim(d, x1, x2, y0 + 60, span_label)
    im.save(path)


def beam_3span(path, q_label, span):
    im, d = canvas()
    xs = [110, 343, 576, 809]
    y = 150
    for i, x in enumerate(xs):
        support_pin(d, x, y) if i in (0, 3) else support_roller(d, x, y)
    d.line([(xs[0], y), (xs[-1], y)], fill=BLACK, width=2)
    udl(d, xs[0] + 6, xs[-1] - 6, y, q_label)
    for i in range(3):
        dim(d, xs[i], xs[i + 1], y + 62, span)
    im.save(path)


def moment_3span(path, vals, span):
    im, d = canvas()
    xs = [110, 343, 576, 809]
    y0 = 150
    d.line([(xs[0], y0), (xs[-1], y0)], fill=BLACK, width=1)
    for i, x in enumerate(xs):
        support_pin(d, x, y0) if i in (0, 3) else support_roller(d, x, y0)
    pos, neg, cen = vals
    scale_p = 46 / max(abs(pos), abs(cen), 0.001)
    scale_n = 34 / max(abs(neg), 0.001)
    pts = []
    n = 40
    for k in range(3):
        a, b = xs[k], xs[k + 1]
        for i in range(n + 1):
            t = i / n
            x = a + (b - a) * t
            m = 4 * t * (1 - t)
            if k == 0:
                mv = pos * m
            elif k == 1:
                mv = cen * m - abs(neg) * (1 - m)
            else:
                mv = pos * m
            yy = y0 - (mv * scale_p if mv >= 0 else mv * scale_n)
            pts.append((x, yy))
    for k in range(3):
        seg = pts[k * (n + 1):(k + 1) * (n + 1)]
        d.line(seg, fill=BLACK, width=2)
        for x, yy in seg:
            d.line([(x, y0), (x, yy)], fill=BLACK, width=1)
    c1 = (xs[0] + xs[1]) / 2
    c2 = (xs[1] + xs[2]) / 2
    d.text((c1 - 30, y0 - 46 - 24), f"{pos}", fill=BLACK, font=F16)
    d.text((xs[1] - 62, y0 + 30), f"{neg}", fill=BLACK, font=F16)
    d.text((xs[2] - 62, y0 + 30), f"{neg}", fill=BLACK, font=F16)
    d.text((c2 - 30, y0 - 46 - 24), f"{cen}", fill=BLACK, font=F16)
    for i in range(3):
        dim(d, xs[i], xs[i + 1], y0 + 66, span)
    im.save(path)


def reaction_3span(path, rmax):
    im, d = canvas()
    xs = [110, 343, 576, 809]
    y = 150
    d.line([(xs[0], y), (xs[-1], y)], fill=BLACK, width=2)
    for x in xs:
        support_pin(d, x, y)
    for x in xs:
        d.line([(x, y + 2), (x, y + 48)], fill=BLACK, width=2)
        d.polygon([(x, y + 56), (x - 5, y + 45), (x + 5, y + 45)], fill=BLACK)
    tw = d.textlength(rmax, font=F16)
    d.text((xs[1] - tw / 2, y + 62), rmax, fill=BLACK, font=F16)
    for i in range(3):
        dim(d, xs[i], xs[i + 1], y + 100, "——")
    im.save(path)


def scaffold_elev(path, H, la):
    im, d = canvas(w=620, h=430)
    L, R, T, B = 70, 470, 40, 380
    cols = [L + i * (R - L) / 4 for i in range(5)]
    rows = [T + i * 42 for i in range(9)]
    for x in cols:
        d.line([(x, T), (x, B)], fill=BLACK, width=1)
    for y in rows:
        d.line([(L, y), (R, y)], fill=BLACK, width=1)
    for i in range(0, len(cols) - 1, 2):
        d.line([(cols[i], B), (cols[i + 2], T)], fill=BLACK, width=2)
    d.line([(L - 30, B + 2), (R + 30, B + 2)], fill=BLACK, width=2)
    for x in range(L - 20, R + 30, 14):
        d.line([(x, B + 4), (x - 8, B + 12)], fill=BLACK, width=1)
    d.text((R + 14, (T + B) / 2 - 20), f"H={H}m", fill=BLACK, font=F16)
    d.text((L + 60, B + 16), f"la={la}m", fill=BLACK, font=F14)
    im.save(path)


def main():
    if len(sys.argv) < 3:
        print("用法: python draw_figs.py <results.json> <output_dir>")
        sys.exit(1)
    r = json.load(open(sys.argv[1], encoding="utf-8"))
    out = sys.argv[2]
    os.makedirs(out, exist_ok=True)
    manifest = []

    sc, fw, bm = r.get("scaffold"), r.get("formwork"), r.get("beam")

    if sc:
        p = os.path.join(out, "fig_scaffold.png")
        scaffold_elev(p, sc["参数"]["H"], sc["参数"]["la"])
        manifest.append({"file": p, "caption": f"图1  落地式双排脚手架立面示意（H={sc['参数']['H']}m）", "width": 380})
    n = len(manifest) + 1
    if fw:
        span_s = str(fw["参数"]["次楞间距"])
        q_face = f"q={fw['荷载']['q_design']} kN/m²"
        p1 = os.path.join(out, "fig_face_calc.png")
        beam_simple(p1, q_face, span_s)
        manifest.append({"file": p1, "caption": f"图{n}  面板计算简图（q={fw['荷载']['q_design']} kN/m²，l={span_s} mm）", "width": 460})
        p2 = os.path.join(out, "fig_face_moment.png")
        moment_simple(p2, f"Mmax={fw['面板']['M_kNm']} kN·m", span_s)
        manifest.append({"file": p2, "caption": f"图{n+1}  面板弯矩图（Mmax={fw['面板']['M_kNm']} kN·m）", "width": 460})
        n += 2
        span_l = str(fw["次楞"]["span_mm"])
        p3 = os.path.join(out, "fig_sec_calc.png")
        beam_simple(p3, f"q={fw['次楞']['q']} kN/m", span_l)
        manifest.append({"file": p3, "caption": f"图{n}  次楞计算简图（q={fw['次楞']['q']} kN/m，l={span_l} mm）", "width": 460})
        p4 = os.path.join(out, "fig_sec_moment.png")
        moment_simple(p4, f"Mmax={fw['次楞']['M_kNm']} kN·m", span_l)
        manifest.append({"file": p4, "caption": f"图{n+1}  次楞弯矩图（Mmax={fw['次楞']['M_kNm']} kN·m）", "width": 460})
        n += 2
    if bm:
        span = str(int(bm["参数"]["跨度_m"] * 1000))
        p1 = os.path.join(out, "fig_3span_calc.png")
        beam_3span(p1, f"q={bm['荷载']['q_des']} kN/m", span)
        manifest.append({"file": p1, "caption": f"图{n}  三等跨连续梁计算简图（q={bm['荷载']['q_des']} kN/m，l={span} mm）", "width": 500})
        p2 = os.path.join(out, "fig_3span_reaction.png")
        reaction_3span(p2, str(bm["反力"]["基本组合_中间支座Rmax"]))
        manifest.append({"file": p2, "caption": f"图{n+1}  三等跨连续梁支座反力图（Rmax={bm['反力']['基本组合_中间支座Rmax']} kN）", "width": 500})
        p3 = os.path.join(out, "fig_3span_moment.png")
        moment_3span(p3, [bm["弯矩"]["端跨跨中"], bm["弯矩"]["中间支座负弯矩"], bm["弯矩"]["中跨跨中"]], span)
        manifest.append({"file": p3, "caption": f"图{n+2}  三等跨连续梁弯矩图（单位 kN·m）", "width": 500})

    with open(os.path.join(out, "figs_manifest.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
    print(f"生成 {len(manifest)} 张图 -> {out}")


if __name__ == "__main__":
    main()
