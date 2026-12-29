# SketchUp 可编辑建模

## 分组和复用

先读用户指定样本中真正需要的部分，观察独立对象、重复件、收口和曲面拆分。在当前项目中按可单独选择、替换、变形的范围分组，名称标明对象或部位。相同几何共享组件定义，单件变体先沿完整宿主路径检查共享范围，必要时逐级独立化。原始边面保持 Untagged / Layer0，标签给组或组件。

先在真实安装位置完成一个代表件，量安装面、朝向、端点、接缝与装配后的实边。扩展前确认变体边界，复制后查转角、镜像件和最后一跨。位置与组件原点不一致时，按安装锚点定位。复用及坐标换算见 [操作库](../runtime/operations.md)。

## 原尺寸替换总成

整组替换已有构件并保留来件尺寸时，先区分原位对象、临时粘贴的来件和随组设备。将各柱心、落地面、正面方向换算到同一坐标，用整体旋转和平移对位，保持原比例与设备相对位置。比较多个控制点的剩余偏差。外缘、断面或柱距不同时，分别记录原位控制值与来件实测值，不能靠缩放消除差异。

在授权范围内完成替换后，复量柱心、接地、朝向和整组尺寸，核对设备数量、原生尺寸标注锚点及相关场景。检查临时粘贴处是否有残件或重影，仅处理能确认属于本次且获准移除的对象。

## 根据形体选原生几何

| 情形 | 做法 | 检查 |
| --- | --- | --- |
| 体量占位 | 基本体按实际跨度摆放，名称标清占位 | 回读尺寸和位置，不把包围盒当成成品构造 |
| 连续共面、带弧边的铺装与平台 | 用闭合轮廓和内环围出原生面，顶底面完整，厚度沿曲边分段做侧壁 | 核对孔洞、外环、面朝向和可选取范围。隐藏三角线仍是碎面 |
| 真实纵坡、台地和折面 | 按标高控制点和必要坡折分面，保留设计高差与可编辑平面 | 按法向断面复量，合并前后比对覆盖、接边和标高 |
| 等截面构件与正交墙 | 闭合面推拉，或使用 [prism_xy 与 wall_x](../runtime/references/zinin-ruby.md)。洞口按区间留空，框、扇、玻璃归入对应整樘 | 区分多块实体组合与单体。验证真实贯通和墙厚方向 |
| 曲面、变截面与屋盖 | 用控制截面、曲线或网格建外形，再补真实厚度及接合 | 复核点序和法线。柔化连续曲面内部拼缝，外轮廓与真实折角留硬边 |

## 材质和视图

统一材质可以赋给对象，分材质及定向纹理落实到面。检查镜像后外露正面与纹理尺度，勿用背面着色遮盖反面。处理风格要求时先把参考图落实到具体构件、色彩、光泽和纹理，保留未指定替换的原饰面。工具赋色可能拆散共享实例，先确认范围再操作。

无明确色板、仅需概念配色时，可参考暖白配浅木、深灰配黑金属与砖红、柔白配浅橡木或石灰白配海蓝。色彩建议不代表已有相应材质包。具体材质以项目样板为准。

截图只临时切换显示方式、相机和遮挡关系，结束后恢复。要交付保存的场景再明确设置场景可见性。仅改配色不能代表已替换家具或配置灯光。

复杂层级先按[坐标与共享定义](../runtime/references/zinin-runtime.md#单位坐标与共享定义)核对实例路径，曲面和组合构件可查[建筑构造](building-details.md)。旧托管后端的命令、自动回滚和审查回执不适用于本库。

<!--
The contents of this file are subject to the Common Public Attribution License Version 1.0 (the “License”); you may not use this file except in compliance with the License. You may obtain a copy of the License at https://opensource.org/license/cpal-1-0 or in the accompanying LICENSE. The License is based on the Mozilla Public License Version 1.1 but Sections 14 and 15 have been added to cover use of software over a computer network and provide for limited attribution for the Original Developer. In addition, Exhibit A has been modified to be consistent with Exhibit B.
Software distributed under the License is distributed on an “AS IS” basis, WITHOUT WARRANTY OF ANY KIND, either express or implied. See the License for the specific language governing rights and limitations under the License.
The Original Code is ADAI SketchUp Open Base.
The Initial Developer is the ADAI SketchUp Open Base project (ADAI contributors).
Portions created by ADAI contributors are Copyright 2026 ADAI contributors. All Rights Reserved.
This adaptation is derived from the Original Code. See NOTICE for attribution and changes.
-->
