# 识图、尺度与原生标注

适用于以 CAD、PDF、照片或参考模型建立、核对 SKP。仅交付二维图时，根据原件选择 [DWG 编辑](../../cad-edit/SKILL.md) 或 [扫描图矢量重建](../../floorplan-to-vector/SKILL.md)。

## 先找可复量的基准

- 读取原图并核对版本、图层、方向、图纸单位、轴网和标高零点。CAD 优先提取矢量。PDF 区分矢量内容与扫描底图，混合页逐区判断。
- 平面图片以已知长度定比例，记录图像原点、像素向下的 Y 轴怎样映射到模型坐标。用另一处已知跨度复核。透视照片只在有依据的同一平面内校尺，进深和遮挡部分另找剖面、侧视图或现场数据。缺乏依据的值标为估算。
- 指定参考模型用于学习构件拆分、接合与复用。沿用尺寸前核实它是否对应当前项目的同一对象与测量方向。
- 只读时在答复中列明来源和尺度依据。获准维护导入记录时，在 `imports/<import-id>/` 留存来源引用、坐标变换、轮廓、墙段、洞口所属墙及区间、负空间与尺度依据。区分图纸提取、人工判读、用户给定及暂定值。附件无本地路径时记录附件引用。更新已有 `design_model.json` 时保留其结构。

## 多份底图有差异时

按用途分别确定位置和数量、宽度、转角轮廓、构件做法的来源。记录采用的图号或版本及理由。同一张图可以只控制其中一项。仅在本次明确指定时用地图补充线形，资料的优先顺序由当前项目决定。

用共同控制点对齐底图和模型，对冲突处逐项编号，在同坐标的局部放大图中标出多建、漏建、线形偏差及待判项。只读任务不改源图。影响定位或尺寸的矛盾无法消解时，列出各依据会造成的差异，先处理不受影响的部分。

## 从底图建立可编辑几何

1. 原生导入前查清宿主支持的类型与选项。SKP 可用 `definitions.load` 后放置实例，受支持的 DWG/DXF 可用 `model.import`。贴入图片只完成了底图定位。
2. 核对总宽、分段尺寸之和、凹角、阳台和洞口。按墙厚与开口区间建立实墙，正交洞口可用 [wall_x](../runtime/references/zinin-ruby.md)，复杂轮廓在局部坐标内成面挤出或建网格。重点查图纸留白是否被错误封实。
3. 新几何放入独立任务组，顶视对齐来源，局部视图检查洞口与轮廓闭合。比例或识图有误时先修正参数，再替换授权范围内的受影响几何，避免二次导入叠加或覆盖手工修改。

## CAD 对照与 SketchUp 标注

按对象列出「定位与测点｜图纸值｜用户另行指定值｜模型实测｜相对采用基准的偏差」。保留原始差异，注明单位和方向。核对外墙拐点与分段尺寸、柱心与柱距、相对标高。各侧出檐从图纸指定的墙面或柱轴量至对应檐口，逐侧列值。双线轮廓先区分控制线和最外饰面。

指定长度模数时，按[构件定尺](building-details.md#主形与代表段)区分可调整的下料尺寸与需要精确保留的定位点。遇到瓦坡，另做[坡比验算](building-details.md#坡度屋脊与檐角)。

要求在模型中显示尺寸时，创建原生尺寸标注，注明轴心投影量法。保存能看清两端测点与数值的场景，从该场景截图。读回 SKP 后核对标注起止点、显示值、实际几何和场景可见性；仅有截图时不能认定原生标注已交付。

操作遵循 [zinin 运行约定](../runtime/references/zinin-runtime.md)，对图结果按 [质量验收](model-review.md) 复核。

<!--
The contents of this file are subject to the Common Public Attribution License Version 1.0 (the “License”); you may not use this file except in compliance with the License. You may obtain a copy of the License at https://opensource.org/license/cpal-1-0 or in the accompanying LICENSE. The License is based on the Mozilla Public License Version 1.1 but Sections 14 and 15 have been added to cover use of software over a computer network and provide for limited attribution for the Original Developer. In addition, Exhibit A has been modified to be consistent with Exhibit B.
Software distributed under the License is distributed on an “AS IS” basis, WITHOUT WARRANTY OF ANY KIND, either express or implied. See the License for the specific language governing rights and limitations under the License.
The Original Code is ADAI SketchUp Open Base.
The Initial Developer is the ADAI SketchUp Open Base project (ADAI contributors).
Portions created by ADAI contributors are Copyright 2026 ADAI contributors. All Rights Reserved.
This adaptation is derived from the Original Code. See NOTICE for attribution and changes.
-->
