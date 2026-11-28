# 案例验收：公路自行车

本案例来自 WorkBuddy + FreeCAD 1.1.4 的实机运行，不是演示数据。作业单 `jobs/bicycle_road.json`，构建脚本 `examples/bicycle/build_bicycle.py`。

## 设计输入

| 参数 | 值 |
|---|---|
| 轴距 | 1020 mm |
| 轮径 | 700C / Ø692 mm |
| 五通高度 | 272 mm |
| 头管角 / 前叉偏移 | 73° / 45 mm |
| 链线 | 43.5 mm |
| 牙盘 / 飞轮 | 52T / 16T |

几何约定：X 向前、Y 横向（驱动侧 +Y）、Z 向上，地面 z=0。

## 验收结果

| 检查 | 状态 | 实测值 |
|---|---|---|
| `document_reopen` | PASS | 独立进程重开 FCStd，读到 61 个命名组 |
| `part_integrity` | PASS | 全部为有效实体 |
| `volume_readback` | PASS | 重开体积漂移 < 1e-06 |
| `geometry_expectations` | PASS | 8 个命名组的体积与实体数全部在 0.1% 容差内 |
| `bbox_readback` | PASS | 网格顶点极值对比，容差 0.25 mm（细分开销 0.5 mm） |
| `static_interference` | PASS | 牙盘 / 蜘蛛 / 链条环 / 牙盘轴套 vs 后下叉，4 对均 0 mm³ |
| `step_roundtrip` | PASS | `Part.read()` 体积漂移 3.96e-05，阈值 1e-03 |
| `stl_bytes` | PASS | 30,025,484 字节 / 600,508 面 |
| `units` | PASS | mm |
| `stl_editability` | NOT_VERIFIED | 未做独立 CAD 回读编辑 |

## 规模

| 项 | 值 |
|---|---|
| 实体数 | 195 |
| 命名组 | 61 |
| 总体积 | 9,962,212.835 mm³ |
| STEP | 1.1 MB 量级 |
| STL | 30 MB |

## 证据哈希（运行 20261128-083705）

| 文件 | SHA-256 |
|---|---|
| `bicycle.FCStd` | `94443d8548611de7826294f774092e2d3de8892fa0c9170a813d275bb287e48d` |
| `bicycle.step` | `4343a2607899d0d0f61ef1196edd58b2ba4a557c0b6b86e694b371cd0d4ce8d0` |
| `built.json` | `e38ad363c86ea8877419011d7d93f6553bd2c1eaae5c5fdb5d2275feb506f794` |
| `verify.json` | `171ec48f74c8cf1c58667a0e30a224790079945cf831178c74a754edba48e4fa` |

每次重新运行的哈希会随文件时间戳变化，以上为该次运行的记录。完整证据清单在每次运行的 `result.json`；`report.md` 是同一结果的可读版本。

## 可视化产物

`bicycle_mesh.json` 由建模阶段写出，`make_viewer.py` 与 `make_sim.py` 从中生成自包含的 `bicycle_viewer.html`（18,656 面）和 `bicycle_sim.html`（17,554 面），数据内联，可单独分发。

## 工程图

`jobs/bicycle_drawing.json` 在同一模型上追加 A3 工程图：四个 TechDraw 投影视图、X/Y/Z 实测尺寸、61 行 BOM（图纸列前 9 行，完整表在 `bom.csv`）、8 个气泡。输出 `drawing.svg`、`drawing.dxf` 和按 A3 纸型转换的 `drawing.pdf`，均纳入验收链并记为 PASS。尺寸与 BOM 为非关联脚本标注。
