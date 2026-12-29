# 模型质量验收

先把用户要求写成可验证的关系。每项注明对象或位置、依据和测量方法、要求值、实测值、偏差与结论。明确哪些只检查、哪些可修改、哪些必须保持。当前项目未规定公差时报告实差，避免自行设定及格线。

## 检查范围与修改范围

将批注中的示例点、要检查的对象、获准修改的对象分开列明。圈出一个点可以帮助定位，检查和修改范围分别以本次要求为准。

- 要求全查同类节点时，按构造和宿主找齐相关实例，核对两端和各接头。报告总数、已查数、异常编号、未查对象和原因。范围或总数无法核实时如实说明。
- 仅复测指定项目时，对照原测点给出这些项目的前后证据。另有发现时单列，不扩大修改范围。即使要求全查，也只改明确获准的对象。

## 先看问题，再选证据

| 问题 | 有效证据 |
| --- | --- |
| 对图、尺度、位置 | 同坐标正投影叠合，再从真实几何读回端点、方向和标高。用 [图纸核对方法](plans-and-scale.md) 区分投影、实长和轴距 |
| 碰撞、悬空、穿插 | 用完整实例变换把对象放进同一坐标系。逐轴求较小上界减较大下界，三轴都有正重叠仅表示包围盒可能相交。曲面、旋转件、凹形和空洞再看实际轮廓、剖切、射线、接触面或封闭实体。区分表面贴合与体积交叠 |
| 房间、门窗、通行净距 | 检查实际内轮廓和对应高度的障碍。按构件朝向建立前方净空区，检查开门扫掠、洞口贯通、净宽净高。轴对齐外包框只作初筛 |
| 可推拉、接边、破面 | 查隐藏几何、真实面数、内外环、断边和面朝向。用户要求可推拉时，在可撤回的验证环境对代表面实际试推并撤回，复量恢复结果。只读任务不在原件试改 |
| 改一处却影响多处 | 查组件共享关系、实例路径、变换和数量。比较指定不变部分的边界、截面、接地、材质和层级，核查改动件与相邻件。 |
| 减面、瘦身、模型卡顿 | 先定位碎面、重复定义、重型实例、贴图和未引用资源。确认场景及材质引用，保留有效轮廓与高差。按同一口径比较保存文件字节、从根可达的面边、共享实例数和关键位置。同机位复看；面数变化后按覆盖、体积或轮廓检查，不能只比数量 |

## 同时修破面和减面

两项均获准时分两次验收，避免把修复带来的变化算成减面效果。

1. **先修复。** 区分设计洞口和意外开口，修复错误内环、缺面和断边。确认原生面、有效孔洞、宽度、标高、接触关系及要求保留的可推拉性，记录合格状态和测点。
2. **再简化。** 分步合并冗余共面边、复用相同定义。以修复合格时的状态为基准，按同一统计范围和原测点复核几何与可编辑性。获准保存且有可比版本时，再比较同口径文件大小。发现退化时停止推广，定位并撤回本次有问题的简化步骤，保留已通过验收的修复。

只获准减面却发现破面会影响验收时，先报告受影响位置及所需修复。只读检查到诊断为止。

## 清理共面边后检查实体

删边前记录目标组或组件的实例路径、闭合状态和可用体积，标明哪些开口或内孔是设计要求。对原本闭合的构件，删边后核对是否仍是闭合实体，并在相同实例变换和单位下比较体积。若出现意外开口、面缺失或无法解释的体积变化，停止推广并撤回本次有问题的几何操作，查清后再交付。保存后再核受影响构件。

原本是开放曲面或薄片时，比较边界环、孔洞和覆盖，不为取得体积而封闭设计开口。只读检查不执行删边。

## 从已有模型检查视图

只要求查看当前模型或出无遮挡视图时，先查文档和已有场景。记录相机、投影方式、图层与对象可见性，优先用已有场景或临时视图。若只读要求不允许改变现场状态，在独立查看环境中取景，无法做到时明确说明。避免用删除遮挡物来取景。

正立面检查对准立面法向并核实正投影。对比改动时采用可比的机位和画幅，保留全幅与必要的局部近景。通过 `get_viewport_screenshot` 或可用的原生导出取得实际图像，确认目标、时间点和画面内容。取图后恢复现场，复查相机与可见性。区分模型截图和概念效果图，用户只要概念图时无需写入 SKP。

## 交付前

1. 对照改前记录复测目标，修正后沿原测点再量。只抽查时标明覆盖范围。仅在授权保存时按 [保存与交付](../runtime/operations.md#保存与交付) 处理，不关闭有未保存内容的窗口。
2. 分开报告几何写入、尺寸检查、视觉检查、文件保存和磁盘读回。只读检查不保存模型。磁盘读回要确认读的是交付版本；哈希一致仅说明复制一致。
3. 取能暴露问题的视角，查看实际图像。整体看空间关系，正投影核位置，近景和剖面核节点。截图失败时只补图。交付文件或问题清单，区分通过、偏差、无法验证及原因。几何检查无法替代工程计算或合规核验。

对比前后视图时核对相机位置、目标点、投影和裁切范围。构件或上级实例发生变换后，重新查看受影响的接口。

<!--
The contents of this file are subject to the Common Public Attribution License Version 1.0 (the “License”); you may not use this file except in compliance with the License. You may obtain a copy of the License at https://opensource.org/license/cpal-1-0 or in the accompanying LICENSE. The License is based on the Mozilla Public License Version 1.1 but Sections 14 and 15 have been added to cover use of software over a computer network and provide for limited attribution for the Original Developer. In addition, Exhibit A has been modified to be consistent with Exhibit B.
Software distributed under the License is distributed on an “AS IS” basis, WITHOUT WARRANTY OF ANY KIND, either express or implied. See the License for the specific language governing rights and limitations under the License.
The Original Code is ADAI SketchUp Open Base.
The Initial Developer is the ADAI SketchUp Open Base project (ADAI contributors).
Portions created by ADAI contributors are Copyright 2026 ADAI contributors. All Rights Reserved.
This adaptation is derived from the Original Code. See NOTICE for attribution and changes.
-->
