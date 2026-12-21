# -*- coding: utf-8 -*-
"""1# 宿舍楼已知答案回归测试。

跑 calc.py（示例参数 = 已核实的 1# 宿舍楼参数），把关键结果与
2026-12-18 核实过的 塔吊脚手架模板选型验算.md 数值对照。

用法：python tests/check_1dorm.py
退出码 0 = 全部通过；1 = 有不通过项。

判定口径：
- 脚手架应力、连墙件、地基：±3%。验算 φ=0.188，脚本 φ 表（JGJ130 附录 C 插值）
  在 λ=196 时给 0.192，约 2% 的系统差在容差内；改 φ 表前先看这里。
- 允许搭设高度：±10%（同样受 φ 系统差影响）。
- 三跨梁 Rmax：±1%（纯系数计算，应严丝合缝）。
- 模板：只做冒烟检查（能跑、全部满足）。注意：脚本的模板模型是简化的
  梁底模型（简支梁、不计振捣荷载），与验算 §4 的板/梁/柱详细验算
  （三跨连续梁、含振捣荷载、侧压力、对拉螺栓）不是同一套数，
  不能拿验算 §4 的值来卡这里；详细模板验算以验算.md 为准。
"""
import json
import subprocess
import sys
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
PARAMS = SKILL_DIR / "assets" / "params_example.json"
EXPECTED = json.loads((Path(__file__).parent / "expected_1dorm.json").read_text(encoding="utf-8"))


def check(name, got, want, tol):
    ok = abs(got - want) <= abs(want) * tol
    print(f"{'PASS' if ok else 'FAIL'}  {name}: 算出 {got}，核实值 {want}，容差 ±{tol:.0%}（差 {got - want:+.3f}）")
    return ok


def main():
    out = Path("/tmp/sod-check-results.json")
    r = subprocess.run([sys.executable, str(SKILL_DIR / "scripts" / "calc.py"),
                        str(PARAMS), str(out)], capture_output=True, text=True)
    if r.returncode != 0:
        print("FAIL  calc.py 运行失败：", r.stderr.strip())
        return 1
    res = json.loads(out.read_text(encoding="utf-8"))
    sc, bm, fw = res["scaffold"], res["beam"], res["formwork"]
    exp = EXPECTED["values"]
    all_ok = True
    all_ok &= check("立杆稳定（不组合风）σ", sc["稳定"]["sig_nowind"], exp["sig_nowind"], 0.03)
    all_ok &= check("立杆稳定（组合风）σ", sc["稳定"]["sig_wind"], exp["sig_wind"], 0.03)
    all_ok &= check("连墙件轴向力 Nl", sc["连墙件"]["Nl"], exp["Nl"], 0.03)
    all_ok &= check("地基承载力 pk", sc["地基"]["pk"], exp["pk"], 0.03)
    all_ok &= check("允许搭设高度 Hs", sc["允许高度"], exp["Hs"], 0.10)
    all_ok &= check("三跨梁 Rmax（基本组合）", bm["反力"]["基本组合_中间支座Rmax"], exp["Rmax"], 0.01)
    fw_ok = fw is not None and fw["结论"] == "全部满足"
    print(f"{'PASS' if fw_ok else 'FAIL'}  模板冒烟检查：能跑且全部满足（简化模型，不对照验算 §4）")
    all_ok &= fw_ok
    print("全部通过" if all_ok else "有不通过项：先查参数，再查公式，不要改核实值来凑通过")
    return 0 if all_ok else 1


if __name__ == "__main__":
    sys.exit(main())
