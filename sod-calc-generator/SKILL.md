---
name: sod-calc-generator
description: 生成施工组织设计中的脚手架、模板工程计算书和三跨连续梁支座反力，并配上范文风格的工程线图（计算简图、弯矩图、挠度图）。当用户做工程管理/土木工程毕业设计或施工方案，需要按国家规范（JGJ130、JGJ162）计算脚手架与模板支撑体系、需要"品茗安全计算/结构力学求解器"等效数据、需要生成带计算简图和弯矩图的计算书、或更换城市/工程重新出计算书时使用。触发词包括：脚手架计算、模板计算、计算书、品茗等效、支座反力、三跨连续梁、施工设计验算。
agent_created: true
version: "1.1"
last_verified: "2026-12-21"
---

# 施工组织设计计算书生成器

## 用途

为施工组织设计（尤其是毕业设计）生成符合国家规范的**脚手架工程验算、梁底模板支撑体系验算、三等跨连续梁支座反力计算书**，并自动配上与范文一致的黑白工程线图（计算简图、弯矩图、挠度图、脚手架立面图）。计算结果与品茗/GMJ安全计算软件、结构力学求解器等效。

核心设计原则：**固化方法，不固化数据**。规范公式、系数、画图方法固化在脚本里；工程尺寸、城市、方案间距每次由用户提供，通过 `params.json` 输入。因此换城市、换图纸、换工程都能复用。

## 何时使用

- 用户要做施工组织设计的第 4.4 节脚手架、4.5 节模板计算
- 用户提到"品茗安全计算""结构力学求解器""GMJ 软件"但无法操作软件界面
- 用户需要带计算简图/弯矩图的计算书，配合作业或毕业设计
- 用户已有计算书，要换一个城市或工程重新出数据

## 完整工作流

### 第 0 步：判断能否直接跑

先做依赖预检（机器重启会清空后装的 pip 包，跑之前先查）：
```bash
python3 -c "import PIL; print('Pillow', PIL.__version__)"   # draw_figs.py 需要
echo "TENCENT_DOCX_PYTHON=${TENCENT_DOCX_PYTHON:-<未设置>}"  # 第 3、5 步需要
```
- Pillow 缺失：`pip install pillow` 后重查。
- `$TENCENT_DOCX_PYTHON` 未设置或其 Python 里没有 `tencent_docx` 模块：第 3、5 步（生成 Word、插图）在这台机器上跑不了，先去配好该环境的机器上跑；第 1、2、4 步（算数、画图）不受影响，数据和图可以先交付。注意：普通 python-docx 不能顶替——`build_doc.py` 用的 `insert_markdown`/`mark_aigc`、`insert_figs.py` 用的段落 `delete()` 都是 tencent-docx 才有的方法（2026-12-21 在本机验证过）。

再确认用户能提供计算所需的参数（见 `references/param_sources.md`）。必需的最小信息集：

- 建筑高度、层高、最大梁截面 b×h、板厚
- 工程所在**城市**（决定风压）
- 地基承载力特征值 fak（从地勘报告）
- 方案定的立杆间距、步距（若用户没有，可用示例默认值，并说明这是参考值）

若用户上传了图纸/工程概况文档，先读取提取这些数值，不要盲目用示例值。

### 第 1 步：准备参数文件

复制 `assets/params_example.json` 为新的 params 文件，按用户工程改数值。

**关键：`scaffold.wind_w10` 必须按城市查 `references/city_wind_snow.md` 填 10 年重现期风压。** 这是最高频错误点——脚手架用 10 年，主体结构用 50 年，两者不能混。

参数分四类，来源见 `references/param_sources.md`：图纸定尺寸、方案定间距、规范带材料、脚本算结果。用户只需准备前两类。

### 第 2 步：计算

```bash
python <skill_dir>/scripts/calc.py <params.json> <results.json>
```

脚本按 JGJ130-2011、JGJ162-2008 公式计算，输出 `results.json`（含每项验算值、限值、是否满足）。公式与系数依据见 `references/formulas.md`。

若某项"不满足"，调整方案中可调的参数（间距、步距、扣件数量、材料规格），重算，直到全部满足。**不要改规范限值或公式来凑满足。**

### 第 2.5 步：回归测试（只对 1# 宿舍楼项目）

`assets/params_example.json` 就是已核实的 1# 宿舍楼真实参数。改过脚本后、或要确认脚本没算错时，先跑：
```bash
python <skill_dir>/tests/check_1dorm.py
```
对照 `tests/expected_1dorm.json`（来源：2026-12-18 核实的《塔吊脚手架模板选型验算.md》：立杆组合风应力 149.4、连墙件 9.53 kN、地基 32.1 kPa、三跨梁 Rmax 1.716 kN）。全部 PASS 才能往下走；FAIL 时先查参数、再查公式，绝不要改核实值来凑通过。**这个测试只验证脚本本身，别人的项目不要拿它当标准**——换图纸就按新参数重算。

### 第 3 步：生成计算书 Word（需 tencent-docx 环境）

