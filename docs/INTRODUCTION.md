# ZionFreeCAD-Skill 项目介绍

## 一句话

给智能体用的 FreeCAD 无头建模与验收技能包：把一次建模当成可复核的作业，先确认输入，再无头建模，最后在独立进程里重开读回，用实测数据出验收报告。

## 为什么做这个

方法论借鉴 [OmniSolidWorks-Skill](https://github.com/Haruhi764/OmniSolidWorks-Skill)。原项目把"作业单驱动、预检、几何回读、静态干涉、保存关闭重开、分级证据"这一套做在了 SolidWorks COM 上，但它依赖商业许可证和 Windows GUI 环境。

FreeCAD 开源、可命令行运行，却缺少一套给智能体直接调用的验收闭环。ZionFreeCAD-Skill 把那套方法论搬到了 FreeCADCmd 上：**作业单先校验、构建与验证分属两个进程、做不到的事情明确标记为未验证**。报告不复述意图，只复述实测结果。

## 能做什么

| 能力 | 说明 |
|---|---|
| 参数化建模 | 用 JSON 作业单描述尺寸、输出与检查项；构建脚本在 FreeCADCmd 内运行 |
| 几何回读 | 保存关闭后，由独立进程重开 FCStd，读回体积、实体数、包围盒 |
| 静态干涉 | 对声明的零件对做布尔求交，允许按零件对设置容差 |
| 格式交付 | FCStd、STEP、STL；STEP 往返做体积一致性校验 |
| 证据报告 | `result.json` / `report.md` + 全文件 SHA-256，状态分四级 |
| 工程图 | A4/A3 图框、TechDraw 投影视图、SVG/DXF/PDF、BOM 与气泡 |
| 可视化 | 自行车案例可生成自包含的交互查看器与运动仿真页面 |

## 验收状态

| 状态 | 含义 |
|---|---|
| `PASS` | 本机实测通过，有回读数据 |
| `FAIL` | 实测不通过，附具体数值 |
| `EXPERIMENTAL` | 能产生结果，但稳定性未验收 |
| `NOT_VERIFIED` | 未实现或未验证，不计为通过 |

这是整套方法论的底线：宁可写未验证，也不把缺失能力说成支持。

## 内置案例

| 案例 | 内容 |
|---|---|
| 公路自行车 | 195 个实体、61 个命名组；体积 9,962,212.835 mm³；4 对传动/车架干涉为 0；STEP 往返漂移 3.96e-05 |
| 板件烟雾测试 | 板与销钉，用于快速验证管线是否可用 |
| 工程图 | 自行车 A3 四视图 + 61 行 BOM；板件 A4 三视图 |

## 边界

| 项 | 状态 |
|---|---|
| 其他 FreeCAD 主版本 | 未验证 |
| 原生关联尺寸、爆炸视图、连续运动仿真 | 未实现 |
| 独立 CAD 回读编辑 | 未验证 |
| 图纸上的尺寸/BOM/气泡 | 脚本生成的非关联标注，每次从当前几何重算 |

这些边界都写进代码和报告里，不会在宣传语里被抹掉。

## 适合谁

| 场景 | 用途 |
|---|---|
| WorkBuddy / Codex 等智能体 | 作为 Skill 加载，按固定流程调用建模与验收脚本 |
| 研发与方案验证 | 需要"建模结果能复核"而非"跑完就算"的场景 |
| 申报与交付材料 | 需要带证据哈希和明确边界说明的技术附件 |

## 从哪里开始

| 步骤 | 命令 |
|---|---|
| 跑单测 | `python -m unittest discover -s tests` |
| 预检宿主 | `python scripts/preflight.py --out outputs/preflight` |
| 建模验收 | `python scripts/run_job.py jobs/bicycle_road.json` |
| 生成交互页 | `python scripts/make_pages.py` |
| 出工程图 | `python scripts/run_job.py jobs/bicycle_drawing.json` |

实测环境与更细的字段、出图、踩坑说明见 `docs/METHOD.md`、`docs/DRAWING.md`、`docs/TROUBLESHOOTING.md`。

MIT 许可。仓库地址：https://github.com/niu0700139/ZionFreeCAD-Skill
