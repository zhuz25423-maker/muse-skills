# -*- coding: utf-8 -*-
"""
施工组织设计计算核心（参数化版）
按国家规范公式计算：落地式双排脚手架、梁底模板支撑体系、三等跨连续梁支座反力。
输入 params.json，输出 results.json。数值与品茗/GMJ 安全计算软件等效。

用法：
    python calc.py <params.json> <results.json>

规范依据：
    JGJ 130-2011 扣件式钢管脚手架安全技术规范
    JGJ 162-2008 建筑施工模板安全技术规范
    GB 50009-2012 建筑结构荷载规范（风压/雪压）
"""
import json
import math
import sys

# ==================== 规范常量（一般不需改） ====================
# 钢管 Φ48×3.0 截面参数（JGJ130 附录B）
STEEL = {
    "A": 424.0,        # mm^2 截面积
    "I": 107800.0,     # mm^4 惯性矩
    "W": 4490.0,       # mm^3 截面模量
    "i": 15.9,         # mm 回转半径
    "f": 205.0,        # N/mm2 Q235 抗压强度设计值
    "gk_per_m": 0.0333,  # kN/m 钢管线重
}

# 稳定系数 φ 表（JGJ130 附录C，b 类截面 Q235），线性插值
PHI_TABLE = [
    (0, 1.000), (10, 0.992), (20, 0.970), (30, 0.936), (40, 0.899), (50, 0.856),
    (60, 0.807), (70, 0.751), (80, 0.688), (90, 0.621), (100, 0.555), (110, 0.493),
    (120, 0.437), (130, 0.387), (140, 0.345), (150, 0.308), (160, 0.276),
    (170, 0.249), (180, 0.225), (190, 0.204), (200, 0.185), (210, 0.169), (220, 0.154),
    (230, 0.141), (240, 0.129), (250, 0.119),
]


def phi_of(lam):
    if lam > 250:
        return 7320.0 / lam ** 2
    for (l1, p1), (l2, p2) in zip(PHI_TABLE, PHI_TABLE[1:]):
        if l1 <= lam <= l2:
            return p1 + (p2 - p1) * (lam - l1) / (l2 - l1)
    return 0.119


def wind_profile_mu_z(H, terrain="B"):
    """风压高度变化系数 μz，地面粗糙度 A/B/C/D 类（GB50009 8.2.1）。
    B 类：5m 以下取 1.00，5~10m 线性，10m=1.00，20m=1.23。
    简化线性插值，满足一般多层建筑精度。"""
    H = max(H, 5.0)
    if terrain == "B":
        if H <= 10:
            return 1.0 + (H - 5) / 5 * 0.0  # 5~10m 约 1.00
        return 1.0 + (1.23 - 1.0) * (H - 10) / 10
    if terrain == "C":
        return 0.65 + (0.80 - 0.65) * (H - 15) / 10 if H > 15 else 0.65
    if terrain == "A":
        return 1.09 + (1.23 - 1.09) * (H - 5) / 15
    return 1.0  # D 类较多情况保守取 1.0，实际按规范表


