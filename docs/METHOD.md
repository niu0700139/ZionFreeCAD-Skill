# 方法论与验收分级

## 来源

OmniSolidWorks-Skill 的可迁移内核不是"调 SolidWorks API"，而是**把每次建模当成一次可复核的作业**：输入先确认、执行留痕、结果从宿主读回、做不到的事情明说。本仓库保留这套内核，替换掉宿主实现。

## 一次作业的生命周期

### 1. 接单与确认

作业单里的尺寸、配合意图、检查项必须来自已确认输入。缺项集中列入待确认，不猜填。作业单公共字段：`schema_version`、`job_id`、`document_type`、`units`（仅 mm）、`build_script`、`parameters`、`dependencies`、`outputs`、`validation`。

新参数版本用新的 `job_id`；相同 ID 与参数且哈希有效时可复用已有输出。

### 2. 预检

读取实际 FreeCADCmd 路径和版本，不靠猜。预检失败直接停止，不产生看似成功的报告。其他主版本只做发现，不做兼容性承诺。

### 3. 建模

构建脚本在 FreeCADCmd 内执行，产出 FCStd / STEP / STL 与 `built.json`。`built.json` 是**关闭前**的体积、实体数、bbox 快照，供重开后对比。

### 4. 验收

验证脚本在**独立的 FreeCADCmd 进程**中打开已保存文档：

| 检查 | 方法 | 判定 |
|---|---|---|
| `document_reopen` | 打开 FCStd，统计有效 Shape | 有实体 |
| `part_integrity` | `isValid()` / 实体数 / 正体积 | 全部通过 |
| `volume_readback` | 重开体积 vs `built.json` | 相对漂移 ≤ 1e-6 |
| `geometry_expectations` | 作业单声明的体积、实体数 | 在容差内 |
| `bbox_readback` | 网格顶点极值（非 OCC BoundBox）对比 | 粗筛，容差默认 0.05 mm |
| `static_interference` | bbox 预筛 + `common()` 求交集体积 | 不超过声明允许值 |
| `step_roundtrip` | `Part.read()` 体积与总量对比 | 相对漂移 ≤ 1e-3 |
| `stl_bytes` | 文件非空、facet 数 > 0 | 通过 |
| `stl_editability` | 独立 CAD 回读编辑 | 未验证 |
| `units` | mm | 通过 |

### 5. 工程图（仅 drawing 作业）

`draw_in_freecad.py` 在**同一个 FreeCADCmd 进程**中复用已验收文档，建立 TechDraw 页面与视图：

| 检查 | 方法 | 判定 |
|---|---|---|
| `drawing_views` | 页面视图数 | ≥ 3 个投影视图 |
| `drawing_dimensions` | 几何实测 X/Y/Z | 三项均有值 |
| `drawing_bom` | 按零件名汇总数量与体积 | 行数 > 0，完整表写入 `bom.csv` |
| `drawing_balloons` | 气泡数量 | > 0 |
| `drawing_dxf` | `TechDraw.writeDXFPage()` 输出 | 文件非空 |
| `drawing_pdf` | SVG 经 Chrome CDP 按 A4/A3 纸型转换 | 文件非空；无浏览器时 `NOT_VERIFIED` |

尺寸与 BOM 是脚本生成的 SVG 标注，**非关联**，每次从当前几何重新测量。DXF 只含投影视图，标注保留在 SVG/PDF。

### 6. 证据与交付

`result.json` 汇总状态、宿主信息、失败项与全文件 SHA-256；`report.md` 给人看。检查点写在 `state/`，中断后带 `--resume` 续跑。

## 状态分级

| 状态 | 含义 |
|---|---|
| `PASS` | 本机实测通过，有回读数据 |
| `FAIL` | 实测不通过，附具体数值 |
| `EXPERIMENTAL` | 能产生结果但稳定性未验收 |
| `NOT_VERIFIED` | 未实现或未在宿主验证；不计为通过 |

报告禁止把 `NOT_VERIFIED` 写成"支持"或"完成"。这是整套方法论的底线。

## 已知边界

| 项 | 说明 |
|---|---|
| 静态干涉与运动碰撞 | 静态实体干涉不等于运动碰撞；连续扫掠碰撞与自动运动仿真不支持 |
| bbox 可靠性 | 对圆环面、放样面可能虚大；几何结论以体积和布尔求交为准 |
| 出图能力 | SVG/DXF/PDF 与 BOM 已实现；原生关联尺寸和爆炸视图尚未实现 |
| GUI 依赖 | FreeCADCmd 无 GUI，视图属性可能不可用；构建脚本不得依赖 GUI |
