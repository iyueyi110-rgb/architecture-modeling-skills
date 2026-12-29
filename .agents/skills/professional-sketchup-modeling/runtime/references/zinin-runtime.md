# zinin SketchUp 共用运行约定

已在 Windows 上用 Codex CLI 0.180.0 和 SketchUp 2026 实测双端 0.5.0，覆盖认证、建模、保存和重启读回。按 [0.5.0 发布说明](https://github.com/zinin/sketchup-mcp2/releases/tag/v0.5.0) 配置扩展与 Python 端，避免和 0.4.x 混用。通过环境变量 `SKETCHUP_MCP_TOKEN` 向 MCP 进程提供本机认证信息，不显示或记录实际值。更改认证配置后重启相关进程。

先看实时工具定义，工具名示例省略客户端前缀。共享技能中不写机器专用安装路径。

## 连接和作用域

每次新建模任务先 get_version（compatible=true 且 error=null），再 get_model_info 核对文档。
需要复杂 Ruby 时，用只读 eval_ruby 查询版本/active_path，确认权限和编辑上下文。
连接不通按实际错误排查；Windows 启动桥接的菜单是“扩展程序 → MCP Server → Start Server”。
当前连接走本机 TCP，不再检查 /tmp/su_bridge.sock，不运行 Harness/ADAI 启动器。
多台机器同步的是技能；MCP 配置与 SketchUp 桥接需要各机具备，不假设同步后自动可连接。

用 get_selection / find_components / list_components 定位目标，分页直到相关范围完整；
get_component_info 核对名称、标签、层级和 bbox。名称不保证唯一，模糊匹配不是删除授权。
保留用户未保存模型和无关内容。新建在独立任务组；重建只替换该任务组或明确授权目标。
不要把旧“clean_scope=all”转成清空全场景。操作中串行调用 SketchUp。

## 工具与替代关系

| 原工作需求 | 当前实际执行 |
|---|---|
| 场景、选择、定位 | get_model_info / get_selection / list_components / find_components / get_component_info |
| 方盒、圆柱、圆锥、球 | create_component |
| 移动/旋转/缩放 | transform_component |
| 材质 | set_material |
| 标签 | list_layers / create_layer；赋标签用 Ruby |
| 墙、洞口、截面、网格、复制实例 | eval_ruby + SketchUp Ruby API；辅助库见 zinin-ruby.md |
| 实体并/差/交 | boolean_operation；差集为 target−tool，先确认封闭实体 |
| 截图 | get_viewport_screenshot；返回图像须实际查看 |
| 临时文件导出 | export_scene，按返回宿主路径取文件 |
| 明确路径保存 | eval_ruby 中 model.save(path)，核对返回值；不与几何事务混合 |
| 删除 | delete_component，或 scoped Ruby |
| 撤销 | undo，仅在确认最后一步是本任务操作时使用 |
| 项目阶段/版本/来源/审查 | 代理读写项目文件，查询实际几何和截图；没有等价服务端管理器 |
| 素材库和外部检索 | 本地文件/现有模型/可用搜索工具；zinin 没有内置素材注册库 |

原 ADAI 的 sketchup_project_*、sketchup_runtime、geometry_diagnose、PipClawManagedBuild/context、
Harness 的 plan_bathroom、execute_project_model、自动导入/修复和项目审核接口均不在 zinin 中。
旧参考中的这些调用不可照搬；几何方法可移植，事务、绑定、回执、审核和恢复必须按本约定执行。
这层是技能与 Ruby 适配，不提供旧接口的网络兼容服务。

## 单位、坐标与共享定义

- typed tools 的长度为 mm，角度为度。Ruby API 长度为英寸；入参用 value.mm，输出用 length.to_mm。
  即使模型显示单位是毫米，Ruby 的裸数字也不是毫米。
- create_component 返回的是 Group，非自动共享的组件定义实例。
  cube dimensions=[x,y,z]；cylinder/cone 的 [0] 是直径、[2] 是高度，sphere 只取 [0]。
- create_component.position 和 transform_component.position 都是 bbox 最小角的绝对世界坐标，
  不是中心或偏移量。用户给中心时先减半跨度；用户给偏移时加到当前 min。
- transform_component.rotation 是围绕 bbox 中心的相对世界 X→Y→Z 旋转；
  scale 是相对因子；position 最后执行。重复旋转/缩放会累积，不能超时直接重放。
- 标准工具返回 bbox_mm，空几何可能为 null。成功后确认尺寸和目标边角再继续。不要把世界坐标的最小角或中心当作定义内的原点。要在旋转后的构件上划线，先取目标面的局部顶点，或把世界测点用完整实例变换的逆矩阵换回局部坐标。
- 原生 Ruby 中局部点、实例变换和世界坐标要分清。嵌套时使用完整 InstancePath 的变换；
  世界变换 T 在父系 P 下转换为 P.inverse * T * P。
  typed transform 对嵌套实体的行为不要假设和根级完全一致；复杂路径显式用 Ruby。
- 共享 definition 内修改会影响兄弟实例；单实例变体先 make_unique（必要时逐级），再重找子对象。
  set_material 对组/实例会使其独立，颜色可能应用到内部；重复构件共材质可在母型层有意赋色。
- 几何边面保持 Layer0，标签加在组/实例。布尔运算可能生成新 id；之后重新定位。
- bbox 交叠只是粗筛，不证明真实碰撞；检查负空间/真实洞口时不能仅比较 bbox。

## Ruby 与错误处理

`eval_ruby` 返回最后表达式的 to_s，puts 不作为结果；最后写 result.to_json。
它不自动开始事务。变更脚本必须 start_operation → commit_operation，
异常 abort_operation 并重新 raise；不可吞异常后提交部分结果。
可使用 [zinin-ruby.md](zinin-ruby.md) 的辅助库。纯读取不创建事务。
Ruby 事务不回滚外部文件写入、相机变化或定义的 Ruby 方法；这些需单独处理。

返回值可能是错误文本，不能仅凭 MCP isError=false 判断成功；
检查 result 中错误前缀或预期 JSON 字段，读取实际对象复核。
超时/断线意味着结果未知：先重连并按步骤标记、名称、persistent_id 和 bbox 查询，
查到已提交对象就读取/继续，不生成新 key 重做。无法判断则报告不确定，不重复创建。
已明确回滚的操作可修参数后重试。截图失败只补截图，不重建。
未经本任务控制的最后一个操作不能用 undo 清理；使用明确目标清理更安全。

## 项目记录（本地约定，非旧服务端 schema）

已有 design_model.json 保留结构，表示设计意图；先把现场手工改动与之核对。
只读续查、出方案或只取截图时不写项目日志、规则、导入记录或模型文件。需要留痕时仅在本次答复或指定报告中说明依据。

获准维护项目记录且需要跨轮续作时，在项目目录维护 sketchup-worklog.json。可按下列结构记录。

```json
{
  "schema":"local-zinin-v1",
  "backend":"zinin/sketchup-mcp2",
  "units":"mm",
  "model":{"path":"用户实际模型路径","guid":"实际查询值"},
  "steps":[
    {"key":"任务唯一键/步骤键","intent":"创建主形","status":"planned",
     "objects":[],"checks":{"dimensions":"not_run","visual":"not_run"}}
  ]
}
```

执行前 planned；收到且核对成功后 applied，并写真实 entity_id、persistent_id、bbox_mm 和参数。
返回未知则 unknown，失败已回滚才 failed。阶段截图看过才写 visual=passed/failed。
路径/GUID/ID 是定位线索，另存、重开或删除重建后要重新验证，不是持久访问令牌。
用普通文件工具更新并校验 JSON；不要把项目路径、设计源文件或机密写入共享技能。
无项目记录的简单操作不强制建一整套目录。

<!--
The contents of this file are subject to the Common Public Attribution License Version 1.0 (the “License”); you may not use this file except in compliance with the License. You may obtain a copy of the License at https://opensource.org/license/cpal-1-0 or in the accompanying LICENSE. The License is based on the Mozilla Public License Version 1.1 but Sections 14 and 15 have been added to cover use of software over a computer network and provide for limited attribution for the Original Developer. In addition, Exhibit A has been modified to be consistent with Exhibit B.
Software distributed under the License is distributed on an “AS IS” basis, WITHOUT WARRANTY OF ANY KIND, either express or implied. See the License for the specific language governing rights and limitations under the License.
The Original Code is ADAI SketchUp Open Base.
The Initial Developer is the ADAI SketchUp Open Base project (ADAI contributors).
Portions created by ADAI contributors are Copyright 2026 ADAI contributors. All Rights Reserved.
This adaptation is derived from the Original Code. See NOTICE for attribution and changes.
-->