def calc_scaffold(p):
    """落地式双排脚手架验算

    口径说明（2026-12-21 按已核实的 1# 宿舍楼验算 塔吊脚手架模板选型验算.md 对齐）：
    - 构配件自重按验算口径：脚手板 NG2_board = q_board*n_board*la*lb/2（只计 lb 宽，不含内立杆距墙 a）；
      栏杆挡脚板 NG2_rail = q_rail*n_rail*la（只在外侧通长，不除以 2）。
    - 风荷载 μz 允许在 params 里直接指定：mu_z（立杆风荷载用，1# 取 C 类 10m 代表值 0.65）、
      mu_z_top（连墙件用，1# 取 C 类顶部 0.80）；不指定时按 terrain 从 GB50009 表 8.2.1 插值。
    - 风弯矩默认 JGJ130 公式；mw_mode="gb51210" 时按 GB51210-2016 第 6.2.6 条
      Mwk=0.05*ξ1*wk*la*H1^2，Mwd=Ψw*γQ*Mwk（1# 用此口径，ξ1=0.6，Ψw=0.6，H1=两步高）。
    - 允许搭设高度按 JGJ130-2011 第 5.2.10 条全式：Hs=[φAf-(1.2*NG2k+1.4*NQk)]/(1.2*gk)。
    """
    A, W, i, f = STEEL["A"], STEEL["W"], STEEL["i"], STEEL["f"]
    H, la, lb, h, a = p["H"], p["la"], p["lb"], p["h"], p["a"]
    w0 = p["wind_w10"]          # 10 年重现期基本风压（脚手架用）
    terrain = p.get("terrain", "B")
    mu_s = p.get("mu_s", 0.80)  # 密目网全封闭体型系数
    q_board, n_board = p.get("q_board", 0.10), p.get("n_board", 2)
    q_rail, n_rail = p.get("q_rail", 0.17), p.get("n_rail", 2)
    q_net = p.get("q_net", 0.01)
    q_live, n_live = p.get("q_live", 3.0), p.get("n_live", 1)
    gk = p.get("gk", 0.1168)
    k_mu = p.get("k_mu", 1.5)   # 计算长度系数
    wall_steps, wall_spans = p.get("wall_steps", 2), p.get("wall_spans", 2)
    n0 = p.get("wall_n0", 5.0)
    fastener_cap = p.get("fastener_cap", 12.0)  # 双扣件抗滑 12kN
    fak, kc = p["fak"], p.get("kc", 0.5)
    Ab = p.get("pad_area", 0.25)

    NG1k = gk * H
    NG2_board = q_board * n_board * la * lb / 2
    NG2_rail = q_rail * n_rail * la
    NG2_net = q_net * la * H
    NG2k = NG2_board + NG2_rail + NG2_net
    NQk = q_live * n_live * la * lb / 2

    mu_z = p.get("mu_z") if p.get("mu_z") is not None else wind_profile_mu_z(H, terrain)
    mu_z_top = p.get("mu_z_top", mu_z)
    wk = mu_z * mu_s * w0
    wk_top = mu_z_top * mu_s * w0

    N_nowind = 1.2 * (NG1k + NG2k) + 1.4 * NQk
    N_wind = 1.2 * (NG1k + NG2k) + 0.9 * 1.4 * NQk

    l0 = 1.155 * k_mu * h * 1000
    lam = l0 / i
    ph = phi_of(lam)
    mw_mode = p.get("mw_mode", "jgj130")
    if mw_mode == "gb51210":
        xi1 = p.get("xi1", 0.6)
        psi_w = p.get("psi_w", 0.6)
        H1 = wall_steps * h
        Mwk = 0.05 * xi1 * wk * la * H1 * H1
        Mw = psi_w * 1.4 * Mwk
    else:
        Mwk = 0.9 * 1.4 * wk * la * h * h / 10
        Mw = Mwk
    Mw_Nmm = Mw * 1e6

    sig_nowind = N_nowind * 1000 / (ph * A)
    sig_wind = N_wind * 1000 / (ph * A) + Mw_Nmm / W

    Aw = wall_steps * h * wall_spans * la
    Nlw = 1.4 * wk_top * Aw
    Nl = Nlw + n0

    Nk = NG1k + NG2k + NQk
    pk = Nk / Ab
    fg = kc * fak
    Hs = (ph * A * f / 1000 - (1.2 * NG2k + 1.4 * NQk)) / (1.2 * gk)

    checks = {
        "立杆稳定_不组合风": {"值": round(sig_nowind, 1), "限值": f, "满足": sig_nowind <= f},
        "立杆稳定_组合风": {"值": round(sig_wind, 1), "限值": f, "满足": sig_wind <= f},
        "连墙件轴向力": {"值": round(Nl, 2), "限值": fastener_cap, "满足": Nl <= fastener_cap},
        "地基承载力": {"值": round(pk, 1), "限值": round(fg, 1), "满足": pk <= fg},
        "允许搭设高度": {"值": round(Hs, 1), "限值": H, "满足": Hs >= H},
    }
    return {
        "参数": {"H": H, "la": la, "lb": lb, "h": h, "a": a, "w0_10年": w0,
                 "城市": p.get("city", ""), "地面粗糙度": terrain},
        "荷载": {
            "NG1k": round(NG1k, 3), "NG2_board": round(NG2_board, 3),
            "NG2_rail": round(NG2_rail, 3), "NG2_net": round(NG2_net, 3),
            "NG2k": round(NG2k, 3), "NQk": round(NQk, 3),
            "mu_z": round(mu_z, 3), "mu_z_top": round(mu_z_top, 3),
            "mu_s": mu_s, "wk": round(wk, 4), "wk_top": round(wk_top, 4),
            "N_nowind": round(N_nowind, 3), "N_wind": round(N_wind, 3),
        },
        "稳定": {
            "l0_mm": round(l0), "lambda": round(lam, 1), "phi": round(ph, 3),
            "mw_mode": mw_mode,
            "Mwk_kNm": round(Mwk, 4), "Mw_kNm": round(Mw, 4), "Mw_Nmm": round(Mw_Nmm),
            "sig_nowind": round(sig_nowind, 1), "sig_wind": round(sig_wind, 1),
        },
        "连墙件": {
            "Aw": round(Aw, 2), "Nlw": round(Nlw, 2), "n0": n0,
            "Nl": round(Nl, 2), "布置": f"{wall_steps}步{wall_spans}跨", "限值": fastener_cap,
        },
        "地基": {"Nk": round(Nk, 3), "Ab": Ab, "pk": round(pk, 1), "fak": fak, "kc": kc, "fg": round(fg, 1)},
        "允许高度": round(Hs, 1),
        "检查": checks,
        "结论": "全部满足" if all(c["满足"] for c in checks.values()) else "存在不满足项，需调整方案",
    }


