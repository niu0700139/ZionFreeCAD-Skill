# ZionFreeCAD-Skill

证据驱动的 FreeCAD 无头建模与验收 Skill，给 WorkBuddy / Codex 这类智能体用。

借鉴 [OmniSolidWorks-Skill](https://github.com/Haruhi764/OmniSolidWorks-Skill) 的方法论，把宿主从 SolidWorks COM 换成 FreeCADCmd。**旗舰案例是咱自己建的那台公路自行车**，不是原项目的夹爪。几何回读、静态干涉、保存关闭重开和 SHA-256 证据都来自实机；做不到的项目明确标 `NOT_VERIFIED`，不编造。

## 为什么这样设计

| 原项目思路 | 本仓库对应做法 |
|---|---|
| 作业单驱动（`job.json`，含 schema / params / outputs / validation） | 同样的作业 JSON，先结构校验再执行 |
| 预检宿主与版本 | `preflight.py` 定位 FreeCADCmd，读取真实版本 |
| 原生几何与配合回读 | 独立进程重开 FCStd，按 Label 读回体积 / 实体数 / bbox |
| 静态干涉 + AABB 粗筛 | bbox 预筛后 `common()` 求交集体积，可按零件对声明允许值 |
| 保存关闭重开验收 | build 与 verify 是两个独立的 FreeCADCmd 进程 |
| 证据与哈希 | `built.json` / `verify.json` / `result.json` / `report.md` + 全文件 SHA-256 |
| RC2/RC3/实验性分级 | `PASS / FAIL / EXPERIMENTAL / NOT_VERIFIED` 四级状态 |
| 检查点续跑 | `state/*.ok`，`--resume --run <id>` |
| 工程图 / BOM / 原生爆炸 | 尚未实现，明确记 `NOT_VERIFIED` |

## 快速开始

```bash
python -m unittest discover -s tests
python scripts/preflight.py --out /tmp/omnifc-preflight
python scripts/run_job.py jobs/bicycle_road.json
```

产物在 `outputs/<job_id>/<run_id>/`：`bicycle.FCStd`、`bicycle.step`、`bicycle.stl`、`built.json`、`verify.json`、`result.json`、`report.md`、`logs/`，建模脚本还会写出 `bicycle_mesh.json` 与 `bicycle_wireframe.json`。

生成交互页面（可选，纯 Python）：

```bash
OMNIFC_OUT=outputs/bicycle_road/<run_id> python examples/bicycle/make_viewer.py
OMNIFC_OUT=outputs/bicycle_road/<run_id> python examples/bicycle/make_sim.py
```

`bracket_demo.json` 是 5 秒级烟雾测试，用来快速验证管线；正式案例看自行车。

指定 FreeCADCmd（默认自动探测）：

```bash
python scripts/run_job.py jobs/bicycle_road.json --freecadcmd "/d/FreeCAD LOG=D/Temp/FreeCAD/nsis.log/bin/freecadcmd.exe"
```

## 目录

| 路径 | 用途 |
|---|---|
| `SKILL.md` | 智能体载入说明与流程边界 |
| `scripts/run_job.py` | 编排器：校验、预检、构建、验证、报告 |
| `scripts/preflight.py` | FreeCADCmd 探测与版本回读 |
| `scripts/verify_in_freecad.py` | FreeCAD 侧重开验收 |
| `scripts/fc_common.py` | 构建脚本的保存与测量助手 |
| `scripts/lib/` | 哈希、原子写 JSON、作业单校验 |
| `jobs/bracket_demo.json` | 可运行的示例作业 |
| `examples/bicycle/` | 旗舰案例：自行车建模、查看器与仿真页生成器 |
| `examples/bracket/` | 烟雾测试建模脚本 |
| `case-review/RESULT.md` | 自行车案例验收摘要 |
| `docs/METHOD.md` | 方法论与验收分级 |
| `docs/TROUBLESHOOTING.md` | 无头 FreeCAD 踩坑 |

## 装成 WorkBuddy Skill

把整个仓库目录复制到 `~/.workbuddy-ai/skills/zionfreecad/`，或在 WorkBuddy 里安装为项目级 Skill。智能体会读取 `SKILL.md` 并按其中的流程调用脚本。

## 案例：公路自行车

| 项 | 实测结果 |
|---|---|
| 实体 / 命名组 | 195 个实体，61 个命名组 |
| 总体积 | 9,962,212.835 mm³ |
| STEP 往返体积漂移 | 3.96e-05（阈值 1e-03） |
| 牙盘 / 蜘蛛 / 链条环 / 牙盘轴套 vs 后下叉 | 4 对静态干涉全部 0 mm³ |
| 重开体积漂移 | < 1e-06 |
| 判定 | 10 项 PASS，1 项 NOT_VERIFIED（独立 CAD 回读编辑） |

详见 `case-review/RESULT.md`。

## 实测范围

| 项 | 状态 |
|---|---|
| FreeCAD 1.1.4 x64 + Windows + Python 3.13（编排器） | 实测通过 |
| 参数化零件、FCStd/STEP/STL 导出、独立进程重开 | 实测通过 |
| 静态实体干涉、体积/网格 bbox 回读 | 实测通过 |
| 其他 FreeCAD 主版本 | 未验证 |
| 工程图 / BOM / 爆炸视图 / 连续运动仿真 | 未实现 |

MIT 许可。原始方法论致谢见 `docs/METHOD.md`。
