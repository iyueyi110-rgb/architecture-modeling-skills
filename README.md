# 建筑建模 Skills · Codex

从一张平面图到可编辑的建筑模型，或从一个错位的节点追查原因。这里有 **4 个 Codex 技能**，分别处理 SketchUp 建模、局部修模、AutoCAD 图纸和二维矢量重建。每个技能都说明需要什么资料、操作到哪一步，以及如何检查结果。

[安装](#安装) · [跑通两室平面样例](#跑通两室平面样例) · [SketchUp](#sketchup) · [AutoCAD](#autocad) · [故障排查](#故障排查) · [来源与许可](#来源与许可)

## 先选交付物

| 你遇到的问题 | 在 Codex 中调用 | 可以得到什么 |
| --- | --- | --- |
| 有总图或 CAD，想建场地、道路、建筑，或者整体复核模型 | [`$professional-sketchup-modeling`](.agents/skills/professional-sketchup-modeling/SKILL.md) | 可编辑的 SKP，或按位置、尺寸和标高整理的复核结果 |
| 已有模型，想查清缺口、错台、悬空，或只改选中的一个实例 | [`$sketchup-model-refine`](.agents/skills/sketchup-model-refine/SKILL.md) | 问题定位、修改建议，或授权范围内的局部修正和前后实测 |
| 手里是 DWG，需要查图层、改文字和块、打印指定布局 | [`$cad-edit`](.agents/skills/cad-edit/SKILL.md) | 实体清单、修改后的 DWG、DXF 或逐页核对的 PDF |
| 手里是平面图扫描件，需要可编辑墙线和门窗 | [`$floorplan-to-vector`](.agents/skills/floorplan-to-vector/SKILL.md) | 分层 DXF、SVG、原图叠合和检查报告，尺度有依据时可出定比 PDF |

**同一份 DWG 有两种用法。** “用这份总图建立三维场地”选第一个技能。“把总图里的道路图层单独打印”选第三个。只想找问题时，在请求里写清“只检查，不修改、不保存”。

## 安装

需要 Git 和可以使用本地项目的 Codex。首次使用可以直接克隆，或[下载 ZIP](https://github.com/iyueyi110-rgb/architecture-modeling-skills/archive/refs/heads/main.zip) 后解压。

```powershell
git clone https://github.com/iyueyi110-rgb/architecture-modeling-skills.git
Set-Location architecture-modeling-skills
```

1. 在 Codex 中打开这个仓库的**根目录**。使用 Codex CLI 时，可以在上面的目录运行 `codex`。
2. 在 CLI 或 IDE 的输入框键入 `$` 或使用 `/skills`，查找表中的技能名。也可直接描述任务。新技能未出现时重启 Codex，详见 [Codex Skills 文档](https://developers.openai.com/codex/skills/)。
3. 要用在现有项目中，把本仓库 [`.agents/skills/`](.agents/skills/) 中的四个文件夹放进目标项目的同名目录，保持它们同级。已有同名技能时先核对差异，保留项目原有的 `AGENTS.md`。两个 SketchUp 入口共用一套运行工具，单独复制 `SKILL.md` 会缺少依赖。

**按需配置软件。** 下面的样例只需 Python。操作 SKP 需要 SketchUp 和 MCP 连接，操作 DWG 需要 Windows 版 AutoCAD 控制台。技能目录不包含商业软件、账号或本机连接配置。

## 跑通两室平面样例

仓库提供一张合成图和核对过的墙线、门窗、家具、校尺数据。可以先用它检查导出环境，再换成自己的图纸。

| 输入图 | 实际导出的叠合图 |
| :---: | :---: |
| ![合成两室平面图，带 12800 毫米校尺线](.agents/skills/floorplan-to-vector/examples/synthetic/source.png) | ![红色墙线、蓝色窗和绿色门叠合在原图上](.agents/skills/floorplan-to-vector/examples/overlay.png) |

在仓库根目录打开 PowerShell。第一次运行需要联网安装 Python 依赖，矢量化在本机执行。

```powershell
Push-Location .agents/skills/floorplan-to-vector
py -3.12 -m venv .venv
$py = ".\.venv\Scripts\python.exe"
& $py -m pip install -r requirements.txt
& $py scripts/vectorize_plan.py --floorplan examples/synthetic/floorplan.json --source examples/synthetic/source.png --hints examples/synthetic/hints.json --calibration examples/synthetic/calibration.json --paper A3 --scale 100 --out output/demo
Pop-Location
```

结果在 `.agents/skills/floorplan-to-vector/output/demo/`。重复运行时换一个不存在的输出目录。macOS 或 Linux 可在技能目录用 `python3 -m venv .venv` 创建环境，用 `.venv/bin/python` 执行同样的安装与转换命令。

| 打开文件 | 如何判断结果可用 |
| --- | --- |
| `source_overlay.png` | 墙线贴合原图，门洞没有被墙填死，门扇和窗的位置正确 |
| `plan.dxf`、`plan.svg` | DXF 中有可编辑图元。打开默认关闭的 `WALL_BASELINE` 图层，可以找到 5 条墙基线。门扇有 2 条原生圆弧 |
| `plan.pdf` | 纸型 A3，比例 1∶100。按实际大小打印，原图标注的 12.8 米基准段应量得 128 毫米 |
| `qa_report.json` | 检查 `dxf.errors` 和 `dxf.fixes`，样例两项均为 0。结合叠合图核对 2 扇门、3 扇窗 |

### 换成自己的图纸

```text
$floorplan-to-vector 请把这张扫描平面图重建成分层 DXF 和 SVG。
先标出你能确认的墙基线、门窗和开向，把模糊的洞口列出来。
目前没有可靠尺寸，保留像素单位，不要估算比例。完成后给我原图叠合和检查报告。
```

普通黑白图需要先对照原图整理墙基线 JSON，或准备同画布、已核对的分色语义蒙版。命令行单独输入一张照片无法还原完整建筑。已知尺寸时，提供同一段线的两个端点和真实毫米数。仅指定打印比例无法确定尺寸。

进一步查看 [样例与蒙版](.agents/skills/floorplan-to-vector/examples/README.md)、[输入格式](.agents/skills/floorplan-to-vector/references/schema.md) 和 [命令参数](.agents/skills/floorplan-to-vector/references/cli.md)。

## SketchUp

**[建筑建模 Skill 由 ADAI 老王提供](https://gitee.com/laowang2026/adai-sketchup-skill-mcp)**。本库在此基础上整理建筑专题和局部检查流程，运行方式适配 [zinin/sketchup-mcp2](https://github.com/zinin/sketchup-mcp2)。

### 连接模型

1. 从 [扩展发布页](https://github.com/zinin/sketchup-mcp2/releases) 下载匹配版本的 `.rbz`。在 SketchUp 的扩展程序管理器中安装，重启并打开一份测试模型。
2. 在扩展程序菜单选择 `MCP Server → Start Server`。按上游说明在本机配置 `SKETCHUP_MCP_TOKEN` 环境变量，让启动 Codex 的进程能够读取它。不要把实际值写入仓库、对话或截图。
3. 安装 [uv](https://docs.astral.sh/uv/getting-started/installation/)，确认 `uvx --version` 可用。若尚未配置 SketchUp 服务，在自己的 `~/.codex/config.toml` 加入以下段落。已有同名服务时核对现有设置，避免重复注册。详见 [Codex MCP 配置](https://developers.openai.com/codex/mcp/)。

```toml
[mcp_servers.sketchup]
command = "uvx"
args = ["sketchup-mcp2"]
env_vars = ["SKETCHUP_MCP_TOKEN"]
```

4. 重启 Codex，用 `codex mcp list` 核对服务。再在测试模型中选中一个构件，发送下面的请求。只有返回的文件、当前选择和实测尺寸都与现场相符，才继续修改。

```text
$sketchup-model-refine 只读检查当前 SketchUp 文档。
告诉我扩展版本、模型文件名、选中了什么，以及它的长宽高，统一用毫米。
不要改几何，不要保存。
```

### 新建场地或建筑

```text
$professional-sketchup-modeling 根据这份总平面 DWG 建立可编辑的场地模型。
以图中轴网和标高为准，原 DWG 保持不变。道路、路缘和台地分组。
先核对一个路口和一段坡道，再处理其余部分。没有标高依据的位置列为待核。
另存为新的 SKP，交付时对照原图复量路宽、接头高差和建筑接地情况。
```

### 只修一个节点

```text
$sketchup-model-refine 只检查我选中的桥头护栏为什么突然向内凹。
对比正常段和异常段到桥面边的距离，分别看桥面轮廓和栏杆自身。
给我侧视图、测量结果和建议改法。先不修改。
```

确认原因后再指定要改的对象、不可改的部分和保存方式。例如“只修选中护栏的这一段，保留桥面、相邻护栏和其他同型实例。复测后另存为新文件”。明确要求原位保存时，还要核对当前文档中是否夹带其他未获准保存的改动。

[连接与单位](.agents/skills/professional-sketchup-modeling/runtime/references/zinin-runtime.md) · [坐标换算与保存](.agents/skills/professional-sketchup-modeling/runtime/operations.md) · [Ruby 几何库](.agents/skills/professional-sketchup-modeling/runtime/references/zinin-ruby.md)

## AutoCAD

需要 Windows、Python 和本机可用的 `accoreconsole.exe`。下面的命令从仓库根目录运行。先把 `$dwg` 换成一份可用于测试的图纸副本。

```powershell
$core = ".\.agents\skills\cad-edit\scripts\core.py"
$dwg = "C:\work\sample.dwg"
py -3.12 $core exe
py -3.12 $core info $dwg
py -3.12 $core ctb $dwg
```

先核对单位、布局全名、外参和打印样式。若控制台没有找到程序，参照 [本机配置样例](.agents/skills/cad-edit/cadcore.example.json) 在同目录创建 `cadcore.json`。使用非标准安装目录或加载受阻时，见 [控制台与外参说明](.agents/skills/cad-edit/reference/commands.md)。

```text
$cad-edit 核对这份 DWG 的单位、外部参照与布局，打印“01 总平面”和“02 首层平面”。
沿用各自的打印样式，输出到新目录。发现外参或样式缺失时先报告。
逐页检查之后合并 PDF，保留原 DWG 和已有 PDF。
```

基础控制台脚本只用 Python 标准库。合并与比较 PDF、处理 DXF 表格时，再在独立环境安装 `PyMuPDF numpy Pillow ezdxf`。动态块扩展仅适用于 AutoCAD 正式版，按[插件源码说明](.agents/skills/cad-edit/dotnet/dynblock/README.md)匹配版本编译。

控制台读取磁盘上的图纸，无法取得当前窗口尚未保存的编辑。除 `run --save` 外，脚本通过临时副本操作。原位保存默认先备份，导出文件遇到重名会停止。仅运行核对过的 LISP，临时目录不能限制自定义脚本访问其他文件。

## 按建筑问题查方法

| 专题 | 适合查什么 |
| --- | --- |
| [识图与尺度](.agents/skills/professional-sketchup-modeling/references/plans-and-scale.md) | 平面校尺、轴网、出檐尺寸、图模偏差和原生标注 |
| [建筑形体与构造](.agents/skills/professional-sketchup-modeling/references/building-details.md) | 歇山檐角、瓦片排样、檐沟、门窗和材料收口 |
| [场地与市政](.agents/skills/professional-sketchup-modeling/references/site-and-roads.md) | 路口变宽、桥面错台、护栏偏距和台地接地 |
| [景观与节点](.agents/skills/professional-sketchup-modeling/references/landscape-joints.md) | 栈道交接、支承两端与中段、边角收口 |
| [可编辑建模](.agents/skills/professional-sketchup-modeling/references/sketchup-modeling.md) | 组件复用、可推拉整面、坡折、材质和标签 |
| [模型质量验收](.agents/skills/professional-sketchup-modeling/references/model-review.md) | 碰撞、孔洞、闭合体、轻量化、视图和保存读回 |

## 故障排查

| 现象 | 先检查 |
| --- | --- |
| Codex 找不到入口 | 确认解压后保留了隐藏目录 `.agents`，并在包含该目录的项目内启动 Codex |
| SketchUp 能打开，读不到当前选择 | 核对扩展是否已启动、服务版本与本机环境变量，再用只读请求测试。连接失败时不能确认模型已改动 |
| CAD 输出缺图框或打印失败 | 先查外参保存路径、栅格图像和字体。跨盘可用 `--xref-map` 映射已保存的相对路径。核对成图，不能仅凭控制台返回成功判断 |
| 平面图没有定比 PDF | 核对校尺数据和纸张容纳范围。无尺度时默认输出像素单位 DXF、非定比 SVG |
| 导出提示目录或文件已存在 | 用新的 `--out` 路径重跑，保留旧成果便于对比 |

## 验证范围

- 使用合成两室平面测试基线、门弧、校尺、蒙版、图层、PDF 和重名保护。样例已经给出核对过的数据，不能据此推断任意照片的识别准确率。
- 在 Windows 上用 AutoCAD 2025 的样图副本测试中文布局、外参、打印样式、导出、备份与读回。
- 在 SketchUp 2026 内使用 zinin 扩展 0.4.0 的本机接口测试构件创建、移动、旋转、共面分割边清理和存盘重开。Codex 到扩展的完整通信仍需在使用机器上按上文核验。

## 来源与许可

各部分保留自己的许可与署名。仓库只提供工作流、源码和合成样例，不含个人建模对话、项目图纸、私有素材包或预编译 DLL。

- SketchUp 建模部分基于 ADAI SketchUp Open Base。**建筑建模 Skill 由 ADAI 老王提供**。保留 [CPAL-1.0](.agents/skills/professional-sketchup-modeling/LICENSE)、[署名与改动记录](.agents/skills/professional-sketchup-modeling/NOTICE) 和 [上游项目](https://gitee.com/laowang2026/adai-sketchup-skill-mcp)。
- AutoCAD 工具保留 [xy425yi 的 MIT 许可](.agents/skills/cad-edit/LICENSE)。二维重建工具与合成样例保留 [YImingZHANG615 的 MIT 许可](.agents/skills/floorplan-to-vector/LICENSE) 与 [第三方声明](.agents/skills/floorplan-to-vector/THIRD_PARTY_NOTICES.md)。
- 可选的室内整案流程保留 [Rumeasiyan 的 MIT 许可](.agents/skills/professional-sketchup-modeling/references/optional/interior-design/LICENSE)。外部插件和素材按其各自来源使用。