```bash
"$TENCENT_DOCX_PYTHON" <skill_dir>/scripts/build_doc.py <params.json> <results.json> <output.docx>
```

文档含：工程概况、三篇验算（脚手架/模板/三跨梁）、每步公式代入、结果汇总表（标注写入正文 4.4.2 / 4.5.3 节的位置）。文中用 `@@FIG_@@` 标记预留图位。

这一步只能在配好 tencent-docx 环境的机器上跑（见第 0 步预检）。本机（Muse VM）没有这个环境：2026-12-21 验证过，变量未设置、模块不存在，普通 python-docx 顶不上。

### 第 4 步：画工程线图

```bash
python <skill_dir>/scripts/draw_figs.py <results.json> <figs_dir>
```

按范文风格（白底黑线、铰支座、均布荷载箭头、抛物线弯矩填充）生成 8 张图，数值标注从 results.json 自动读取，换工程时图随结果变化。输出图文件 + `figs_manifest.json`。

### 第 5 步：插图

```bash
"$TENCENT_DOCX_PYTHON" <skill_dir>/scripts/insert_figs.py <output.docx> <figs_dir>/figs_manifest.json
```

把图插入占位标记处，配居中图题（小字斜体），并清理标记。完成后验证：文档内嵌图片数应等于 manifest 图数，且无 `@@FIG` 残留。同样需要 tencent-docx 环境（见第 0 步）。

### 第 6 步：交付

输出文件命名：`<项目简称>-计算书-YYYYMMDD.docx`，图放在同名的 `-figs-YYYYMMDD/` 目录下，不要覆盖用户已有文档。

用 present_files 打开文档。向用户说明：
- 结果与品茗/求解器等效，可直接抄入正文
- 若学校硬性要求"软件原图截图"，需装回软件自行导出，本计算书数值可作核对标准
- 备份原文件（若覆盖用户已有文档）

**初稿同步护栏（只针对用户自己的 1# 宿舍楼，2026-12-21 用户确认）：**
- 只有 `params.json` 里的 project 是“青岛市宜磊科技学院1#宿舍楼”、且数据已核实无误时，才把关键数同步进《施工组织设计-初稿.docx》的 4.4.2 / 4.5.3 节，改完发一份到用户邮箱 1287529288@qq.com。
- **别的项目（梁旭豪、小鱼或其他图纸）只交付这套项目自己的计算书，绝不碰用户的初稿，也不要把别项目的数据写进初稿。** 判断只看 project 字段，不要凭感觉。

## 规范依据

- JGJ 130-2011《建筑施工扣件式钢管脚手架安全技术规范》
- JGJ 162-2008《建筑施工模板安全技术规范》
- GB 50009-2012《建筑结构荷载规范》
- GB 51210-2016《建筑施工脚手架安全技术统一标准》（1# 项目的风弯矩、连墙件附加轴力 N₀=3kN、双扣件 16kN 按此标准；与 JGJ130 的取值不同时以验算.md 为准，见 `references/formulas.md`）

## 资源

- `scripts/calc.py` — 参数化计算核心（输入 params，输出 results）
- `scripts/build_doc.py` — 生成计算书 Word（需 tencent-docx 环境）
- `scripts/draw_figs.py` — 范文风格工程线图
- `scripts/insert_figs.py` — 插图并清理占位标记（需 tencent-docx 环境）
- `tests/check_1dorm.py` + `tests/expected_1dorm.json` — 1# 宿舍楼已知答案回归测试（2026-12-18 核实值）
- `assets/params_example.json` — 参数模板（**就是 1# 宿舍楼的真实核实参数**，不是编的示例值；换项目时复制了再改）
- `references/city_wind_snow.md` — 城市风压/雪压速查表 + 10年/50年规则（**每次换城市必查**）
- `references/formulas.md` — 规范公式与系数详解
- `references/param_sources.md` — 参数来源说明与换工程流程

## 注意事项

- 风压重现期是头号陷阱：脚手架 10 年、结构 50 年。参见 `references/city_wind_snow.md`。
- 本 skill 计算的是"规范公式等效值"，不是软件截图。答辩若需软件界面截图，仍须用户自行安装品茗导出。
- 连墙件抗滑不足时改双扣件或减小间距，不要放宽限值。**双扣件限值按项目口径取**：1# 项目按 GB51210 取 16kN，通用 JGJ130 口径取 12kN，见 `references/formulas.md`；不要混用。
- tencent-docx 环境通过环境变量 `$TENCENT_DOCX_PYTHON` 提供；calc.py 和 draw_figs.py 用普通 python 即可（draw_figs 需要 Pillow）。第 3、5 步没有该环境就跑不了，先交付数据和图。
- 模板验算注意：脚本的模板模型是简化的梁底模型（简支梁、不计振捣荷载）；1# 项目详细的板/梁/柱模板验算（三跨连续梁、含振捣荷载、侧压力、对拉螺栓）在《塔吊脚手架模板选型验算.md》§4，以它为准，不要拿脚本的模板数去改验算.md。
