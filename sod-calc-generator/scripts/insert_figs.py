# -*- coding: utf-8 -*-
"""把 draw_figs.py 生成的工程线图插入计算书文档，替换 @@FIG_@@ 占位标记。
用法：python insert_figs.py <docx> <figs_manifest.json>
需要 tencent-docx 环境。
"""
import json
import os
import sys
from tencent_docx import Document
from tencent_docx.shared import Pt

# 占位标记 -> manifest 中需要插入的图（按 caption 关键词匹配）
GROUPS = {
    "@@FIG_SCAFFOLD@@": ["脚手架立面"],
    "@@FIG_FACE@@": ["面板计算简图", "面板弯矩图"],
    "@@FIG_SEC@@": ["次楞计算简图", "次楞弯矩图"],
    "@@FIG_BEAM@@": ["三等跨连续梁计算简图", "支座反力图", "三等跨连续梁弯矩图"],
}


def set_center(paragraph):
    try:
        paragraph.alignment = 1  # CENTER
    except Exception:
        pass


def main():
    if len(sys.argv) < 3:
        print("用法: python insert_figs.py <docx> <figs_manifest.json>")
        sys.exit(1)
    docx_path, manifest_path = sys.argv[1], sys.argv[2]
    manifest = json.load(open(manifest_path, encoding="utf-8"))
    doc = Document(docx_path)

    for marker, keys in GROUPS.items():
        # 找占位段落
        anchor = None
        for para in doc.paragraphs:
            if marker in para.text:
                anchor = para
                break
        if anchor is None:
            print("[跳过] 未找到占位", marker)
            continue
        # 找要插入的图（按关键词顺序）
        figs = []
        for key in keys:
            found = [m for m in manifest if key in m["caption"]]
            if found:
                figs.append(found[0])
        cur = anchor
        for m in figs:
            p_pic = cur.insert_paragraph_after()
            set_center(p_pic)
            run = p_pic.add_run()
            run.add_picture(m["file"], width=Pt(m["width"] * 0.75))
            p_cap = p_pic.insert_paragraph_after()
            set_center(p_cap)
            cr = p_cap.add_run(m["caption"])
            cr.italic = True
            cr.font.size = Pt(9)
            cur = p_cap
            print("[插图]", m["caption"])
        # 删除占位段
        anchor.delete()

    doc.save()
    print("配图完成并保存:", docx_path)


if __name__ == "__main__":
    main()
