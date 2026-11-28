# ZionFreeCAD-Skill

证据驱动的 FreeCAD 无头建模与验收 Skill，供 WorkBuddy / Codex 等智能体调用。

方法论借鉴 [OmniSolidWorks-Skill](https://github.com/Haruhi764/OmniSolidWorks-Skill)，宿主从 SolidWorks COM 换成 FreeCADCmd。内置案例为参数化公路自行车。几何回读、静态干涉、保存-关闭-重开和 SHA-256 证据均来自实机；未实现的能力明确标为 `NOT_VERIFIED`，不伪造结果。项目定位与能力概览见 `docs/INTRODUCTION.md`。

## 环境要求

| 项 | 要求 |
|---|---|
| 操作系统 | Windows x64（实测 Windows 11） |
| FreeCAD | 1.1.4 x64，需 `freecadcmd.exe`；其他主版本未验证 |
| Python | 3.12 及以上（实测 3.13.14）；编排器只用标准库，无需 `pip install` |
| 工作目录 | 仓库目录可写，用于生成 `outputs/` |

## 快速开始

```bash
python -m unittest discover -s tests
python scripts/preflight.py --out outputs/preflight
python scripts/run_job.py jobs/bicycle_road.json
python scripts/make_pages.py
python scripts/run_job.py jobs/bicycle_drawing.json
```

产物位于 `outputs/<job_id>/<run_id>/`，包括 `bicycle.FCStd`、`bicycle.step`、`bicycle.stl`、`built.json`、`verify.json`、`result.json`、`report.md`、`logs/`，以及建模脚本写出的 `bicycle_mesh.json` 和 `bicycle_wireframe.json`。最后一步会生成自包含的 `bicycle_viewer.html` 与 `bicycle_sim.html`。

`jobs/bracket_demo.json` 是轻量烟雾测试，用于快速确认管线可用。

自动探测不到 FreeCADCmd 时，可用参数或环境变量指定：

```bash
python scripts/run_job.py jobs/bicycle_road.json --freecadcmd "D:/path/to/freecadcmd.exe"
```

## 为什么这样设计

| 原项目思路 | 本仓库对应做法 |
|---|---|
| 作业单驱动（`job.json`，含 schema / params / outputs / validation） | 同样的作业 JSON，先结构校验再执行 |
| 预检宿主与版本 | `preflight.py` 定位 FreeCADCmd，回读真实版本 |
| 原生几何与配合回读 | 独立进程重开 FCStd，按 Label 读回体积 / 实体数 / bbox |
| 静态干涉 + AABB 粗筛 | bbox 预筛后 `common()` 求交集体积，可按零件对声明允许值 |
| 保存关闭重开验收 | 构建与验证分属两个独立 FreeCADCmd 进程 |
| 证据与哈希 | `built.json` / `verify.json` / `result.json` / `report.md` + 全文件 SHA-256 |
| RC2 / RC3 / 实验性分级 | `PASS / FAIL / EXPERIMENTAL / NOT_VERIFIED` 四级状态 |
| 检查点续跑 | `state/*.ok`，用 `--resume --run <id>` 续跑 |
| 工程图交付 | TechDraw 投影 + SVG/DXF 导出 + BOM；纳入同一验收链 |

## 出图能力

`document_type: "drawing"` 的作业会先建模并验收，再生成工程图。完整说明见 `docs/DRAWING.md`。

| 产物 | 内容 |
|---|---|
| `drawing.svg` | A4/A3 图框、三/四视图、X/Y/Z 尺寸、BOM 表、气泡、标题栏 |
| `drawing.dxf` | TechDraw 原生页面导出的投影视图 |
| `drawing.pdf` | 按 A4/A3 纸型从 SVG 转换（需本机有 Node.js 与 Chrome；否则记 `NOT_VERIFIED`） |
| `bom.csv` | 完整 BOM；图纸上只列前若干行 |

尺寸、BOM 与气泡是脚本生成的 SVG 标注，**非关联尺寸**，不随模型自动更新；每次运行都从当前几何重新测量。DXF 只含投影视图，标注在 SVG/PDF 中。

## 写自己的作业

| 字段 | 说明 |
|---|---|
| `schema_version` | 固定 `1.0` |
| `job_id` | 作业标识，只允许字母、数字、`_`、`.`、`-` |
| `document_type` | `part` 或 `assembly` |
| `units` | 仅 `mm` |
| `build_script` | 相对仓库根目录的建模脚本路径 |
| `parameters` | 传给建模脚本的参数对象 |
| `dependencies` | 可选，外部依赖的路径与 SHA-256 |
| `outputs` | `document` 必填，`step` / `stl` 可选，均为相对文件名 |
| `validation` | 可选，`geometry` 期望值、`interference` 零件对、`bbox_tolerance` |
| `drawing` | 仅出图作业：`sheet`(`a4`/`a3`)、`views`、`scale`、`bom_rows`、`balloons` |

建模脚本从环境变量 `OMNIFC_JOB` 和 `OMNIFC_OUT` 读取作业与输出目录，并调用 `fc_common.save_outputs()` 写出模型和 `built.json`。可参考 `examples/bracket/build_bracket.py`。

完整字段语义与验收方法见 `docs/METHOD.md`；出图字段、标注性质、PDF 依赖与边界见 `docs/DRAWING.md`。

## 状态与退出码

| 状态 | 含义 |
|---|---|
| `PASS` | 本机实测通过，有回读数据 |
| `FAIL` | 实测不通过，附具体数值 |
| `EXPERIMENTAL` | 可产生结果但稳定性未验收 |
| `NOT_VERIFIED` | 未实现或未验证，不计为通过 |

`run_job.py` 退出码：`0` 全部通过，`1` 检查失败，`2` 作业单无效或预检失败。

## 目录

| 路径 | 用途 |
|---|---|
| `SKILL.md` | 智能体载入说明与流程边界 |
| `scripts/run_job.py` | 编排器：校验、预检、构建、验证、报告 |
| `scripts/preflight.py` | FreeCADCmd 探测与版本回读 |
| `scripts/verify_in_freecad.py` | FreeCAD 侧重开验收 |
| `scripts/fc_common.py` | 构建脚本的保存与测量助手 |
| `scripts/make_pages.py` | 由作业输出重建交互 HTML |
| `scripts/draw_in_freecad.py` | TechDraw 出图：视图、尺寸、BOM、气泡、SVG/DXF |
| `scripts/make_pdf.py` / `pdf_chrome.js` | SVG 转 A4/A3 PDF |
| `templates/` | A4/A3 图框模板 |
| `scripts/lib/` | 哈希、原子写 JSON、几何极值、作业单校验 |
| `jobs/bicycle_road.json` | 内置公路自行车作业 |
| `jobs/bicycle_drawing.json` | 自行车 A3 工程图作业 |
| `jobs/bracket_drawing.json` | 板件 A4 工程图作业 |
| `jobs/bracket_demo.json` | 轻量烟雾测试作业 |
| `examples/bicycle/` | 自行车建模与页面生成脚本 |
| `examples/bracket/` | 烟雾测试建模脚本 |
| `case-review/RESULT.md` | 自行车案例验收摘要 |
| `docs/INTRODUCTION.md` | 项目定位、能力概览与适用场景 |
| `docs/METHOD.md` | 方法论与验收分级 |
| `docs/DRAWING.md` | 出图作业、标注性质、PDF 与边界 |
| `docs/TROUBLESHOOTING.md` | 无头 FreeCAD 踩坑 |

## 装成 WorkBuddy Skill

把仓库目录复制到 `~/.workbuddy-ai/skills/zionfreecad/`，或在 WorkBuddy 中安装为项目级 Skill。智能体会读取 `SKILL.md` 并按其中的流程调用脚本。

## 内置案例：公路自行车

| 项 | 实测结果 |
|---|---|
| 实体 / 命名组 | 195 个实体，61 个命名组 |
| 总体积 | 9,962,212.835 mm³ |
| STEP 往返体积漂移 | 3.96e-05（阈值 1e-03） |
| 牙盘 / 蜘蛛 / 链条环 / 牙盘轴套 对 后下叉 | 4 对静态干涉均为 0 mm³ |
| 重开体积漂移 | < 1e-06 |
| 判定 | 10 项 PASS，1 项 NOT_VERIFIED（独立 CAD 回读编辑） |

详见 `case-review/RESULT.md`。

## 已知边界

| 项 | 状态 |
|---|---|
| 参数化零件、FCStd / STEP / STL 导出、独立进程重开 | 实测通过 |
| 静态实体干涉、体积与网格 bbox 回读 | 实测通过 |
| 工程图 / BOM / SVG / DXF / PDF | 已实现，尺寸与 BOM 为非关联脚本标注 |
| 其他 FreeCAD 主版本 | 未验证 |
| 原生关联尺寸 / 爆炸视图 / 连续运动仿真 | 未实现 |

MIT 许可，详见 `LICENSE`。原始方法论致谢见 `docs/METHOD.md`。
