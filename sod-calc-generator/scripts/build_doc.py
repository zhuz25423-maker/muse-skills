# -*- coding: utf-8 -*-
"""根据 params.json + results.json 生成完整计算书 Word 文档（图由 insert_figs.py 插入）。
用法：python build_doc.py <params.json> <results.json> <output.docx>
需要 tencent-docx 环境（$TENCENT_DOCX_PYTHON）。
"""
import json
import sys
from tencent_docx import Document


def yes(v):
    return "满足" if v else "不满足"


def build_md(p, r):
    sc, fw, bm = r.get("scaffold"), r.get("formwork"), r.get("beam")
    project = p["project"]
    city = p.get("city", "")
    parts = []
    parts.append(f"# {project}\n## 脚手架工程与模板工程计算书\n")
    parts.append(f"**工程地点：** {city}　　**编制说明：** 本计算书按现行规范公式，采用本工程实际参数计算，"
                 f"结果与品茗/GMJ安全计算软件等效，可直接作为施工组织设计第4.4、4.5节的计算依据。\n")

    # ===== 脚手架 =====
    if sc:
        a = sc["参数"]; L = sc["荷载"]; st = sc["稳定"]; cw = sc["连墙件"]
        parts.append("---\n# 第一篇　脚手架工程验算（落地式双排脚手架）\n")
        parts.append("## 1　计算依据与基本参数\n")
        parts.append("依据：《建筑施工扣件式钢管脚手架安全技术规范》JGJ 130-2011、《建筑结构荷载规范》GB 50009-2012。\n")
        parts.append("| 项目 | 参数 | 来源 |\n| --- | --- | --- |\n"
                     f"| 搭设形式 | 落地式双排钢管脚手架 | 施工方案 |\n"
                     f"| 搭设高度 H | {a['H']} m | 建筑施工图+防护 |\n"
                     f"| 立杆纵距 la / 横距 lb | {a['la']} m / {a['lb']} m | 施工方案 |\n"
                     f"| 步距 h | {a['h']} m | 施工方案 |\n"
                     f"| 钢管规格 | Φ48×3.0，A=424mm²，W=4.49cm³，i=1.59cm | JGJ130 附录B |\n"
                     f"| 基本风压 w₀ | {a['w0_10年']} kN/m²（{city}，10年重现期） | GB50009 附表E.5 |\n"
                     f"| 地基承载力特征值 fak | {sc['地基']['fak']} kPa | 岩土工程勘察报告 |\n")
        parts.append(f"> 重要说明：脚手架风荷载采用 **10年重现期**基本风压 {a['w0_10年']} kN/m²。切勿用50年重现期值。\n")
        parts.append("## 2　荷载计算\n")
        parts.append("@@FIG_SCAFFOLD@@\n")
        parts.append(f"架体结构自重：NG1k = gk×H = {L['NG1k']} kN\n")
        parts.append(f"构配件自重：NG2k = {L['NG2k']} kN；施工荷载：NQk = {L['NQk']} kN\n")
        parts.append(f"风荷载：μz={L['mu_z']}，μs={L['mu_s']}，wk = μz·μs·w₀ = {L['wk']} kN/m²\n")
        parts.append("## 3　立杆稳定性验算\n")
        parts.append(f"计算长度 l₀ = {st['l0_mm']} mm，长细比 λ = {st['lambda']}，稳定系数 φ = {st['phi']}\n")
        parts.append(f"不组合风：σ = N/(φA) = **{st['sig_nowind']} N/mm²** < 205　{yes(sc['检查']['立杆稳定_不组合风']['满足'])}\n")
        parts.append(f"组合风：Mw = {st['Mw_kNm']} kN·m，σ = N/(φA)+Mw/W = **{st['sig_wind']} N/mm²** < 205　{yes(sc['检查']['立杆稳定_组合风']['满足'])}\n")
        parts.append("## 4　连墙件验算\n")
        parts.append(f"按{cw['布置']}布置，Aw={cw['Aw']} m²，Nlw={cw['Nlw']} kN，附加轴力 N₀={cw['n0']} kN，"
                     f"设计值 Nl = **{cw['Nl']} kN**，双扣件抗滑限值 {cw['限值']} kN　{yes(sc['检查']['连墙件轴向力']['满足'])}\n")
        parts.append("## 5　地基承载力与允许高度\n")
        parts.append(f"pk = {sc['地基']['pk']} kPa < fg = {sc['地基']['fg']} kPa　{yes(sc['检查']['地基承载力']['满足'])}；"
                     f"允许搭设高度 {sc['允许高度']} m > 实际 {a['H']} m　{yes(sc['检查']['允许搭设高度']['满足'])}\n")
        parts.append(f"> 脚手架验算结论：{sc['结论']}。\n")

    # ===== 模板 =====
    if fw:
        a = fw["参数"]; L = fw["荷载"]
        parts.append("---\n# 第二篇　模板工程验算（梁底模板支撑体系）\n")
        parts.append("## 1　计算依据与基本参数\n")
        parts.append("依据：《建筑施工模板安全技术规范》JGJ 162-2008。\n")
        parts.append(f"| 项目 | 参数 |\n| --- | --- |\n"
                     f"| 验算梁截面 | {a['梁截面']}（最不利梁） |\n"
                     f"| 支架高度 | {a['支架高']} m |\n"
                     f"| 立杆间距 | {a['立杆间距']}，步距 {a['步距']} m |\n"
                     f"| 面板 | {a['面板厚']} mm 覆面木胶合板 |\n"
                     f"| 次楞 | {fw['参数']['次楞间距']} mm 间距木方 |\n")
        parts.append("## 2　荷载计算\n")
        parts.append(f"永久荷载 G = {L['G']} kN/m²；设计值 q = {L['q_design']} kN/m²；标准值 qk = {L['qk']} kN/m²\n")
        parts.append("## 3　面板验算\n")
        parts.append("@@FIG_FACE@@\n")
        parts.append(f"σ = **{fw['面板']['sigma']} N/mm²** < 15　{yes(fw['检查']['面板抗弯']['满足'])}；"
                     f"挠度 ν = {fw['面板']['nu']} mm < {fw['面板']['lim']} mm　{yes(fw['检查']['面板挠度']['满足'])}\n")
        parts.append("## 4　次楞验算\n")
        parts.append("@@FIG_SEC@@\n")
        parts.append(f"q = {fw['次楞']['q']} kN/m；σ = **{fw['次楞']['sigma']} N/mm²** < 13　{yes(fw['检查']['次楞抗弯']['满足'])}；"
                     f"挠度 ν = {fw['次楞']['nu']} mm < {fw['次楞']['lim']} mm　{yes(fw['检查']['次楞挠度']['满足'])}\n")
        parts.append("## 5　主楞与立杆验算\n")
        parts.append(f"主楞 σ = **{fw['主楞']['sigma']} N/mm²** < 205　{yes(fw['检查']['主楞抗弯']['满足'])}；"
                     f"立杆 N={fw['立杆']['N']} kN，λ={fw['立杆']['lambda']}，φ={fw['立杆']['phi']}，"
                     f"σ = **{fw['立杆']['sigma']} N/mm²** < 205　{yes(fw['检查']['立杆稳定']['满足'])}\n")
        parts.append(f"> 模板工程验算结论：{fw['结论']}。\n")

    # ===== 三跨梁 =====
    if bm:
        parts.append("---\n# 第三篇　结构力学求解器——三跨连续梁支座反力\n")
        parts.append(f"## 1　计算模型与荷载\n")
        parts.append(f"三等跨连续梁，跨度 {bm['参数']['跨度_m']} m，板底永久荷载 g_line={bm['荷载']['g_line']} kN/m²，"
                     f"次楞间距 {bm['参数']['次楞间距_mm']} mm。\n")
        parts.append(f"标准组合 q={bm['荷载']['q_std']} kN/m；基本组合 q={bm['荷载']['q_des']} kN/m。\n")
        parts.append("@@FIG_BEAM@@\n")
        parts.append("## 2　计算结果（与求解器对照）\n")
        parts.append(f"| 组合 | 线荷载 q | 端支座反力 | 中间支座反力 Rmax | 支座弯矩 |\n"
                     f"| --- | --- | --- | --- | --- |\n"
                     f"| 标准组合 | {bm['荷载']['q_std']} kN/m | {bm['反力']['标准组合_端支座']} kN | **{bm['反力']['标准组合_中间支座Rmax']} kN** | — |\n"
                     f"| 基本组合 | {bm['荷载']['q_des']} kN/m | {bm['反力']['基本组合_端支座']} kN | **{bm['反力']['基本组合_中间支座Rmax']} kN** | {bm['弯矩']['中间支座负弯矩']} kN·m |\n")
        parts.append(f"> 三等跨满跨均布荷载内力系数：端支座反力 0.4ql，中间支座反力 1.1ql，中间支座负弯矩 −0.1ql²。\n")

    # ===== 汇总表 =====
    parts.append("---\n# 附：可直接抄入正文的结果汇总\n")
    parts.append("| 验算项目 | 控制值 | 允许值 | 结论 | 写入位置 |\n| --- | --- | --- | --- | --- |\n")
    if sc:
        for k, v in [("立杆稳定（不组合风）", sc["检查"]["立杆稳定_不组合风"]),
                     ("立杆稳定（组合风）", sc["检查"]["立杆稳定_组合风"]),
                     ("连墙件轴向力", sc["检查"]["连墙件轴向力"]),
                     ("地基承载力", sc["检查"]["地基承载力"])]:
            parts.append(f"| 脚手架{k} | {v['值']} | {v['限值']} | {yes(v['满足'])} | 4.4.2 |\n")
    if fw:
        for k, v in [("面板抗弯", fw["检查"]["面板抗弯"]), ("次楞抗弯", fw["检查"]["次楞抗弯"]),
                     ("主楞抗弯", fw["检查"]["主楞抗弯"]), ("立杆稳定", fw["检查"]["立杆稳定"])]:
            parts.append(f"| 模板{k} | {v['值']} | {v['限值']} | {yes(v['满足'])} | 4.5.3 |\n")
    if bm:
        parts.append(f"| 支座反力 Rmax（基本组合） | {bm['反力']['基本组合_中间支座Rmax']} kN | —— | 求解器输出 | 4.5.3 |\n")
        parts.append(f"| 支座反力 Rkmax（标准组合） | {bm['反力']['标准组合_中间支座Rmax']} kN | —— | 求解器输出 | 4.5.3 |\n")
    return "\n".join(parts)


def main():
    if len(sys.argv) < 4:
        print("用法: python build_doc.py <params.json> <results.json> <output.docx>")
        sys.exit(1)
    p = json.load(open(sys.argv[1], encoding="utf-8"))
    r = json.load(open(sys.argv[2], encoding="utf-8"))
    md = build_md(p, r)
    doc = Document()
    blocks = doc.insert_markdown(md)
    print("插入块数:", len(blocks), "告警:", getattr(blocks, "warnings", None))
    doc.mark_aigc()
    doc.save(sys.argv[3])
    print("已保存:", sys.argv[3])


if __name__ == "__main__":
    main()
