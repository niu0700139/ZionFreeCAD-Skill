---
name: zionfreecad
description: Evidence-driven FreeCAD modeling and verification for WorkBuddy. Use when creating or modifying parametric parts/assemblies, exporting FCStd/STEP/STL, checking geometry readback and static interference, or producing an acceptance report with SHA-256 evidence.
---

# ZionFreeCAD

本地 FreeCAD 无头建模与证据驱动验收。旗舰案例是公路自行车（`jobs/bicycle_road.json` + `examples/bicycle/`），实测结果见 `case-review/RESULT.md`。核心原则：**先有作业单，再建模；先预检，再动手；保存、关闭、用独立进程重开后才有资格报 PASS。**

## 流程

1. 运行 `python scripts/preflight.py --out <dir>`，确认 FreeCADCmd 与版本。预检不通过就停。
2. 从用户需求提取已确认的尺寸和检查项，写成作业 JSON（参考 `jobs/bracket_demo.json`）。缺项列入待确认，不猜填。未确认的尺寸不得进入作业单。
3. 运行 `python scripts/run_job.py <job.json>`。它按 validate → preflight → build → verify → report 顺序执行；每步写检查点，可 `--resume --run <id>` 续跑。
4. 构建脚本在 FreeCADCmd 内运行，必须调用 `fc_common.save_outputs()` 写出 FCStd/STEP/STL 与 `built.json`。
5. 验证脚本在**另一个 FreeCADCmd 进程**中重开文档，逐项输出 `PASS / FAIL / EXPERIMENTAL / NOT_VERIFIED`。
6. 交付 `result.json`、`report.md` 和带 SHA-256 的证据清单。报告只能复述检查结果，不得把 `NOT_VERIFIED` 说成通过。
7. `document_type: "drawing"` 的作业在验收后自动出图：TechDraw 投影视图、SVG/DXF、BOM、气泡和 PDF，并写入 `drawing.json` 与报告。
8. 如需自行车案例的交互页面，运行 `python scripts/make_pages.py`，它会自动选最新一次作业输出并生成 HTML。

## 边界

- 只支持 mm；静态实体干涉用 bbox 预筛 + `common()` 求交集体积。
- 工程图已实现，但尺寸、BOM 与气泡是脚本生成的非关联标注；DXF 只含投影视图。
- 连续扫掠碰撞、自动运动仿真、独立 CAD 回读编辑、原生关联尺寸：**未实现或未验证**，按 `NOT_VERIFIED` 报告。
- OCC 的 BoundBox 对圆环面/放样面会虚大，bbox 只作粗筛；几何结论以体积回读和布尔求交为准。
- 其他 FreeCAD 主版本未验收；换版本必须重跑预检并做一次实机回归。

详见 `docs/METHOD.md`、`docs/DRAWING.md` 与 `docs/TROUBLESHOOTING.md`。
