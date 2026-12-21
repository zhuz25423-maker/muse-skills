# -*- coding: utf-8 -*-
"""按范文（品茗/GMJ软件）风格绘制黑白工程线图：计算简图、弯矩图、剪力图、挠度图。
数值标注从 results.json 自动读取，换工程时图随结果变化。

用法：python draw_figs.py <results.json> <output_dir>
输出：图 png + figs_manifest.json（供插图脚本用）。
v1.1：8 张（脚手架立面、梁底面板/次楞简图+弯矩、三跨梁简图+反力+弯矩）。
v1.2：新增剪力图、挠度图与新验算项的图（纵横水平杆、柱模板、板模板），共 26 张。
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


def shear_simple(path, vmax, span_label):
    """简支梁均布荷载剪力图：+Vmax 到 −Vmax 的斜直线，配竖向填充线。"""
    im, d = canvas()
    x1, x2, y0 = 130, 800, 150
    d.line([(x1, y0), (x2, y0)], fill=BLACK, width=1)
    support_pin(d, x1, y0)
    support_roller(d, x2, y0)
    amp = 55
    d.line([(x1, y0 - amp), (x2, y0 + amp)], fill=BLACK, width=2)
    n = 40
    for i in range(n + 1):
        t = i / n
        x = x1 + (x2 - x1) * t
        yy = y0 - amp + 2 * amp * t
        d.line([(x, y0), (x, yy)], fill=BLACK, width=1)
    d.text((x1 + 8, y0 - amp - 24), f"+{vmax}", fill=BLACK, font=F16)
    d.text((x2 - 70, y0 + amp + 4), f"−{vmax}", fill=BLACK, font=F16)
    dim(d, x1, x2, y0 + 90, span_label)
    im.save(path)


def deflect_simple(path, nu_label, span_label):
    """简支梁挠度图：跨中下凹抛物线，标 νmax。"""
    im, d = canvas()
    x1, x2, y0 = 130, 800, 120
    d.line([(x1, y0), (x2, y0)], fill=BLACK, width=1)
    support_pin(d, x1, y0)
    support_roller(d, x2, y0)
    amp = 55
    pts = []
    n = 60
    for i in range(n + 1):
        t = i / n
        x = x1 + (x2 - x1) * t
        yy = y0 + amp * (4 * t * (1 - t))
        pts.append((x, yy))
    d.line(pts, fill=BLACK, width=2)
    for x, yy in pts[1:-1]:
        d.line([(x, y0), (x, yy)], fill=BLACK, width=1)
    tw = d.textlength(nu_label, font=F16)
    d.text(((x1 + x2 - tw) / 2, y0 + amp + 6), nu_label, fill=BLACK, font=F16)
    dim(d, x1, x2, y0 + 110, span_label)
    im.save(path)


def beam_2point(path, f_label, span_label):
    """简支梁两集中力计算简图（横向水平杆：两根纵杆传力于三等分点）。"""
    im, d = canvas()
    x1, x2, y = 130, 800, 150
    support_pin(d, x1, y)
    support_roller(d, x2, y)
    d.line([(x1, y), (x2, y)], fill=BLACK, width=2)
    for fx in (x1 + (x2 - x1) / 3, x1 + 2 * (x2 - x1) / 3):
        arrow_down(d, int(fx), y - 55, y - 2)
    tw = d.textlength(f_label, font=F16)
    d.text(((x1 + x2 - tw) / 2, y - 80), f_label, fill=BLACK, font=F16)
    dim(d, x1, x2, y + 60, span_label)
    im.save(path)


def moment_2point(path, mmax, span_label):
    """简支梁两集中力弯矩图：两端线性上升、中间平顶的梯形。"""
    im, d = canvas()
    x1, x2, y0 = 130, 800, 150
    d.line([(x1, y0), (x2, y0)], fill=BLACK, width=1)
    support_pin(d, x1, y0)
    support_roller(d, x2, y0)
    amp = 55
    xa = x1 + (x2 - x1) / 3
    xb = x1 + 2 * (x2 - x1) / 3
    pts = [(x1, y0), (xa, y0 - amp), (xb, y0 - amp), (x2, y0)]
    d.line(pts, fill=BLACK, width=2)
    n = 40
    for i in range(n + 1):
        t = i / n
        x = x1 + (x2 - x1) * t
        if x <= xa:
            yy = y0 - amp * (x - x1) / (xa - x1)
        elif x <= xb:
            yy = y0 - amp
        else:
            yy = y0 - amp * (x2 - x) / (x2 - xb)
        d.line([(x, y0), (x, yy)], fill=BLACK, width=1)
    tw = d.textlength(mmax, font=F16)
    d.text(((x1 + x2 - tw) / 2, y0 - amp - 26), mmax, fill=BLACK, font=F16)
    dim(d, x1, x2, y0 + 60, span_label)
    im.save(path)


def shear_3span(path, q, span_m, span_label):
    """三跨连续梁均布荷载剪力图：支座反力 0.4/1.1/1.1/0.4 ql，跨内线性、支座处突变。"""
    im, d = canvas()
    xs = [110, 343, 576, 809]
    y0 = 150
    d.line([(xs[0], y0), (xs[-1], y0)], fill=BLACK, width=1)
    for i, x in enumerate(xs):
        support_pin(d, x, y0) if i in (0, 3) else support_roller(d, x, y0)
    # 各点剪力（kN）：+0.4ql, −0.6ql | +0.5ql, −0.5ql | +0.6ql, −0.4ql
    v = [0.4 * q * span_m, -0.6 * q * span_m, 0.5 * q * span_m,
         -0.5 * q * span_m, 0.6 * q * span_m, -0.4 * q * span_m]
    vmax = max(abs(x) for x in v)
    scale = 55 / vmax
    pts = [(xs[0], y0 - v[0] * scale), (xs[1], y0 - v[1] * scale),
           (xs[1], y0 - v[2] * scale), (xs[2], y0 - v[3] * scale),
           (xs[2], y0 - v[4] * scale), (xs[3], y0 - v[5] * scale)]
    d.line(pts, fill=BLACK, width=2)
    n = 24
    for k in range(3):
        a, b = xs[k], xs[k + 1]
        va, vb = pts[2 * k][1], pts[2 * k + 1][1]
        for i in range(n + 1):
            t = i / n
            x = a + (b - a) * t
            yy = va + (vb - va) * t
            d.line([(x, y0), (x, yy)], fill=BLACK, width=1)
    d.text((xs[0] + 4, y0 - v[0] * scale - 24), f"+{v[0]:.2f}", fill=BLACK, font=F14)
    d.text((xs[1] - 8, y0 - v[2] * scale - 24), f"+{v[2]:.2f}", fill=BLACK, font=F14)
    d.text((xs[3] - 60, y0 - v[5] * scale + 6), f"{v[5]:.2f}", fill=BLACK, font=F14)
    for i in range(3):
        dim(d, xs[i], xs[i + 1], y0 + 66, span_label)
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
    rails = r.get("scaffold_rails")
    col = r.get("column_formwork")
    slab = r.get("slab_formwork")

    def add(path, caption, width):
        manifest.append({"file": path, "caption": f"图{len(manifest) + 1}  {caption}", "width": width})

    if sc:
        p = os.path.join(out, "fig_scaffold.png")
        scaffold_elev(p, sc["参数"]["H"], sc["参数"]["la"])
        add(p, f"落地式双排脚手架立面示意（H={sc['参数']['H']}m）", 380)
    if rails:
        q_long = rails["纵杆"]["q"]
        la = rails["参数"]["la"]
        span = str(int(la * 1000))
        p1 = os.path.join(out, "fig_rail_long_calc.png")
        beam_3span(p1, f"q={q_long} kN/m", span)
        add(p1, f"纵向水平杆计算简图（三跨连续梁，q={q_long} kN/m，l={span} mm）", 500)
        p2 = os.path.join(out, "fig_rail_long_moment.png")
        moment_3span(p2, [rails["纵杆"]["M_端跨"], rails["纵杆"]["M_支座"], rails["纵杆"]["M_中跨"]], span)
        add(p2, f"纵向水平杆弯矩图（Mmax={rails['纵杆']['M_kNm']} kN·m）", 500)
        p3 = os.path.join(out, "fig_rail_long_shear.png")
        shear_3span(p3, q_long, la, span)
        add(p3, f"纵向水平杆剪力图（支座反力 V={rails['纵杆']['V']} kN）", 500)
        p4 = os.path.join(out, "fig_rail_long_deflect.png")
        deflect_simple(p4, f"νmax={rails['纵杆']['nu']} mm", span)
        add(p4, f"纵向水平杆挠度图（νmax={rails['纵杆']['nu']} mm）", 500)
        lb = rails["参数"]["lb"]
        span_b = str(int(lb * 1000))
        p5 = os.path.join(out, "fig_rail_cross_calc.png")
        beam_2point(p5, f"F={rails['横杆']['F']} kN", span_b)
        add(p5, f"横向水平杆计算简图（简支梁，F={rails['横杆']['F']} kN，l={span_b} mm）", 500)
        p6 = os.path.join(out, "fig_rail_cross_moment.png")
        moment_2point(p6, f"Mmax={rails['横杆']['M_kNm']} kN·m", span_b)
        add(p6, f"横向水平杆弯矩图（Mmax={rails['横杆']['M_kNm']} kN·m）", 500)
        p7 = os.path.join(out, "fig_rail_cross_deflect.png")
        deflect_simple(p7, f"νmax={rails['横杆']['nu']} mm", span_b)
        add(p7, f"横向水平杆挠度图（νmax={rails['横杆']['nu']} mm）", 500)
    if fw:
        span_s = str(fw["参数"]["次楞间距"])
        q_face = f"q={fw['荷载']['q_design']} kN/m²"
        p1 = os.path.join(out, "fig_face_calc.png")
        beam_simple(p1, q_face, span_s)
        add(p1, f"面板计算简图（q={fw['荷载']['q_design']} kN/m²，l={span_s} mm）", 460)
        p2 = os.path.join(out, "fig_face_moment.png")
        moment_simple(p2, f"Mmax={fw['面板']['M_kNm']} kN·m", span_s)
        add(p2, f"面板弯矩图（Mmax={fw['面板']['M_kNm']} kN·m）", 460)
        v_face = round(fw["荷载"]["q_design"] * int(span_s) / 1000 / 2, 3)
        p3 = os.path.join(out, "fig_face_shear.png")
        shear_simple(p3, f"{v_face} kN", span_s)
        add(p3, f"面板剪力图（Vmax={v_face} kN）", 460)
        p4 = os.path.join(out, "fig_face_deflect.png")
        deflect_simple(p4, f"νmax={fw['面板']['nu']} mm", span_s)
        add(p4, f"面板挠度图（νmax={fw['面板']['nu']} mm）", 460)
        span_l = str(fw["次楞"]["span_mm"])
        p5 = os.path.join(out, "fig_sec_calc.png")
        beam_simple(p5, f"q={fw['次楞']['q']} kN/m", span_l)
        add(p5, f"次楞计算简图（q={fw['次楞']['q']} kN/m，l={span_l} mm）", 460)
        p6 = os.path.join(out, "fig_sec_moment.png")
        moment_simple(p6, f"Mmax={fw['次楞']['M_kNm']} kN·m", span_l)
        add(p6, f"次楞弯矩图（Mmax={fw['次楞']['M_kNm']} kN·m）", 460)
        v_sec = round(fw["次楞"]["q"] * int(span_l) / 1000 / 2, 3)
        p7 = os.path.join(out, "fig_sec_shear.png")
        shear_simple(p7, f"{v_sec} kN", span_l)
        add(p7, f"次楞剪力图（Vmax={v_sec} kN）", 460)
        p8 = os.path.join(out, "fig_sec_deflect.png")
        deflect_simple(p8, f"νmax={fw['次楞']['nu']} mm", span_l)
        add(p8, f"次楞挠度图（νmax={fw['次楞']['nu']} mm）", 460)
    if col:
        span_s = str(col["参数"]["次楞间距"])
        p1 = os.path.join(out, "fig_col_face_moment.png")
        moment_simple(p1, f"Mmax={col['面板']['M_kNm']} kN·m", span_s)
        add(p1, f"柱模板面板弯矩图（Mmax={col['面板']['M_kNm']} kN·m）", 460)
        span_h = str(col["参数"]["柱箍间距"])
        p2 = os.path.join(out, "fig_col_sec_moment.png")
        moment_simple(p2, f"Mmax={col['次楞']['M_kNm']} kN·m", span_h)
        add(p2, f"柱模板次楞弯矩图（Mmax={col['次楞']['M_kNm']} kN·m）", 460)
        worst = max(col["柱箍"].values(), key=lambda d: d["sigma"])
        p3 = os.path.join(out, "fig_col_hoop_moment.png")
        moment_simple(p3, f"Mmax={worst['M_kNm']} kN·m", str(worst["span_mm"]))
        add(p3, f"柱箍弯矩图（Mmax={worst['M_kNm']} kN·m）", 460)
    if slab:
        span_s = str(slab["参数"]["次楞间距"])
        p1 = os.path.join(out, "fig_slab_face_moment.png")
        moment_simple(p1, f"Mmax={slab['面板']['M_kNm']} kN·m", span_s)
        add(p1, f"板模板面板弯矩图（Mmax={slab['面板']['M_kNm']} kN·m）", 460)
        p2 = os.path.join(out, "fig_slab_face_deflect.png")
        deflect_simple(p2, f"νmax={slab['面板']['nu']} mm", span_s)
        add(p2, f"板模板面板挠度图（νmax={slab['面板']['nu']} mm）", 460)
        span_l = str(int(float(slab["参数"]["立杆间距"].split("×")[1].rstrip("m")) * 1000))
        p3 = os.path.join(out, "fig_slab_sec_moment.png")
        moment_simple(p3, f"Mmax={slab['次楞']['M_kNm']} kN·m", span_l)
        add(p3, f"板模板次楞弯矩图（Mmax={slab['次楞']['M_kNm']} kN·m）", 460)
        p4 = os.path.join(out, "fig_slab_sec_deflect.png")
        deflect_simple(p4, f"νmax={slab['次楞']['nu']} mm", span_l)
        add(p4, f"板模板次楞挠度图（νmax={slab['次楞']['nu']} mm）", 460)
    if bm:
        span = str(int(bm["参数"]["跨度_m"] * 1000))
        p1 = os.path.join(out, "fig_3span_calc.png")
        beam_3span(p1, f"q={bm['荷载']['q_des']} kN/m", span)
        add(p1, f"三等跨连续梁计算简图（q={bm['荷载']['q_des']} kN/m，l={span} mm）", 500)
        p2 = os.path.join(out, "fig_3span_reaction.png")
        reaction_3span(p2, str(bm["反力"]["基本组合_中间支座Rmax"]))
        add(p2, f"三等跨连续梁支座反力图（Rmax={bm['反力']['基本组合_中间支座Rmax']} kN）", 500)
        p3 = os.path.join(out, "fig_3span_moment.png")
        moment_3span(p3, [bm["弯矩"]["端跨跨中"], bm["弯矩"]["中间支座负弯矩"], bm["弯矩"]["中跨跨中"]], span)
        add(p3, "三等跨连续梁弯矩图（单位 kN·m）", 500)

    with open(os.path.join(out, "figs_manifest.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
    print(f"生成 {len(manifest)} 张图 -> {out}")


if __name__ == "__main__":
    main()
