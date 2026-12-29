# Ruby 建模辅助库

库在 [scripts/zinin_geometry.rb](../scripts/zinin_geometry.rb)，定义模块 `ZininSkillGeometry`。
通过文件工具读取实际代码，拼接本次调用，再传给 eval_ruby 的 code。
不要把本机 skill 路径写死在共享脚本中；远端 SketchUp 未必能读代理侧文件。
加载库只定义函数，不自动建模、不保存、不切换文档。库面向根级新建；
已有嵌套对象修改需单独编写明确作用域的事务。

## 幂等任务组与事务

```ruby
# 在 code 前面附上 zinin_geometry.rb 的内容。
result = ZininSkillGeometry.build_once(
  "project-unique-key/stage-01", "Building shell"
) do |entities|
  ZininSkillGeometry.wall_x(
    entities, "Wall with door", 3000, 200, 2800,
    openings: [{x: 1000, z: 0, width: 900, height: 2100}]
  )
end
result.to_json
```

key 在本项目/步骤中保持唯一且稳定。build_once 检查根组属性，找到则返回 already_exists，
不再执行 block。这只防止重复创建；不是参数更新或内容完整性证明，返回后仍需核对实际对象。
要修改参数，明确定位原组并局部编辑/受控替换，不靠换 key 叠加副本。
任务组正在编辑时 helper 拒绝根级新建；先确认上下文，不能悄悄关闭用户编辑路径。

`transaction(label) { ... }` 封装一次几何提交；不要嵌套事务。
异常会 abort_operation，调用方必须处理失败。标准 typed tools 已有事务，不要再从 Ruby 嵌套调用它们。

## 几何函数

全部函数参数为 mm；调用只影响传入的 entities，以下坐标是父级局部坐标。

- `box(entities, name, [w,d,h], origin: [x,y,z])`：创建独立组，正尺寸。
- `prism_xy(entities, name, points_xy, height, z: 0)`：简单无孔闭合 XY 轮廓沿 +Z 挤出，
  自动纠正底面朝向。自交/带孔轮廓需另建算法；点列表不重复闭合点。
- `wall_x(entities, name, length, thickness, height, openings: [...])`：
  沿局部 +X，墙厚占 +Y，底部 Z=0；洞口 {x,z,width,height} 均相对墙体。
  将洞口边界分成网格，仅构造实墙部分；门洞 z=0，窗洞 z=窗台高。
  子块是可编辑独立实体，整个墙组不是单一布尔实体；需要整体实体时另做合并及 manifold 检查。
- `copy_instance(entities, source, name, offset_mm)`：
  同一父 entities 内添加共享 definition 实例，相对父坐标偏移。
  源为 Group 时先将该母型转成 ComponentInstance，源 ID/句柄可能改变，调用后重新查询；
  只在用户需要组件复用时这样转换，不用于要求保留 Group 类型的目标。
- `info(group)`：返回 entity_id、persistent_id、parent 坐标 bbox_mm；
  根级组时等于世界坐标。嵌套对象要用完整实例路径再计算世界 bbox。

房间墙应从净边界向外偏移，墙洞放在相应局部轴。创建前保证母型尺寸/标高；
旋转墙组不会自动修正房间内外侧，需核实厚度方向。
重复构件先检查一个真实样板，再复制实例；避免在很远世界坐标直接细分小曲面，
宜局部构造后只施加一次装配变换。

## 修改已有对象

用实际返回的 entityID 通过 model.find_entity_by_id 定位；
persistent_id 则用 model.find_entity_by_persistent_id，二者不要混用。
在事务前核对类型、宿主和作用范围；单实例几何变化先 make_unique。
对于共享定义嵌套对象须说明具体 InstancePath，不能只凭名称匹配。
保存/关闭文档、批量删除模型、purge_unused 不属于这些几何 helper。

## 验证

每步读实际尺寸、体积/实体状态和任务标记；对真实开洞可用有针对性的射线或剖切检查，
只读墙体外包围盒不能证明已开洞。再获取实际视图检查构造。
失败回滚只覆盖几何数据库，不覆盖外部文件/相机，因此自定义视图需 ensure 恢复。
保存相机时不能只保留 view.camera 的引用（可能随视图一起变化）；复制 eye/target/up 数值、
perspective?、fov/height 及本次会改动的其他参数，恢复时新建 Camera 并核对这些值。

<!--
The contents of this file are subject to the Common Public Attribution License Version 1.0 (the “License”); you may not use this file except in compliance with the License. You may obtain a copy of the License at https://opensource.org/license/cpal-1-0 or in the accompanying LICENSE. The License is based on the Mozilla Public License Version 1.1 but Sections 14 and 15 have been added to cover use of software over a computer network and provide for limited attribution for the Original Developer. In addition, Exhibit A has been modified to be consistent with Exhibit B.
Software distributed under the License is distributed on an “AS IS” basis, WITHOUT WARRANTY OF ANY KIND, either express or implied. See the License for the specific language governing rights and limitations under the License.
The Original Code is ADAI SketchUp Open Base.
The Initial Developer is the ADAI SketchUp Open Base project (ADAI contributors).
Portions created by ADAI contributors are Copyright 2026 ADAI contributors. All Rights Reserved.
This adaptation is derived from the Original Code. See NOTICE for attribution and changes.
-->