def calc_formwork(p):
    """梁底模板支撑体系验算"""
    f = STEEL["f"]
    A_steel, W_steel = STEEL["A"], STEEL["W"]
    b, hb = p["beam_b"], p["beam_h"]      # 梁宽、梁高 mm
    H_support = p["support_h"]             # 支架高度 m
    la, lb = p["form_la"], p["form_lb"]    # 立杆纵横距 m
    h_step = p["form_step"]                # 步距 m
    board_t = p["board_t"]                 # 面板厚 mm
    sec_w, sec_h, sec_s = p["sec_w"], p["sec_h"], p["sec_s"]  # 次楞宽高mm、间距mm
    fm_board, E_board = p["fm_board"], p["E_board"]
    fm_sec, E_sec = p["fm_sec"], p["E_sec"]
    gamma_c, gamma_s = p.get("gamma_c", 24.0), p.get("gamma_s", 1.5)
    q_live = p.get("form_q_live", 2.5)
    g_board = p.get("g_board", 0.35)
    deflect_div = p.get("deflect_div", 250)

    G = g_board + gamma_c * hb / 1000 + gamma_s * hb / 1000
    q_design = 1.2 * G + 1.4 * q_live
    qk = G + q_live

    # 面板：简支梁，跨度=次楞间距 s，取1m宽板带
    s = sec_s / 1000
    M_face = q_design * 1.0 * s * s / 8
    W_face = 1000 * board_t ** 2 / 6
    I_face = 1000 * board_t ** 3 / 12
    sig_face = M_face * 1e6 / W_face
    nu_face = 5 * qk * sec_s ** 4 / (384 * E_board * I_face)
    lim_face = sec_s / deflect_div

    # 次楞：简支梁，跨度=主楞间距(取立杆纵距 la)
    q_sec = q_design * s
    l_sec = la
    M_sec = q_sec * l_sec ** 2 / 8
    W_sec = sec_w * sec_h ** 2 / 6
    I_sec = sec_w * sec_h ** 3 / 12
    sig_sec = M_sec * 1e6 / W_sec
    qk_sec = qk * s
    nu_sec = 5 * qk_sec * (l_sec * 1000) ** 4 / (384 * E_sec * I_sec)
    lim_sec = l_sec * 1000 / deflect_div

    # 主楞：双钢管，跨度=立杆纵距 la，梁宽一半线荷载
    # W 取两根钢管截面模量之和（2×4490），见 references/formulas.md
    q_main = q_design * (b / 1000) / 2
    M_main = q_main * la ** 2 / 8
    sig_main = M_main * 1e6 / (2 * W_steel)

    # 立杆稳定
    N_col = q_design * la * lb
    l0 = 1.155 * 1.2 * h_step * 1000
    lam = l0 / STEEL["i"]
    ph = phi_of(lam)
    sig_col = N_col * 1000 / (ph * A_steel)

    checks = {
        "面板抗弯": {"值": round(sig_face, 2), "限值": fm_board, "满足": sig_face <= fm_board},
        "面板挠度": {"值": round(nu_face, 3), "限值": round(lim_face, 3), "满足": nu_face <= lim_face},
        "次楞抗弯": {"值": round(sig_sec, 2), "限值": fm_sec, "满足": sig_sec <= fm_sec},
        "次楞挠度": {"值": round(nu_sec, 3), "限值": round(lim_sec, 3), "满足": nu_sec <= lim_sec},
        "主楞抗弯": {"值": round(sig_main, 1), "限值": f, "满足": sig_main <= f},
        "立杆稳定": {"值": round(sig_col, 1), "限值": f, "满足": sig_col <= f},
    }
    return {
        "参数": {"梁截面": f"{b}×{hb}mm", "支架高": H_support, "立杆间距": f"{la}×{lb}m",
                 "步距": h_step, "面板厚": board_t, "次楞间距": sec_s},
        "荷载": {"G": round(G, 2), "q_design": round(q_design, 2), "qk": round(qk, 2)},
        "面板": {"M_kNm": round(M_face, 4), "W_mm3": round(W_face), "I_mm4": round(I_face),
                 "sigma": round(sig_face, 2), "nu": round(nu_face, 3), "lim": round(lim_face, 3)},
        "次楞": {"q": round(q_sec, 3), "M_kNm": round(M_sec, 4), "W_mm3": round(W_sec),
                 "span_mm": round(l_sec * 1000), "sigma": round(sig_sec, 2),
                 "nu": round(nu_sec, 3), "lim": round(lim_sec, 3)},
        "主楞": {"q": round(q_main, 3), "M_kNm": round(M_main, 4), "sigma": round(sig_main, 1)},
        "立杆": {"N": round(N_col, 2), "l0": round(l0), "lambda": round(lam, 1),
                 "phi": round(ph, 3), "sigma": round(sig_col, 1)},
        "检查": checks,
        "结论": "全部满足" if all(c["满足"] for c in checks.values()) else "存在不满足项，需调整方案",
    }


