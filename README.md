# 建筑建模 Skills · Codex

用 **4 个 Codex 技能**处理建筑图纸和模型。你可以按总平面图建立 SketchUp 场地模型，查清桥头护栏为什么内凹，按指定布局打印 DWG，或把核对过的平面图数据转成可编辑的二维线稿。

[选技能](#先选交付物) · [安装](#安装) · [跑通两室平面样例](#跑通两室平面样例) · [SketchUp](#sketchup) · [MCP 自动启动](#随-sketchup-自动启动-mcp) · [AutoCAD](#autocad) · [六个专题](#按建筑问题查方法) · [故障排查](#故障排查) · [验证范围](#验证范围) · [来源与许可](#来源与许可)

## 先选交付物

| 你遇到的问题 | 在 Codex 中调用 | 可以得到什么 |
| --- | --- | --- |
| 有总图或 CAD，想建场地、道路、建筑，或者整体复核模型 | [`$professional-sketchup-modeling`](.agents/skills/professional-sketchup-modeling/SKILL.md) | 可编辑的 SKP，或按位置、尺寸和标高整理的复核结果 |
| 已有模型，想查清缺口、错台、悬空，或只改选中的一个实例 | [`$sketchup-model-refine`](.agents/skills/sketchup-model-refine/SKILL.md) | 问题定位、修改建议，或授权范围内的局部修正和前后实测 |
| 手里是 DWG，需要查图层、改文字和块、打印指定布局 | [`$cad-edit`](.agents/skills/cad-edit/SKILL.md) | 实体清单、修改后的 DWG、DXF 或逐页核对的 PDF |
| 手里是平面图扫描件，需要可编辑墙线和门窗 | [`$floorplan-to-vector`](.agents/skills/floorplan-to-vector/SKILL.md) | 分层 DXF、SVG、原图叠合和检查报告，尺度有依据时可出定比 PDF |

**同一份 DWG 有两种用法。** “用这份总图建立三维场地”选 `$professional-sketchup-modeling`。“把总图里的道路图层单独打印”选 `$cad-edit`。只想找问题时，在请求里写清“只检查，不修改、不保存”。

## 安装

**想先看效果？** [下载 ZIP](https://github.com/iyueyi110-rgb/architecture-modeling-skills/archive/refs/heads/main.zip) 后解压，进入同时含有 `README.md` 和 `.agents` 的目录，这就是仓库根目录。用 Python [跑通两室平面样例](#跑通两室平面样例)，无需安装 Git、Codex、SketchUp 或 AutoCAD。

已安装 Git 的用户也可在 PowerShell 中克隆仓库。

```powershell
git clone https://github.com/iyueyi110-rgb/architecture-modeling-skills.git
Set-Location architecture-modeling-skills
```

1. 在 Codex 中打开这个仓库的**根目录**。使用 Codex CLI 时，可以在上面的目录运行 `codex`。
2. 在 Codex CLI 或 IDE 扩展的输入框键入 `$` 或使用 `/skills`，查找表中的技能名。也可直接描述任务。新技能未出现时重启 Codex，详见 [Codex Skills 文档](https://developers.openai.com/codex/skills/)。
3. 要用在现有项目中，把本仓库 [`.agents/skills/`](.agents/skills/) 中的四个完整文件夹（含隐藏文件）放进目标项目的同名目录，保持它们同级。已有同名技能时先核对差异，保留项目原有的 `AGENTS.md`。两个 SketchUp 入口共用一套运行工具，单独复制 `SKILL.md` 会缺少依赖。
4. 复制到其他项目后，检查 Git 是否已忽略虚拟环境、导出目录、本机 `cadcore.json` 和私人资料。SketchUp 技能提到的个人偏好与候选记录是本地可选文件，无需创建。

以 `$技能名` 开头的中文请求发给 Codex，PowerShell 命令在终端执行。实际操作 SKP 需要 SketchUp 和 MCP 连接，操作 DWG 需要 Windows 版 AutoCAD 控制台。仓库不包含商业软件、账号或本机连接配置。

## 跑通两室平面样例

仓库提供一张合成图和核对过的墙线、门窗、家具、校尺数据。可以先用它检查导出环境，再换成自己的图纸。

| 输入图 | 实际导出的叠合图 |
| :---: | :---: |
| ![合成两室平面图，带 12800 毫米校尺线](.agents/skills/floorplan-to-vector/examples/synthetic/source.png) | ![红色墙线、蓝色窗和绿色门叠合在原图上](.agents/skills/floorplan-to-vector/examples/overlay.png) |

需要 **Python 3.10 或更新版本**，本例已用 Windows 和 Python 3.12 验证。先在仓库根目录打开 PowerShell，用 `python --version` 检查版本。如果只有 `py -3.12` 可用，将创建环境的命令换成 `py -3.12 -m venv .venv`。

首次安装依赖需要联网，矢量化在本机执行。请逐行运行，遇到错误先停下排查。

```powershell
Push-Location .agents/skills/floorplan-to-vector
python -m venv .venv
$py = ".\.venv\Scripts\python.exe"
& $py -m pip install -r requirements.txt
& $py scripts/vectorize_plan.py --floorplan examples/synthetic/floorplan.json --source examples/synthetic/source.png --hints examples/synthetic/hints.json --geometry-options examples/synthetic/geometry-options.json --calibration examples/synthetic/calibration.json --paper A3 --scale 100 --out output/demo
Pop-Location
```

结果在 `.agents/skills/floorplan-to-vector/output/demo/`。重复运行时将 `--out` 改到尚不存在的目录，例如 `output/demo-2`。macOS 或 Linux 用户可在技能目录运行 `python3 -m venv .venv`，再用 `.venv/bin/python` 替换上面两行开头的 `& $py`。

| 打开文件 | 如何判断结果可用 |
| --- | --- |
| `source_overlay.png` | 墙线贴合原图，门洞没有被墙填死，门扇和窗的位置正确 |
| `plan.dxf`、`plan.svg` | DXF 中有可编辑图元。打开默认关闭的 `WALL_BASELINE` 图层，可以找到 5 条墙基线。门扇有 2 条原生圆弧 |
| `plan.pdf` | A3，1∶100。按实际大小打印，关闭自动缩放。沿上方墙体基线量左右两墙中心线的间距，12.8 米应对应纸上 128 毫米。量外边缘会多算墙厚 |
| `qa_report.json` | 检查 `dxf.errors` 和 `dxf.fixes`，样例两项均为 0。结合叠合图核对 2 扇门、3 扇窗 |

### 换成自己的图纸

```text
$floorplan-to-vector 请把这张扫描平面图重建成分层 DXF 和 SVG。
先标出你能确认的墙基线、门窗和开向，把模糊的洞口列出来。
目前没有可靠尺寸，保留像素单位，不要估算比例。完成后给我原图叠合和检查报告。
```

**只换 `--source` 可能继续沿用样例墙线，或因画布尺寸不同而报错。** 普通黑白图需要先整理并核对墙基线与洞口 JSON（`--floorplan`），也可以改用同尺寸、已核对的墙门窗分色蒙版（`--mask`）。这两种输入选一种，同时替换或去掉样例的提示、几何选项和校尺数据。

已知尺寸时，提供同一段线的两个端点和真实毫米数。照片有透视变形时，用其他已知尺寸交叉检查。只有纸张和打印比例时无法确定真实尺寸。没有可靠尺度又未授权估算时，保留像素单位 DXF 和非定比 SVG。

进一步查看 [样例与蒙版](.agents/skills/floorplan-to-vector/examples/README.md)、[输入格式](.agents/skills/floorplan-to-vector/references/schema.md) 和 [命令参数](.agents/skills/floorplan-to-vector/references/cli.md)。

## SketchUp

**[建筑建模 Skill 由 ADAI 老王提供](https://gitee.com/laowang2026/adai-sketchup-skill-mcp)**。本库在此基础上整理建筑专题和局部检查流程，运行方式适配 [zinin/sketchup-mcp2](https://github.com/zinin/sketchup-mcp2)。

已经能手动连接，想省去每次点击 `Start Server` 的步骤？直接看[随 SketchUp 自动启动 MCP](#随-sketchup-自动启动-mcp)。

### 连接模型

**扩展与 Python 端要配套。** 以下按 [上游 0.5.0 发布说明](https://github.com/zinin/sketchup-mcp2/releases/tag/v0.5.0) 配置，两端均用 0.5.0，不能和 0.4.x 混用。已有可用环境时先核对版本，避免只升级一端。本库已在 Windows 上用 SketchUp 2026 和 Codex CLI [实测双端 0.5.0](#sketchup-mcp-050-实机验证)。

1. 下载上述发布页中的 0.5.0 `.rbz`，用 SketchUp 扩展程序管理器安装并重启。若从旧版升级，先卸载旧扩展并重启，再安装新版。
2. 打开测试模型。若服务尚未运行，选择扩展程序菜单中的 `MCP Server → Start Server`。进入 `MCP Server → Settings`，使用其中的 MCP token 在本机设置用户环境变量 `SKETCHUP_MCP_TOKEN`。不要把实际值写入仓库、对话或截图。保留本机连接，仅允许可信客户端连接。Ruby 代码可以访问本机文件，只运行核对过的代码。
3. 安装 [uv](https://docs.astral.sh/uv/getting-started/installation/)，确认 `uvx --version` 可用。若尚未配置 SketchUp 服务，在自己的 `~/.codex/config.toml` 加入以下段落。已有同名服务时核对现有设置，避免重复注册。详见 [uvx 指定工具版本](https://docs.astral.sh/uv/guides/tools/) 和 [Codex MCP 配置](https://developers.openai.com/codex/mcp/)。

```toml
[mcp_servers.sketchup]
command = "uvx"
args = ["--from", "sketchup-mcp2==0.5.0", "sketchup-mcp2"]
env_vars = ["SKETCHUP_MCP_TOKEN"]
```

完全退出后重新打开终端和 Codex。使用 CLI 时，执行 `codex mcp list` 查看是否列出 `sketchup`。再在测试模型中选中一个尺寸已知、与坐标轴对齐的长方体组件，发送下面的请求。

```text
$sketchup-model-refine 只读检查当前 SketchUp 文档。
先查 get_version，报告两端版本、兼容状态和连接错误。
再核对模型文件名、当前选中组件和长宽高，统一用毫米。
不要改几何，不要保存。
```

确认 `compatible` 为 `true`、`error` 为空，且文件名、所选组件和尺寸与现场一致，再开始修改。若连接不可用，可以继续讨论图纸与方案，待连接恢复后再实测和保存。

### 随 SketchUp 自动启动 MCP

**[下载 SketchUp MCP Auto Start 1.0.0（.rbz）](https://github.com/iyueyi110-rgb/architecture-modeling-skills/releases/download/sketchup-mcp-autostart-v1.0.0/sketchup-mcp-autostart-1.0.0.rbz)** · [发布说明与校验值](https://github.com/iyueyi110-rgb/architecture-modeling-skills/releases/tag/sketchup-mcp-autostart-v1.0.0) · [查看源码](extensions/sketchup-mcp-autostart/)

这是一个可选的 SketchUp 辅助扩展。它在 SketchUp 加载完扩展后，替你执行一次主扩展的 `Start Server`。请先按[连接模型](#连接模型)安装并启用 **MCP Server for SketchUp**，配好 Python 端与认证，确认能手动连接。自动启动包不包含主扩展、客户端、凭据或本机认证启动器。

1. **安装**　下载上面的 `.rbz`，保留原文件，无需解压。打开 SketchUp 的[扩展程序管理器](https://help.sketchup.com/en/extension-warehouse/installing-trial-extension)，点击“安装扩展程序”，选中 `sketchup-mcp-autostart-1.0.0.rbz`。确认主扩展和 `SketchUp MCP Auto Start` 均已启用。
2. **重启**　保存手头的工作，完全退出 SketchUp 再打开一份测试模型。这次不要点 `Start Server`。自启动仅适用于主扩展已设为 `127.0.0.1:9876` 且端口空闲的情况。
3. **验证**　选中一个已知尺寸的组件，发送上面的[只读检查请求](#连接模型)。核对两端版本、当前文件、选中对象和尺寸。若同时打开多个 SketchUp 实例，先确认连接的是哪份模型。

该辅助扩展**未签名**。若当前[加载策略](https://help.sketchup.com/en/extensions-loading-policy)只允许已签名扩展，保留原策略并手动启动 MCP。仓库 ZIP 中提供 Ruby 源码，安装包请从上方链接单独下载。

| 你想做什么 | 操作 |
| --- | --- |
| 暂时停止 | 选择 `MCP Server → Stop Server`。本次会话切换模型也不会自动重启 |
| 当前会话重新连接 | 选择 `MCP Server → Start Server`，再检查当前文档 |
| 以后改回手动启动 | 在扩展程序管理器中停用 `SketchUp MCP Auto Start`。如需立即停止当前服务，再执行 `Stop Server` |

### 新建场地或建筑

```text
$professional-sketchup-modeling 根据这份总平面 DWG 建立可编辑的场地模型。
以图中轴网和标高为准，原 DWG 保持不变。道路、路缘和台地分组。
先核对一个路口和一段坡道，再处理其余部分。没有标高依据的位置列为待核。
另存为新的 SKP，重新打开后对照原图复量路宽、接头高差和建筑接地情况。
```

### 只修一个节点

```text
$sketchup-model-refine 只检查我选中的桥头护栏为什么突然向内凹。
对比正常段和异常段到桥面边的距离，分别看桥面轮廓和栏杆自身。
给我侧视图、测点、差值和建议改法。先不修改、不保存。
```

确认原因和修法后，再说明修改范围与保存方式。

```text
$sketchup-model-refine 按已确认的方案，只调整选中的这一段护栏。
保留桥面、相邻护栏和其他同型实例。对照原测点复量，给我修改前后的差值。
另存为新 SKP 并重新打开核对。
```

如果目标是[检查全场、只改一处](.agents/skills/professional-sketchup-modeling/references/model-review.md#检查范围与修改范围)，也可以这样限定范围。

```text
$sketchup-model-refine 检查全场同类护栏的两端，列出总数、已查数和异常位置。
只按已确认的方案修我选中的这一处。其余异常单独列出，不修改。暂不保存。
```

明确要求原位保存时，还要核对当前文档中是否夹带其他未获准保存的改动。原位保存不会自动清理已有备份。

[连接与单位](.agents/skills/professional-sketchup-modeling/runtime/references/zinin-runtime.md) · [坐标换算与保存](.agents/skills/professional-sketchup-modeling/runtime/operations.md) · [Ruby 几何库](.agents/skills/professional-sketchup-modeling/runtime/references/zinin-ruby.md)

## AutoCAD

准备 Windows、Python 和本机可用的 `accoreconsole.exe`。[控制台说明](.agents/skills/cad-edit/reference/commands.md)面向 AutoCAD 2024 及以上版本。使用 LT 2024 及以上版本时先确认控制台可用，仅使用基础 AutoLISP 功能，不支持 `--dyn`。

控制台读取磁盘上的 DWG，无法取得窗口中尚未保存的编辑。先拿一份测试副本，把 `$dwg` 换成实际文件路径。在仓库根目录的 PowerShell 逐行运行，只有 Python 启动器时可将 `python` 换成可用的命令，如 `py -3.12`。

```powershell
$core = ".\.agents\skills\cad-edit\scripts\core.py"
$dwg = "C:\work\sample.dwg"
python $core exe
python $core info $dwg -v
python $core ctb $dwg
```

1. `exe` 应返回控制台路径。找不到时，参照[本机配置样例](.agents/skills/cad-edit/cadcore.example.json)在同目录配置 `cadcore.json`。
2. `info` 的详细输出应有 `HL-LIB LOADED`、`XREF-CHECK-DONE`、`HL-COMMANDS-DONE`。核对单位和布局全名，确保中文正常显示。外参检查完成后，仍要逐项确认是否解析成功。
3. `ctb` 列出布局和打印样式。遇到 `MISSING`、外参未解析或图框缺失时，先按[故障排查](#故障排查)处理，再出图。缺少打印样式时，核实项目指定的样式文件，避免擅自换成其他样式。

**单页试印。** 使用上面 `ctb` 列出的布局全名，换成未占用的输出位置。若前面用了外参映射，试印时也带上相应参数。

```powershell
python $core plot $dwg --layout "01 总平面" --outdir "C:\work\plots"
```

**在 Codex 中按指定布局出图**

```text
$cad-edit 核对这份 DWG 的单位、外部参照与布局，打印“01 总平面”和“02 首层平面”。
沿用各自的打印样式，输出到新目录。布局名不符、外参或样式缺失时先停下来报告。
逐页检查图框、比例、文字、线宽和可见图层，再合并 PDF。保留原 DWG 和已有 PDF。
```

基础控制台脚本只用 Python 标准库。合并与比较 PDF、处理 DXF 表格时，再在独立环境安装 `PyMuPDF numpy Pillow ezdxf`。动态块扩展仅适用于 AutoCAD 正式版，按[插件源码说明](.agents/skills/cad-edit/dotnet/dynblock/README.md)匹配版本编译。

**原位保存前**，先处理未保存的编辑并关闭目标图纸。遇到 `.dwl` 或 `.dwl2` 锁先查明占用情况，不直接删锁。除 `run --save` 外，控制台通过临时副本操作。原位保存默认先备份，保存后从磁盘重新打开，复查目标对象与相邻内容。仅运行核对过的 LISP，临时目录不能限制自定义脚本访问其他文件。

## 按建筑问题查方法

下面六篇供两个 SketchUp 技能按需查阅，无需单独安装或用 `$` 调用。

| 专题 | 适合查什么 |
| --- | --- |
| [识图与尺度](.agents/skills/professional-sketchup-modeling/references/plans-and-scale.md) | 多份底图各以哪张为准，如何校尺、复量出檐和核对原生标注 |
| [建筑形体与构造](.agents/skills/professional-sketchup-modeling/references/building-details.md) | 立面方案如何落到实体，怎样兼顾瓦坡模数与坡比，核对脊端、檐沟和门窗 |
| [场地与市政](.agents/skills/professional-sketchup-modeling/references/site-and-roads.md) | 立交接头怎样配对，闭合环路为何被覆盖，分区地形和滨水设施如何接合 |
| [景观与节点](.agents/skills/professional-sketchup-modeling/references/landscape-joints.md) | 弧形栈道如何放射排板，怎样核对裁板接触面积、支承两端和中段 |
| [可编辑建模](.agents/skills/professional-sketchup-modeling/references/sketchup-modeling.md) | 如何原尺寸替换总成、复用组件、保留可推拉整面并处理材质和标签 |
| [模型质量验收](.agents/skills/professional-sketchup-modeling/references/model-review.md) | 如何限定检查和修改范围，先修破面再减面，检查碰撞、闭合体和保存结果 |

## 故障排查

| 现象 | 先检查 |
| --- | --- |
| Codex 找不到入口 | 确认解压后保留了隐藏目录 `.agents`，并在包含该目录的项目内启动 Codex |
| 重启后 MCP 未自动启动 | 检查两个扩展是否已加载、主扩展地址是否为 `127.0.0.1:9876`，以及其他实例是否已占用端口。自启动每个进程只尝试一次，排除冲突后可手动 `Start Server`。详见[安装与停用](#随-sketchup-自动启动-mcp) |
| SketchUp 读不到当前选择 | 检查扩展是否启动、两端版本是否兼容。更新环境变量后重启终端和 Codex，再执行[只读连接检查](#连接模型) |
| CAD 能找到控制台，但辅助库未加载 | 用 `info` 的 `-v` 输出查 `HL-LIB LOADED`。核对编码和 `cad-edit/lisp/lib.lsp` 来源，按本机要求检查 [TRUSTEDPATHS](https://help.autodesk.com/view/ACD/2025/ENU/?guid=GUID-2FB4611D-F141-48D5-9B6E-460EB59351AF)。只信任经审核、有写入保护的专用目录，避免信任整个仓库或关闭 `SECURELOAD`。加载未确认前停止写入 |
| CAD 输出缺图框或打印失败 | 查外参保存路径、栅格图像和字体。用 `--xref` 指定相对路径，跨盘可用 `--xref-map` 做[外参映射](.agents/skills/cad-edit/reference/commands.md#外参映射)。只有确认外参为有意卸载且本次允许省略时，才在 `ctb` 和 `plot` 中分别用 `--confirmed-unloaded` 逐个指定完整外参块名 |
| 平面图没有定比 PDF | 核对校尺数据和纸张容纳范围。无尺度时默认输出像素单位 DXF、非定比 SVG |
| 导出提示目录或文件已存在 | 平面图样例换一个新 `--out` 目录。CAD 单页换 `--out` 文件，批量打印换 `--outdir` 目录 |

## 验证范围

- 使用合成两室平面测试基线、门弧、校尺、蒙版、图层、PDF 和重名保护。样例已经给出核对过的数据，不能据此推断任意照片的识别准确率。
- 在 Windows 上用 AutoCAD 2025 的样图副本测试中文布局、外参、打印样式、导出、备份与读回。
- 早期版本使用 SketchUp 2026 与扩展 0.4.0 的本机接口测试了构件创建、移动、旋转、共面分割边清理和存盘重开。共面分割边清理未在本次 0.5.0 测试中复测。

### SketchUp MCP 0.5.0 实机验证

**已通过从 Codex 到 SketchUp 的连接、建模、保存和重启读回测试。** 测试环境为 Windows、SketchUp 2026（26.1.185）、Codex CLI 0.180.0 的 `app-server`。SketchUp 扩展和 Python 包 `sketchup-mcp2` 均为 0.5.0。

| 验证步骤 | 实测结果 |
| --- | --- |
| 启动与认证 | 正式安装后，两份 Codex 配置分别连接成功。两端版本均为 0.5.0，`compatible=true`，`error=null` |
| 读取与创建 | 核对测试文档，创建并选中 1200 × 600 × 900 毫米的长方体组。选择集和构件查询返回的对象、尺寸一致 |
| 变换与材质 | 绕竖轴旋转 90°，移动并赋色。世界坐标下的包围盒尺寸为 600 × 1200 × 900 毫米，仍为六面闭合实体，体积 0.648 立方米 |
| 保存与读回 | 另存 SKP 后重开副本，再完全退出 SketchUp，重启服务并打开保存的原文件。尺寸、位置、材质和体积一致，三次视口截图逐字节相同 |

上方的 [`uvx` 配置](#连接模型)已在独立环境中验证。正式安装复测使用本机启动器为 MCP 进程提供认证，启动器不随仓库分发。该轮发现 20 个工具，实际使用其中 10 个，成功调用 41 次。测试通过接口直接调用工具，未评估自然语言自动选工具的准确性。首次安装后仍需在自己的测试模型中核对文件、选择与尺寸。

### 自启动扩展验证

在 Windows、SketchUp 2026（26.1.185）和双端 MCP 0.5.0 下，使用 Auto Start 1.0.0 连续两次冷启动，Codex 均直接连到对应的测试模型。执行 `Stop Server` 后切换模型，服务保持停止。退出 SketchUp 后端口释放。安装包中的两个 Ruby 文件与实测文件逐字节一致。其他平台和版本尚未验证。

## 来源与许可

各部分保留自己的许可与署名。仓库提供工作流、源码和合成样例，另在 GitHub Releases 提供自启动扩展安装包。不含个人建模对话、项目图纸、私有素材包或预编译 DLL。

- [SketchUp MCP Auto Start](extensions/sketchup-mcp-autostart/) 是本仓库独立提供的辅助扩展，调用 [zinin 主扩展](https://github.com/zinin/sketchup-mcp2) 的启动接口。上游接口或扩展名称变化后需重新核验。
- SketchUp 建模部分基于 ADAI SketchUp Open Base。**建筑建模 Skill 由 ADAI 老王提供**。保留 [CPAL-1.0](.agents/skills/professional-sketchup-modeling/LICENSE)、[署名与改动记录](.agents/skills/professional-sketchup-modeling/NOTICE) 和 [上游项目](https://gitee.com/laowang2026/adai-sketchup-skill-mcp)。
- AutoCAD 工具保留 [xy425yi 的 MIT 许可](.agents/skills/cad-edit/LICENSE)。二维重建工具与合成样例保留 [YImingZHANG615 的 MIT 许可](.agents/skills/floorplan-to-vector/LICENSE) 与 [第三方声明](.agents/skills/floorplan-to-vector/THIRD_PARTY_NOTICES.md)。
- 可选的室内整案流程保留 [Rumeasiyan 的 MIT 许可](.agents/skills/professional-sketchup-modeling/references/optional/interior-design/LICENSE)。外部插件和素材按其各自来源使用。
