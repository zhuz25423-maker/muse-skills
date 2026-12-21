# -*- coding: utf-8 -*-
"""验证 build_doc.py 的 build_md() 能脱离 tencent-docx 环境单独跑出完整计算书 md。
原理：build_md() 是纯 Python 文本生成，只有文件顶部的 `from tencent_docx import Document`
导致整文件 import 失败；这里先在 sys.modules 里塞一个 stub 再 import。
用法：python test_build_md.py <params.json> <results.json> <output.md>
"""
import json
import sys
import types

stub = types.ModuleType("tencent_docx")
stub.Document = object
sys.modules["tencent_docx"] = stub

sys.path.insert(0, "/home/hatch/workspace/custom-skills/sod-calc-generator/scripts")
import build_doc  # noqa: E402

if len(sys.argv) < 4:
    print("用法: python test_build_md.py <params.json> <results.json> <output.md>")
    sys.exit(1)
p = json.load(open(sys.argv[1], encoding="utf-8"))
r = json.load(open(sys.argv[2], encoding="utf-8"))
md = build_doc.build_md(p, r)
with open(sys.argv[3], "w", encoding="utf-8") as f:
    f.write(md)
print(f"计算书 md 已生成：{sys.argv[3]}，{len(md)} 字，{md.count(chr(10)) + 1} 行")
print("残留 @@FIG 标记：", [line for line in md.splitlines() if "@@FIG" in line])
for key in ["纵向水平杆", "横向水平杆", "扣件抗滑移", "柱模板", "楼板模板",
            "对拉螺栓", "可调托座", "γ0"]:
    print(f"  含“{key}”: {key in md}")
