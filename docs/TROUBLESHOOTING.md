# 无头 FreeCAD 踩坑

## 宿主路径

本机 FreeCAD 1.1.4 装在 `D:\FreeCAD LOG=D\Temp\FreeCAD\nsis.log\bin\`，目录名里带空格和 `=`。Shell 里必须整体加引号；`preflight.py` 用 glob `D:\FreeCAD*\bin\freecadcmd.exe` 自动探测，也可以显式传 `--freecadcmd`。

系统 Python 里 `import FreeCAD` 会失败，这是正常的：建模和验证脚本必须由 FreeCADCmd 执行，编排器用普通 Python 即可。

## Part API

| 坑 | 正确做法 |
|---|---|
| `Part.makeTorus` / `makeCylinder` 不接受关键字参数 | 全部用位置参数 |
| `Part.Circle` 参数顺序 | `Part.Circle(中心, 法向, 半径)` |
| `Part.Wire([edge])` | 必须传边列表 |
| 管道 | `Part.Wire([spine]).makePipeShell([profile], True, False)` |
| 非均匀缩放 | `transformShape` 无效，用放样 `Part.makeLoft` |
| `edge.Curve.Center` | 是局部坐标；世界坐标用 `edge.CenterOfMass` |
| 圆环/放样的 BoundBox 虚大，保存重开后最多差 28 mm | 校验用 `scripts/lib/geometry.py` 的 `extents()` 网格顶点极值或改看体积；本仓库的 `bbox_readback` 已改用它 |
| `Shape.tessellate(tol)` 缓存 | 改精度要用 `MeshPart.meshFromShape` 重新网格化 |
| `BSpline.interpolate` 过冲 | 自写 Catmull-Rom 采样后再 `makePipeShell` |
| `view.X/Y` 是带单位量 | 用 `view.X.Value` / `view.Y.Value` 写 SVG，不能直接与 float 相加 |
| 多视图被自动摆到页面中心 | `page.addView()` 后再设 `X/Y`，并置 `AutoPosition = False` |
| 右视图投影坐标系失败 | 方向与默认 X 方向平行，显式设置 `view.XDirection` |

## 进程与输出

| 项 | 说明 |
|---|---|
| 进程隔离 | build 与 verify 必须是两个进程，否则"保存关闭重开"只是自称 |
| 日志横幅 | FreeCADCmd 会打印许可证横幅，可忽略；结果看 `OMNIFC_BUILD_OK` / `OMNIFC_VERIFY_OK` |
| 中文编码 | 设 `PYTHONIOENCODING=utf-8`，避免 Windows 控制台乱码 |
| 重跑 | 使用新的运行目录；`--resume --run <id>` 会跳过已有检查点的步骤 |
| 失败定位 | 先看 `logs/verify.log`；`verify.json` 仍会写出，标明具体 FAIL 项 |
| PDF 纸型 | `make_pdf.py` 优先用 `pdf_chrome.js` 经 CDP 指定 A4/A3；无 Node/Chrome 时退回浏览器 CLI，可能变成 Letter，此时按 `NOT_VERIFIED` 报告 |