def calc_continuous_beam(p):
    """三等跨连续梁支座反力（对应结构力学求解器）
    g_line：板底永久荷载标准值 kN/m²（=模板自重+混凝土+钢筋，见 params 说明）。
            可直接给定，或由 slab_t 自动算：0.35 + 24*t + 1.1*t。"""
    L = p["span"]                      # 每跨跨度 m
    sec_s = p["cb_sec_s"] / 1000       # 次楞间距 m
    q_live = p.get("form_q_live", 2.5)
    if "g_line" in p:
        g_line = p["g_line"]
    else:
        slab_t = p["slab_t"] / 1000
        g_line = 0.35 + 24.0 * slab_t + 1.1 * slab_t
    q_std = (g_line + q_live) * sec_s
    q_des = (1.2 * g_line + 1.4 * q_live) * sec_s

    # 三等跨连续梁满跨均布荷载内力系数
    R_end_std, R_mid_std = 0.4 * q_std * L, 1.1 * q_std * L
    R_end_des, R_mid_des = 0.4 * q_des * L, 1.1 * q_des * L
    M_mid_support = -0.1 * q_des * L ** 2
    M_end_span = 0.08 * q_des * L ** 2
    M_mid_span = 0.025 * q_des * L ** 2
    return {
        "参数": {"跨数": 3, "跨度_m": L, "板厚_mm": p["slab_t"], "次楞间距_mm": p["cb_sec_s"]},
        "荷载": {"g_line": round(g_line, 3), "q_std": round(q_std, 3), "q_des": round(q_des, 3)},
        "反力": {
            "标准组合_端支座": round(R_end_std, 3), "标准组合_中间支座Rmax": round(R_mid_std, 3),
            "基本组合_端支座": round(R_end_des, 3), "基本组合_中间支座Rmax": round(R_mid_des, 3),
        },
        "弯矩": {
            "端跨跨中": round(M_end_span, 3), "中跨跨中": round(M_mid_span, 3),
            "中间支座负弯矩": round(M_mid_support, 3),
        },
    }


def main():
    if len(sys.argv) < 3:
        print("用法: python calc.py <params.json> <results.json>")
        sys.exit(1)
    with open(sys.argv[1], encoding="utf-8") as f:
        p = json.load(f)
    results = {
        "project": p["project"],
        "city": p.get("city", ""),
        "scaffold": calc_scaffold(p["scaffold"]) if p.get("do_scaffold", True) else None,
        "formwork": calc_formwork(p["formwork"]) if p.get("do_formwork", True) else None,
        "beam": calc_continuous_beam(p["beam"]) if p.get("do_beam", True) else None,
    }
    with open(sys.argv[2], "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    print("计算完成 ->", sys.argv[2])
    if results["scaffold"]:
        print("脚手架:", results["scaffold"]["结论"])
    if results["formwork"]:
        print("模板:", results["formwork"]["结论"])
    if results["beam"]:
        print("三跨梁 Rmax(基本组合):", results["beam"]["反力"]["基本组合_中间支座Rmax"], "kN")


if __name__ == "__main__":
    main()
