# 工程图作业说明

`document_type: "drawing"` 的作业在模型通过验证后追加出图。它与建模作业共用同一套预检、哈希和报告；出图失败会进入 `result.json` 的失败项，不会被静默忽略。

## 作业单示例

```json
{
  "schema_version": "1.0",
  "job_id": "bicycle_drawing",
  "document_type": "drawing",
  "units": "mm",
  "build_script": "examples/bicycle/build_bicycle.py",
  "parameters": {"wheelbase": 1020},
  "outputs": {
    "document": "bicycle.FCStd",
    "step": "bicycle.step",
    "stl": "bicycle.stl"
  },
  "drawing": {
    "sheet": "a3",
    "views": ["front", "top", "right", "iso"],
    "bom_rows": 9,
    "balloons": 8
  },
  "validation": {"geometry": [], "interference": [], "bbox_tolerance": 0.25}
}
```

`build_script` 仍然必填：出图作业会先重新建模、验收，再基于已保存的 FCStd 出图，保证图纸与当前几何一致。

## 配置字段

| 字段 | 默认值 | 说明 |
|---|---|---|
| `drawing.sheet` | `a4` | 只接受 `a4`(297×210 mm) 或 `a3`(420×297 mm)，横式 |
| `drawing.views` | 四个视图 | 从 `front`/`top`/`right`/`iso` 中选择，现用四个 |
| `drawing.scale` | 自动 | 不填时按最大外形尺寸自动缩放，A4 上限 0.6，A3 上限 0.8 |
| `drawing.bom_rows` | A4 6 / A3 9 | 图纸上列出的 BOM 行数；完整表始终写入 `bom.csv` |
| `drawing.balloons` | 8 | 气泡数量，上限为 BOM 行数 |

## 视图方向

| 名称 | 投影方向 | X 方向 | 用途 |
|---|---|---|---|
| `front` | (0, -1, 0) | (1, 0, 0) | 主视，显示长度 X 与高度 Z |
| `top` | (0, 0, 1) | (1, 0, 0) | 俯视，显示长度 X 与宽度 Y |
| `right` | (1, 0, 0) | (0, 1, 0) | 右视；必须显式给 X 方向，否则投影坐标系退化 |
| `iso` | (1, -1, 1) | (1, 1, 0) | 轴测视图，便于目检 |

视图由 TechDraw 页面对象生成并定位。`page.addView()` 之后必须重新设置 `X/Y` 并关闭 `AutoPosition`，否则所有视图会被自动摆到页面中心重叠在一起。

## 产物

| 文件 | 内容 |
|---|---|
| `drawing.svg` | 图框、视图、X/Y/Z 尺寸、BOM 表、气泡、标题栏 |
| `drawing.dxf` | `TechDraw.writeDXFPage()` 导出的投影视图，不含尺寸/BOM/气泡/标题栏 |
| `drawing.pdf` | 从 SVG 按 A4/A3 纸型转换；纸型经 MediaBox 自动校验 |
| `bom.csv` | 完整 BOM：`item`、`name`、`qty`、`total_volume_mm3` |
| `drawing.json` | 视图数、路径数、尺寸值、BOM 行数、气泡数、纸型与错误记录 |

## 验收检查

| 检查 ID | 判定 |
|---|---|
| `drawing_views` | 投影视图 ≥ 3 个 |
| `drawing_dimensions` | X/Y/Z 三项实测尺寸均有值 |
| `drawing_bom` | BOM 行数 > 0 |
| `drawing_balloons` | 气泡数 > 0 |
| `drawing_dxf` | DXF 文件存在且非空 |
| `drawing_pdf` | PDF 存在、非空，且 MediaBox 与 A4/A3 一致；无转换器时 `NOT_VERIFIED` |

## 标注的性质

尺寸、BOM 与气泡是**脚本生成的 SVG 覆盖标注**，不是 TechDraw 的关联标注对象：

| 特性 | 说明 |
|---|---|
| 数据来源 | 每次运行从当前模型的网格顶点极值和零件标签重新计算 |
| 是否关联 | 否。修改模型后必须重跑作业，标注不会自动更新 |
| 原生关联尺寸 | 未实现，`result.json` 中记为 `NOT_VERIFIED` |
| DXF 中的标注 | 不包含；DXF 只有投影几何，完整标注在 SVG/PDF |
| 剖视与详图 | 未实现 |

这条边界是刻意保留的：图纸可用于几何复核、干涉与 BOM 核对，但不能替代带关联尺寸和签署流程的正式生产图。

## PDF 转换

| 步骤 | 实现 |
|---|---|
| 首选 | `scripts/pdf_chrome.js` 通过 Chrome DevTools `Page.printToPDF` 指定 `paperWidth/paperHeight`，精确 A4/A3 |
| 要求 | Node.js 18+（全局 `fetch` / `WebSocket`）与 Chrome；可用 `CHROME_BIN` 指定 Chrome 路径 |
| 后备 | `agent-browser` CLI 或 `chrome --print-to-pdf`，可能忽略纸型 |
| 校验 | 所有路径都读取 PDF 的 `/MediaBox`；纸型不符直接判 `FAIL`，不会当成成功 |
| 无转换器 | 记 `NOT_VERIFIED`，不伪造 PDF |

## 修改图框

模板位于 `templates/gb_a4.svg` 与 `templates/gb_a3.svg`，是普通 SVG，单位 mm。修改边框、标题栏、字体后，下次运行自动生效。标题、图号和比例由出图脚本写入，不需要手工改模板文字。
