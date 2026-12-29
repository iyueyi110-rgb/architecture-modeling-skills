# SketchUp 常用操作（zinin）

先读[运行约定与工具映射](references/zinin-runtime.md)，特别是单位、位置锚点、作用域和 Ruby 事务。
下列示例最初依据 zinin/sketchup-mcp2 0.4.0 的本机接口编写。双端 0.5.0 已实测连接、模型与选择查询、构件创建和变换、赋色、Ruby 调用、截图及保存重开。使用前核对两端兼容性和实际工具参数。

## 高频操作

以下是工具参数示例，工具通过当前 MCP 客户端调用，不是待执行的 Python 函数。

| 需求 | 实际工具与参数 |
|---|---|
| 健康检查 | `get_version({})`，检查 compatible 和 error |
| 模型/选择集 | `get_model_info({})`、`get_selection({})` |
| 查找对象 | `find_components({name:"vanity",response_format:"detailed"})`；结果截断时继续分页 |
| 创建柜体占位 | `create_component({type:"cube",name:"vanity",dimensions:[600,460,850],position:[400,0,0]})` |
| 绝对移动 | `transform_component({id:返回的id,position:[800,0,0]})` |
| 相对旋转/缩放 | `transform_component({id:返回的id,rotation:[0,0,90],scale:[1,1,1]})` |
| 赋色 | `set_material({id:返回的id,material:"#F5F0E8"})` |
| 复核 | `get_component_info({id:返回的id})`，核对 bbox_mm |
| 截图 | `get_viewport_screenshot({view_preset:"iso",restore_view:true,max_size:1200})` |
| 删除指定对象 | `delete_component({id:已定位且获授权的id})` |

复杂轮廓、墙洞、成批实例用 `eval_ruby`。调用前读
[Ruby 辅助库用法](references/zinin-ruby.md)与[实现](scripts/zinin_geometry.rb)。
同一次请求串行修改 SketchUp，执行失败后先查现场再重试。不得把模型总包围盒当作当前目标的尺寸。

## 组件复用和几何组合

1. 先查选择和项目现有构件，按名称、标签、层级及位置交叉定位，结果截断时分页。量实际宽深高、朝向与安装点。需要外部资产时查 [模型来源与导入](../references/optional/sketchfab-search.md)。
2. 本地 SKP 在宿主能读的路径上用 `model.definitions.load(path)`，通过 `entities.add_instance(definition, transform)` 放置。若有资产表，记来源、用途许可、实例及实测尺寸。组装同型件优先共享定义，单件改型先核对各层父定义。材质批改先确认是否应影响全部实例。
3. 简单基本体用工具，正交墙和实墙分段用 Ruby 库。局部坐标构造后再装配，远离世界坐标原点时尤其要避免小尺度细部丢失。边面与标签、曲面与内孔见 [建模规范](../references/sketchup-modeling.md)。

## 坐标与定位

先核实正方向、根级与嵌套路径。以房间局部轴计算，旋转到目标朝向后重新量包围盒。矩形净边界左下角为 (x0,y0)，宽深 W、D，物体跨度 w、d。轴对齐时，可按下表求包围盒最小角，再换回实际坐标。

| 需求 | 求解 |
| --- | --- |
| 居中、落地 | X = x0 + (W − w)/2，Y = y0 + (D − d)/2，Z 取实测完成面 |
| 靠轴向墙面 | 负向侧用起点 + 净缝，正向侧用终点 − 物体跨度 − 净缝。靠墙物件按安装面控制进深 |
| 右移一段、再转一定角度 | 分两次调用。先把位移换到世界轴，加到原最小角，仅传 position。读回新中心后仅传相对 rotation，核对旋转中心和最终外廓。同次传入时 position 最后生效，旋转可能改变最小角 |
| 叠放或相邻 | 按实际承托面或安装点对齐。倾斜、曲面或旋转宿主用轮廓及局部坐标复核，勿把实例原点等同于包围盒角点 |

项目续作和设计约束见 [项目记录](references/project-records.md)。核对结果见 [验收方法](../references/model-review.md)。

## 保存与交付

| 任务 | 文件处理 |
| --- | --- |
| 只读检查、方案或截图 | 不保存、另存或覆盖模型。仅导出本次要求的图像或报告。 |
| 局部修模 | 明确要求修改当前模型并保存时，核对活动文档身份、路径和未保存内容，在同一会话操作，保存回核实过的原路径。若会连同未授权的其他修改一起落盘，先说明冲突并确认范围。 |
| 新建或整体重做 | 交付新成果时默认另存到空闲路径，保留来源文件。用户明确要求更新指定原件时按授权执行。 |
| 指定另存、保留某版或仅修改不存盘 | 遵从本次要求。目标已存在且未获覆盖授权时，停止覆盖并核对目标。 |

检查取景前记下原相机和可见性，检查结束后恢复。除非要求保留新取景，先恢复再保存，避免把临时视图写回原件。

备份按本次要求处理，默认不额外创建手动备份。“原位保存”或“无需另存”均不授权删除副本。仅在明确要求本次不留备份时，先核对已有文件，保存并从磁盘读回验证通过后，核实手动和软件自动生成的副本，只清理能确认由本次操作新建且在授权范围内的备份。保留既有文件、恢复文件和来源不明的副本。不要改全局备份设置。编辑 DWG 另按 [CAD 的写前检查和备份](../../cad-edit/SKILL.md) 执行。

保存单独执行，不能靠撤销几何操作恢复磁盘。明确目标时可用 Ruby `model.save(absolute_path)`，核对返回值、实际路径、文件存在及读回的关键几何。未命名模型先确定文件名。`export_scene({format:"skp"})` 返回宿主临时文件，未命名模型不支持该导出。临时导出和截图都不能证明指定原件已经保存。

<!--
The contents of this file are subject to the Common Public Attribution License Version 1.0 (the “License”); you may not use this file except in compliance with the License. You may obtain a copy of the License at https://opensource.org/license/cpal-1-0 or in the accompanying LICENSE. The License is based on the Mozilla Public License Version 1.1 but Sections 14 and 15 have been added to cover use of software over a computer network and provide for limited attribution for the Original Developer. In addition, Exhibit A has been modified to be consistent with Exhibit B.
Software distributed under the License is distributed on an “AS IS” basis, WITHOUT WARRANTY OF ANY KIND, either express or implied. See the License for the specific language governing rights and limitations under the License.
The Original Code is ADAI SketchUp Open Base.
The Initial Developer is the ADAI SketchUp Open Base project (ADAI contributors).
Portions created by ADAI contributors are Copyright 2026 ADAI contributors. All Rights Reserved.
This adaptation is derived from the Original Code. See NOTICE for attribution and changes.
-->
