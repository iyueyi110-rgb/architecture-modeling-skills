# 场地、市政道路与桥梁

## 从总图追到真实边界

将保存模型的正投影与同坐标 CAD 叠合，对照 [图纸基准](plans-and-scale.md) 区分现状和规划图层。疑似漏路或偏移时，从两端连接点沿中心线与两侧路缘追踪。路口按原始圆弧切点、半径或斜切端点复量，匝道渐变段同时检查内外边线。

沿行进方向在普通段、接头前后和变宽段分别取法向断面，检查实际宽度、路缘偏移、切向连续性与曲率变化。要求通行净宽时，在规定断面和高度扣除实际障碍并标明量测边界。区分设计加宽和接缝错位造成的局部缩颈。要求保留整体曲线时，锁定圆心、切点和接头位置，限定在构件边界与收口内处理。

## 道路、地形与建筑接地

- 按本次确定的竖向方案处理路口、坡段和台地。场地随地形起伏还是按设计坡面挖填，由当前要求决定。不要把一个项目的坡度或路宽移作默认值。
- 路面、人行道与绿化共用实际边界。共面范围优先形成原生整面，仅在真实坡折、材质交界或构造变化处分段。简化后读回面覆盖、边界和孔洞，用近景查看接缝与坡折。
- 路面或桥面边改变后，仅裁切受影响的台地，剖看边缘是否形成尖柱、狭长缺口或悬浮面。先识别退化面，保留有实际用途的窄条。

## 可选诊断案例

以下为既往项目中的检查线索。按现场症状选用，均非个人默认要求，不据此扩大检查或修改范围。

| 现象 | 定位和复验 |
|---|---|
| 建筑跨台地出现异常高差 | 区分主体高度与接地基座补偿量，分别核对底面覆盖、接地和楼体标高。 |
| 桥头有横线或台阶 | 侧视剖切路缘与桥面交界，查横跨路面的竖面、端盖或错高。仅隐藏边线可能留下实体障碍。仅在本次要求覆盖其他桥头时扩查。 |
| 护栏凹口或突折 | 以相邻正常段量栏杆对桥面边的偏距。先查桥面缺块或折角，再定位栏杆本身。若根因超出授权，报告需改位置，保留正常构件。 |
| 中分带、标线歪斜 | 由两侧实际路缘求道路中心，复查端头、断口、斑马线和遮挡处。勿把仅有一侧偏差的旧标线当作中轴。 |
| 桥下穿插或悬空 | 用桥下视角和截面检查墩顶与桥底的平面覆盖和竖向接触，并查灯具是否穿出桥面。道路标高改变后复查关联实例。 |
| 架空线中断 | 按塔线关系逐跨核对根数、挂点与垂度，找出漏组或无挂点的截断端。为可视性放大的直径须标明示意用途。 |

改动后按道路或桥面、路缘和护栏、标线与关联地形的顺序复查。对明确保留的对象，沿原测点比较修改前后的平面位置、断面和标高。

<!--
The contents of this file are subject to the Common Public Attribution License Version 1.0 (the “License”); you may not use this file except in compliance with the License. You may obtain a copy of the License at https://opensource.org/license/cpal-1-0 or in the accompanying LICENSE. The License is based on the Mozilla Public License Version 1.1 but Sections 14 and 15 have been added to cover use of software over a computer network and provide for limited attribution for the Original Developer. In addition, Exhibit A has been modified to be consistent with Exhibit B.
Software distributed under the License is distributed on an “AS IS” basis, WITHOUT WARRANTY OF ANY KIND, either express or implied. See the License for the specific language governing rights and limitations under the License.
The Original Code is ADAI SketchUp Open Base.
The Initial Developer is the ADAI SketchUp Open Base project (ADAI contributors).
Portions created by ADAI contributors are Copyright 2026 ADAI contributors. All Rights Reserved.
This adaptation is derived from the Original Code. See NOTICE for attribution and changes.
-->
