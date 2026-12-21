# -*- coding: utf-8 -*-
"""
施工组织设计计算核心（参数化版）
按国家规范公式计算：落地式双排脚手架、梁底模板支撑体系、三等跨连续梁支座反力。
v1.2 新增：纵向/横向水平杆 + 扣件抗滑移、柱模板、楼板模板；γ0 显式参数；修复城市字段 bug。
输入 params.json，输出 results.json。数值与品茗/GMJ 安全计算软件等效。

用法：
    python calc.py <params.json> <results.json>

规范依据：
    JGJ 130-2011 扣件式钢管脚手架安全技术规范
    JGJ 162-2008 建筑施工模板安全技术规范
    GB 50009-2012 建筑结构荷载规范（风压/雪压）
    GB 51210-2016 建筑施工脚手架安全技术统一标准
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


def calc_scaffold_rails(p):
    """脚手架纵向/横向水平杆 + 扣件抗滑移（JGJ130-2011 第 5.2.4 条）

    口径（2026-12-21 按已核实的 1# 验算 §3.2/§3.3，对齐范文附录 E）：
    - 纵杆：三跨连续梁。q = γG×(g + gK1×lb/(n+1)) + γQ×((QK1+QK2)×lb/(n+1))，
      n=横杆上纵杆根数（默认 2）；Mmax=0.1·q·la²；挠度 qk=g+gK1·lb/(n+1)（仅永久荷载），
      ν=0.677·qk·la⁴/(100EI) ≤ min(la/150,10)；支座反力 V=1.1·q·la，VK=1.1·qk·la。
    - 横杆：简支梁，跨度 lb，两根纵杆集中力 F=V 作用于三等分点 a=lb/3，
      另计自重 q=γG·g；Mmax=F·a+q·lb²/8；挠度 ν=FK·a·(3l²−4a²)/(24EI)，FK=VK；
      支座反力 R=F+q·lb/2（1# 验算略去自重项取 R=V，差 0.02kN 以内）。
    - 扣件抗滑：R=V（纵杆）/ R（横杆）≤ Rc=8kN（单扣件）。
    - 注意：范文横杆支座反力 Vmax=3.531≈2V（品茗口径，疑为两侧纵杆反力合计），
      与弯矩模型不一致，1# 口径取单侧支座反力，未采用范文值。
    """
    E = 206000.0
    la, lb = p["la"], p["lb"]
    g = STEEL["gk_per_m"]
    gK1 = p.get("q_board", 0.10)
    n = p.get("n_rail_long", 2)
    qk1 = p.get("q_live", 3.0)
    qk2 = p.get("q_live2", 0.0)
    gG, gQ = 1.2, 1.4
    W, I = STEEL["W"], STEEL["I"]
    f = STEEL["f"]

    # 纵向水平杆
    q_long = gG * (g + gK1 * lb / (n + 1)) + gQ * ((qk1 + qk2) * lb / (n + 1))
    qk_long = g + gK1 * lb / (n + 1)
    M_long = 0.1 * q_long * la * la
    sig_long = M_long * 1e6 / W
    nu_long = 0.677 * qk_long * (la * 1000) ** 4 / (100 * E * I)
    lim_long = min(la * 1000 / 150, 10.0)
    V_long = 1.1 * q_long * la
    VK_long = 1.1 * qk_long * la
    # 三跨连续梁弯矩系数：端跨跨中 0.08ql²，支座 −0.1ql²，中跨跨中 0.025ql²
    M_long_end = 0.08 * q_long * la * la
    M_long_neg = -0.1 * q_long * la * la
    M_long_mid = 0.025 * q_long * la * la

    # 横向水平杆（简支梁，两集中力 F 于三等分点）
    F = V_long
    FK = VK_long
    a = lb / 3
    q_cross = gG * g
    M_cross = F * a + q_cross * lb * lb / 8
    sig_cross = M_cross * 1e6 / W
    # 挠度：FK 为 kN，须 ×1000 化为 N（ν 单位 mm）；1# 验算值 0.24mm
    nu_cross = FK * 1000 * (a * 1000) * (3 * (lb * 1000) ** 2 - 4 * (a * 1000) ** 2) / (24 * E * I)
    lim_cross = min(lb * 1000 / 150, 10.0)
    R_cross = F + q_cross * lb / 2

    checks = {
        "纵杆抗弯": {"值": round(sig_long, 1), "限值": f, "满足": sig_long <= f},
        "纵杆挠度": {"值": round(nu_long, 2), "限值": round(lim_long, 1), "满足": nu_long <= lim_long},
        "横杆抗弯": {"值": round(sig_cross, 1), "限值": f, "满足": sig_cross <= f},
        "横杆挠度": {"值": round(nu_cross, 2), "限值": round(lim_cross, 1), "满足": nu_cross <= lim_cross},
        "扣件抗滑_纵杆": {"值": round(V_long, 3), "限值": 8.0, "满足": V_long <= 8.0},
        "扣件抗滑_横杆": {"值": round(R_cross, 3), "限值": 8.0, "满足": R_cross <= 8.0},
    }
    return {
        "参数": {"la": la, "lb": lb, "纵杆根数n": n, "脚手板自重": gK1,
                 "施工荷载QK1": qk1, "施工荷载QK2": qk2},
        "纵杆": {"q": round(q_long, 3), "qk": round(qk_long, 3),
                 "M_kNm": round(M_long, 3), "M_端跨": round(M_long_end, 3),
                 "M_支座": round(M_long_neg, 3), "M_中跨": round(M_long_mid, 3),
                 "sigma": round(sig_long, 1), "nu": round(nu_long, 2),
                 "lim": round(lim_long, 1), "V": round(V_long, 3), "VK": round(VK_long, 3)},
        "横杆": {"F": round(F, 3), "FK": round(FK, 3), "a_m": round(a, 3),
                 "q_self": round(q_cross, 3), "M_kNm": round(M_cross, 3),
                 "sigma": round(sig_cross, 1), "nu": round(nu_cross, 2),
                 "lim": round(lim_cross, 1), "R": round(R_cross, 3)},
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
    # 结构重要性系数 γ0（范文：梁模板 γ0=1，板模板 γ0=1.1；默认 1.0 不改变现有数值）。
    # γ0 只乘承载力验算的应力（σ=γ0·M/W、σ=γ0·N/(φA)），挠度不乘。
    gamma0 = p.get("gamma0", 1.0)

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
        "面板抗弯": {"值": round(gamma0 * sig_face, 2), "限值": fm_board, "满足": gamma0 * sig_face <= fm_board},
        "面板挠度": {"值": round(nu_face, 3), "限值": round(lim_face, 3), "满足": nu_face <= lim_face},
        "次楞抗弯": {"值": round(gamma0 * sig_sec, 2), "限值": fm_sec, "满足": gamma0 * sig_sec <= fm_sec},
        "次楞挠度": {"值": round(nu_sec, 3), "限值": round(lim_sec, 3), "满足": nu_sec <= lim_sec},
        "主楞抗弯": {"值": round(gamma0 * sig_main, 1), "限值": f, "满足": gamma0 * sig_main <= f},
        "立杆稳定": {"值": round(gamma0 * sig_col, 1), "限值": f, "满足": gamma0 * sig_col <= f},
    }
    return {
        "参数": {"梁截面": f"{b}×{hb}mm", "支架高": H_support, "立杆间距": f"{la}×{lb}m",
                 "步距": h_step, "面板厚": board_t, "次楞间距": sec_s, "gamma0": gamma0},
        "荷载": {"G": round(G, 2), "q_design": round(q_design, 2), "qk": round(qk, 2)},
        "面板": {"M_kNm": round(M_face, 4), "W_mm3": round(W_face), "I_mm4": round(I_face),
                 "sigma": round(gamma0 * sig_face, 2), "nu": round(nu_face, 3), "lim": round(lim_face, 3)},
        "次楞": {"q": round(q_sec, 3), "M_kNm": round(M_sec, 4), "W_mm3": round(W_sec),
                 "span_mm": round(l_sec * 1000), "sigma": round(gamma0 * sig_sec, 2),
                 "nu": round(nu_sec, 3), "lim": round(lim_sec, 3)},
        "主楞": {"q": round(q_main, 3), "M_kNm": round(M_main, 4), "sigma": round(gamma0 * sig_main, 1)},
        "立杆": {"N": round(N_col, 2), "l0": round(l0), "lambda": round(lam, 1),
                 "phi": round(ph, 3), "sigma": round(gamma0 * sig_col, 1)},
        "检查": checks,
        "结论": "全部满足" if all(c["满足"] for c in checks.values()) else "存在不满足项，需调整方案",
    }


def calc_column_formwork(p):
    """柱模板验算（范文附录 F 柱模板一节 + 已核实的 1# 验算 §4.4）

    口径：
    - 侧压力：F1=0.28·γc·t0·β·√V，F2=γc·H，G4k=min(F1,F2)；
      设计值 S=γ0·(1.35·0.9·G4k+1.4·0.9·Q2k)（γ0=1 默认；0.9 为荷载调整系数，
      范文 α=Ψcj=0.9，1# 同式）；标准值 Sk=G4k。t0 默认 5.71h（20℃，200/(T+15)）。
    - 面板：按范文取简支梁（1# 取三跨连续 0.1 系数，应力低 20%，此处取保守的简支），
      跨度=次楞间距；σ=M/W 不乘 γ0（范文写法）；挠度按 Sk。
    - 次楞：三跨连续梁，跨度=柱箍间距；线荷载 q=S×次楞间距（1# 口径；
      范文 q=(L/(m−1))·S 只在其 200mm 柱、m=2 时与次楞间距相等，大柱按次楞间距取）；
      M=0.1·q·l²，Vmax=0.6·q·l，τ=V·S0/(I·b)，ν=0.677·qk·l⁴/(100EI)，Rmax=1.1·q·l。
    - 柱箍：双钢管简支梁（1# 口径），q=S×柱箍间距；计算跨度 s 默认按范文公式
      s=(边长+(次楞高+48)×2)/(对拉螺栓根数+1)，可由 hoop_span_mm 覆盖
      （1# 500×500 柱取 0.6m，比公式值 0.398m 保守）；M=q·s²/8，Vmax=q·s/2，
      τ=V·S0/(I·b)（S0=6080mm³，I=2×107800，b=120mm，范文值），ν=5·qk·s⁴/(384EI)。
    - 对拉螺栓：按 1# 已核实口径取 tributary 法 N=S×柱箍间距×柱边长/每边根数
      （范文取柱箍支座反力 max(Rmax1,Rmax2)，两者模型不同，见 formulas.md）。
    """
    gamma_c = p.get("gamma_c", 24.0)
    L, B = p["col_L"], p["col_B"]            # 柱边长/边宽 mm
    H = p["col_H"]                            # 柱高 m
    sec_s = p.get("sec_s", 200)               # 次楞间距 mm
    hoop_b = p.get("hoop_spacing", 500)       # 柱箍间距 mm
    bolt_cap = p.get("bolt_cap", 17.8)        # 对拉螺栓容许拉力 kN（M14）
    bolts = p.get("bolts_per_side", 1)
    gamma0 = p.get("gamma0", 1.0)             # 只进 S 公式，不进强度式（范文）
    t0 = p.get("t0", 5.71)
    pour_v = p.get("pour_v", 2.0)
    beta = p.get("beta", 1.0)
    q2k = p.get("q2k", 2.0)                   # 下料水平荷载 kN/m²
    board_t = p.get("board_t", 18)
    fm_board, E_board = p.get("fm_board", 15.0), p.get("E_board", 6000)
    sec_w, sec_h = p.get("sec_w", 50), p.get("sec_h", 100)
    fm_sec, E_sec = p.get("fm_sec", 13.0), p.get("E_sec", 9000)
    deflect_div = p.get("deflect_div", 250)
    E_steel = 206000.0

    F1 = 0.28 * gamma_c * t0 * beta * math.sqrt(pour_v)
    F2 = gamma_c * H
    G4k = min(F1, F2)
    S = gamma0 * (1.35 * 0.9 * G4k + 1.4 * 0.9 * q2k)
    Sk = G4k

    # 面板：简支梁，取 1m 宽板带，跨度=次楞间距
    s_m = sec_s / 1000
    M_face = S * s_m * s_m / 8
    W_face = 1000 * board_t ** 2 / 6
    I_face = 1000 * board_t ** 3 / 12
    sig_face = M_face * 1e6 / W_face
    nu_face = 5 * Sk * sec_s ** 4 / (384 * E_board * I_face)
    lim_face = sec_s / deflect_div

    # 次楞：三跨连续梁，跨度=柱箍间距
    q_sec = S * s_m
    qk_sec = Sk * s_m
    l_sec = hoop_b / 1000
    M_sec = 0.1 * q_sec * l_sec * l_sec
    W_sec = sec_w * sec_h ** 2 / 6
    I_sec = sec_w * sec_h ** 3 / 12
    S0_sec = sec_w * sec_h ** 2 / 8
    sig_sec = M_sec * 1e6 / W_sec
    V_sec = 0.6 * q_sec * l_sec
    tau_sec = V_sec * 1000 * S0_sec / (I_sec * sec_w)
    nu_sec = 0.677 * qk_sec * (hoop_b) ** 4 / (100 * E_sec * I_sec)
    lim_sec = hoop_b / deflect_div
    R_sec = 1.1 * q_sec * l_sec

    # 柱箍：长边/短边分别算，取不利者
    W_hoop = 2 * STEEL["W"]
    I_hoop = 2 * STEEL["I"]
    S0_hoop = 6080.0
    b_hoop = 120.0
    q_hoop = S * hoop_b / 1000
    qk_hoop = Sk * hoop_b / 1000
    hoop = {}
    for name, side in (("长边", L), ("短边", B)):
        s_mm = p.get("hoop_span_mm") or (side + (sec_h + 48) * 2) / (bolts + 1)
        s = s_mm / 1000
        M_hp = q_hoop * s * s / 8
        sig_hp = M_hp * 1e6 / W_hoop
        V_hp = q_hoop * s / 2
        tau_hp = V_hp * 1000 * S0_hoop / (I_hoop * b_hoop)
        nu_hp = 5 * qk_hoop * s_mm ** 4 / (384 * E_steel * I_hoop)
        lim_hp = s_mm / deflect_div
        hoop[name] = {"span_mm": round(s_mm), "M_kNm": round(M_hp, 3),
                      "sigma": round(sig_hp, 1), "V_kN": round(V_hp, 2),
                      "tau": round(tau_hp, 2), "nu": round(nu_hp, 3),
                      "lim": round(lim_hp, 3), "Rmax": round(V_hp, 2)}
    worst = max(hoop.values(), key=lambda d: d["sigma"])

    # 对拉螺栓：tributary 法（1# 口径）
    N_bolt = S * (hoop_b / 1000) * (max(L, B) / 1000) / bolts

    checks = {
        "面板抗弯": {"值": round(sig_face, 2), "限值": fm_board, "满足": sig_face <= fm_board},
        "面板挠度": {"值": round(nu_face, 3), "限值": round(lim_face, 3), "满足": nu_face <= lim_face},
        "次楞抗弯": {"值": round(sig_sec, 2), "限值": fm_sec, "满足": sig_sec <= fm_sec},
        "次楞抗剪": {"值": round(tau_sec, 2), "限值": 2.0, "满足": tau_sec <= 2.0},
        "次楞挠度": {"值": round(nu_sec, 3), "限值": round(lim_sec, 3), "满足": nu_sec <= lim_sec},
        "柱箍抗弯": {"值": worst["sigma"], "限值": 205.0, "满足": worst["sigma"] <= 205.0},
        "柱箍抗剪": {"值": worst["tau"], "限值": 120.0, "满足": worst["tau"] <= 120.0},
        "柱箍挠度": {"值": worst["nu"], "限值": worst["lim"], "满足": worst["nu"] <= worst["lim"]},
        "对拉螺栓": {"值": round(N_bolt, 2), "限值": bolt_cap, "满足": N_bolt <= bolt_cap},
    }
    return {
        "参数": {"柱截面": f"{L}×{B}mm", "柱高": H, "次楞间距": sec_s,
                 "柱箍间距": hoop_b, "对拉螺栓": f"M14×{bolts}根/边" if bolts == 1 else f"{bolts}根/边",
                 "gamma0": gamma0, "t0_h": t0, "浇筑速度": pour_v},
        "侧压力": {"F1": round(F1, 2), "F2": round(F2, 2), "G4k": round(G4k, 2),
                   "S": round(S, 2), "Sk": round(Sk, 2)},
        "面板": {"M_kNm": round(M_face, 3), "sigma": round(sig_face, 2),
                 "nu": round(nu_face, 3), "lim": round(lim_face, 3)},
        "次楞": {"q": round(q_sec, 2), "M_kNm": round(M_sec, 3), "sigma": round(sig_sec, 2),
                 "V_kN": round(V_sec, 2), "tau": round(tau_sec, 2),
                 "nu": round(nu_sec, 3), "lim": round(lim_sec, 3), "Rmax": round(R_sec, 2)},
        "柱箍": hoop,
        "对拉螺栓": {"N": round(N_bolt, 2), "容许拉力": bolt_cap},
        "检查": checks,
        "结论": "全部满足" if all(c["满足"] for c in checks.values()) else "存在不满足项，需调整方案",
    }


def calc_slab_formwork(p):
    """楼板模板验算（范文附录 F 板模板一节 + 已核实的 1# 验算 §4.2）

    口径：
    - 荷载：G=g_board+24·t+1.1·t（t 为板厚 m；钢筋 1.1 按 1# 板口径，范文取 1.5）；
      可变控制 q1=1.2G+1.4(Qk+κ·QDK)，永久控制 q2=1.35G+1.4·0.7(Qk+κ·QDK)，
      q=max(q1,q2)；Qk=2.5，QDK=0.5（振捣/冲击），κ=1.1（范文值；
      1# 板取振捣 2.0 更保守，见 formulas.md）。
      挠度 qk=G+Qk（1# 口径，含施工荷载；范文挠度 qk 只取 G）。
    - 面板：简支梁（范文），跨度=次楞间距；σ=γ0·M/W；ν=5·qk·l⁴/(384EI) ≤ l/250。
    - 次楞：三跨连续梁，跨度=立杆横向间距 lb；M=0.1·q·l²；Vmax=0.6·q·l；
      τ=γ0·V·S0/(I·b)；ν=0.677·qk·l⁴/(100EI)；Rmax=1.1·q·l。
    - 主楞：木楞（范文，100×50 合并 2 根），三跨连续梁，跨度=立杆纵向间距 la；
      线荷载取次楞线荷载（1# 近似）；σ=γ0·M/W；τ=γ0·V·S0/(I·b0)；ν 同次楞式。
    - 立杆：顶部段 l01=1.155·1.215·(h+2a)，非顶部段 l02=1.155·1.951·h（范文 μ1/μ2）；
      N 取可变/永久控制组合的最大值，非顶部另加立杆自重 1.2·0.15·H（1# 口径）；
      σ=γ0·N/(φA)。可调托座：Rzmax=N_top ≤ 30kN。
    - γ0 默认 1.1（范文板模板，安全等级 1 级）；全部承载力验算式均乘 γ0。
    """
    gamma0 = p.get("gamma0", 1.1)
    t = p["slab_t"] / 1000
    la, lb = p["slab_la"], p["slab_lb"]
    h_step = p["slab_step"]
    H_support = p["support_h"]
    sec_s = p.get("sec_s", 300)
    board_t = p.get("board_t", 18)
    fm_board, E_board = p.get("fm_board", 15.0), p.get("E_board", 6000)
    sec_w, sec_h = p.get("sec_w", 50), p.get("sec_h", 100)
    fm_sec, E_sec = p.get("fm_sec", 13.0), p.get("E_sec", 9000)
    main_w, main_h, main_n = p.get("main_w", 100), p.get("main_h", 50), p.get("main_n", 2)
    fm_main, E_main = p.get("fm_main", 13.0), p.get("E_main", 9000)
    g_board = p.get("g_board", 0.5)
    gamma_c = p.get("gamma_c", 24.0)
    gamma_s = p.get("gamma_s_slab", 1.1)
    q_live = p.get("q_live", 2.5)
    q_vib = p.get("q_vib", 0.5)
    kappa = p.get("kappa", 1.1)
    deflect_div = p.get("deflect_div", 250)
    top_a = p.get("top_a", 0.3)
    A_steel = STEEL["A"]

    G = g_board + gamma_c * t + gamma_s * t
    q1 = 1.2 * G + 1.4 * (q_live + kappa * q_vib)
    q2 = 1.35 * G + 1.4 * 0.7 * (q_live + kappa * q_vib)
    q = max(q1, q2)
    qk = G + q_live

    # 面板：简支梁，取 1m 宽板带，跨度=次楞间距
    s_m = sec_s / 1000
    M_face = q * s_m * s_m / 8
    W_face = 1000 * board_t ** 2 / 6
    I_face = 1000 * board_t ** 3 / 12
    sig_face = gamma0 * M_face * 1e6 / W_face
    nu_face = 5 * qk * sec_s ** 4 / (384 * E_board * I_face)
    lim_face = sec_s / deflect_div

    # 次楞：三跨连续梁，跨度=lb
    q_sec = q * s_m
    qk_sec = qk * s_m
    M_sec = 0.1 * q_sec * lb * lb
    W_sec = sec_w * sec_h ** 2 / 6
    I_sec = sec_w * sec_h ** 3 / 12
    S0_sec = sec_w * sec_h ** 2 / 8
    sig_sec = gamma0 * M_sec * 1e6 / W_sec
    V_sec = 0.6 * q_sec * lb
    tau_sec = gamma0 * V_sec * 1000 * S0_sec / (I_sec * sec_w)
    nu_sec = 0.677 * qk_sec * (lb * 1000) ** 4 / (100 * E_sec * I_sec)
    lim_sec = lb * 1000 / deflect_div
    R_sec = 1.1 * q_sec * lb
    Rk_sec = 1.1 * qk_sec * lb

    # 主楞：木楞合并 main_n 根，三跨连续梁，跨度=la
    q_main = q_sec
    qk_main = qk_sec
    M_main = 0.1 * q_main * la * la
    W_main = main_n * main_w * main_h ** 2 / 6
    I_main = main_n * main_w * main_h ** 3 / 12
    S0_main = main_n * main_w * main_h ** 2 / 8
    b0_main = main_n * main_w
    sig_main = gamma0 * M_main * 1e6 / W_main
    V_main = 0.6 * q_main * la
    tau_main = gamma0 * V_main * 1000 * S0_main / (I_main * b0_main)
    nu_main = 0.677 * qk_main * (la * 1000) ** 4 / (100 * E_main * I_main)
    lim_main = la * 1000 / deflect_div
    R_main = 1.1 * q_main * la

    # 立杆：顶部 / 非顶部
    sec_self_area = (sec_w * sec_h / 1e6 * 5.0) / s_m   # 次楞自重面荷载 kN/m²（木方 5kN/m³）
    G1k_top = g_board + sec_self_area
    base = G1k_top + (gamma_c + gamma_s) * t
    live = q_live + kappa * q_vib
    N1 = 1.2 * base * la * lb + 1.4 * live * la * lb
    N2 = 1.35 * base * la * lb + 1.4 * 0.7 * live * la * lb
    N_top = max(N1, N2)
    l01 = 1.155 * 1.215 * (h_step + 2 * top_a) * 1000
    lam1 = l01 / STEEL["i"]
    ph1 = phi_of(lam1)
    sig_top = gamma0 * N_top * 1000 / (ph1 * A_steel)
    G1k_nt = G1k_top + H_support * 0.15 / (la * lb)
    base_nt = G1k_nt + (gamma_c + gamma_s) * t
    N3 = 1.2 * base_nt * la * lb + 1.4 * live * la * lb
    N4 = 1.35 * base_nt * la * lb + 1.4 * 0.7 * live * la * lb
    N_nt = max(N3, N4)
    l02 = 1.155 * 1.951 * h_step * 1000
    lam2 = l02 / STEEL["i"]
    ph2 = phi_of(lam2)
    sig_nt = gamma0 * N_nt * 1000 / (ph2 * A_steel)

    checks = {
        "面板抗弯": {"值": round(sig_face, 2), "限值": fm_board, "满足": sig_face <= fm_board},
        "面板挠度": {"值": round(nu_face, 3), "限值": round(lim_face, 3), "满足": nu_face <= lim_face},
        "次楞抗弯": {"值": round(sig_sec, 2), "限值": fm_sec, "满足": sig_sec <= fm_sec},
        "次楞抗剪": {"值": round(tau_sec, 2), "限值": 2.0, "满足": tau_sec <= 2.0},
        "次楞挠度": {"值": round(nu_sec, 3), "限值": round(lim_sec, 3), "满足": nu_sec <= lim_sec},
        "主楞抗弯": {"值": round(sig_main, 2), "限值": fm_main, "满足": sig_main <= fm_main},
        "主楞抗剪": {"值": round(tau_main, 2), "限值": 1.4, "满足": tau_main <= 1.4},
        "主楞挠度": {"值": round(nu_main, 3), "限值": round(lim_main, 3), "满足": nu_main <= lim_main},
        "立杆顶部稳定": {"值": round(sig_top, 1), "限值": 205.0, "满足": sig_top <= 205.0},
        "立杆非顶部稳定": {"值": round(sig_nt, 1), "限值": 205.0, "满足": sig_nt <= 205.0},
        "可调托座": {"值": round(N_top, 2), "限值": 30.0, "满足": N_top <= 30.0},
    }
    return {
        "参数": {"板厚": p["slab_t"], "板格": f"{p.get('slab_L', '')}×{p.get('slab_B', '')}m",
                 "支架高": H_support, "立杆间距": f"{la}×{lb}m", "步距": h_step,
                 "次楞间距": sec_s, "gamma0": gamma0},
        "荷载": {"G": round(G, 3), "q1_可变控制": round(q1, 3), "q2_永久控制": round(q2, 3),
                 "q": round(q, 3), "qk": round(qk, 3)},
        "面板": {"M_kNm": round(M_face, 4), "sigma": round(sig_face, 2),
                 "nu": round(nu_face, 3), "lim": round(lim_face, 3)},
        "次楞": {"q": round(q_sec, 3), "M_kNm": round(M_sec, 4), "sigma": round(sig_sec, 2),
                 "V_kN": round(V_sec, 3), "tau": round(tau_sec, 2),
                 "nu": round(nu_sec, 3), "lim": round(lim_sec, 3),
                 "Rmax": round(R_sec, 3), "Rkmax": round(Rk_sec, 3)},
        "主楞": {"q": round(q_main, 3), "M_kNm": round(M_main, 4), "sigma": round(sig_main, 2),
                 "V_kN": round(V_main, 3), "tau": round(tau_main, 2),
                 "nu": round(nu_main, 3), "lim": round(lim_main, 3), "Rmax": round(R_main, 3)},
        "立杆": {"N_top": round(N_top, 2), "l01": round(l01), "lambda1": round(lam1, 1),
                 "phi1": round(ph1, 3), "sig_top": round(sig_top, 1),
                 "N_nontop": round(N_nt, 2), "l02": round(l02), "lambda2": round(lam2, 1),
                 "phi2": round(ph2, 3), "sig_nontop": round(sig_nt, 1)},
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
    # 城市字段下传：calc_scaffold 只拿到 scaffold 子字典，顶层 city 须先注入（v1.1 bug 修复）
    sc_p = dict(p["scaffold"]) if p.get("scaffold") else None
    if sc_p is not None:
        sc_p["city"] = p.get("city", "")
    results = {
        "project": p["project"],
        "city": p.get("city", ""),
        # 纵横水平杆与扣件抗滑移随脚手架一起算（v1.2 新增；只做加法，老项不动）
        "scaffold": calc_scaffold(sc_p) if p.get("do_scaffold", True) and sc_p else None,
        "scaffold_rails": (calc_scaffold_rails(sc_p)
                           if p.get("do_scaffold", True) and sc_p and p.get("do_rails", True) else None),
        "formwork": calc_formwork(p["formwork"]) if p.get("do_formwork", True) else None,
        # 柱/板模板：只有 params 里给了对应小节才算；1# 示例参数没有这两节，回归不受影响
        "column_formwork": calc_column_formwork(p["column_formwork"]) if p.get("column_formwork") else None,
        "slab_formwork": calc_slab_formwork(p["slab_formwork"]) if p.get("slab_formwork") else None,
        "beam": calc_continuous_beam(p["beam"]) if p.get("do_beam", True) else None,
    }
    with open(sys.argv[2], "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    print("计算完成 ->", sys.argv[2])
    if results["scaffold"]:
        print("脚手架:", results["scaffold"]["结论"])
    if results["scaffold_rails"]:
        print("纵横水平杆/扣件:", results["scaffold_rails"]["结论"])
    if results["formwork"]:
        print("梁模板:", results["formwork"]["结论"])
    if results["column_formwork"]:
        print("柱模板:", results["column_formwork"]["结论"])
    if results["slab_formwork"]:
        print("板模板:", results["slab_formwork"]["结论"])
    if results["beam"]:
        print("三跨梁 Rmax(基本组合):", results["beam"]["反力"]["基本组合_中间支座Rmax"], "kN")


if __name__ == "__main__":
    main()
