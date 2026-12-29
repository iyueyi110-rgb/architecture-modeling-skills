# 场地、市政道路与桥梁

## 从总图追到真实边界

将保存模型的正投影与同坐标 CAD 叠合，对照 [图纸基准](plans-and-scale.md) 区分现状和规划图层。疑似漏路或偏移时，从两端连接点沿中心线与两侧路缘追踪。路口按原始圆弧切点、半径或斜切端点复量，匝道渐变段同时检查内外边线。

沿行进方向在普通段、接头前后和变宽段分别取法向断面，检查实际宽度、路缘偏移、切向连续性与曲率变化。要求通行净宽时，在规定断面和高度扣除实际障碍并标明量测边界。区分设计加宽和接缝错位造成的局部缩颈。要求保留整体曲线时，锁定圆心、切点和接头位置，限定在构件边界与收口内处理。

立交两层投影接近时，按匝道接入的主路与实测标高配对。在共用接缝两侧取对应点，分列平面偏差和高差。沿匝道向前、向后查到相邻切点，同时查看主线两侧路缘，复核接头附近是否新增折点。

## 道路、地形与建筑接地

- 按本次确定的竖向方案处理路口、坡段和台地。场地随地形起伏还是按设计坡面挖填，由当前要求决定。不要把一个项目的坡度或路宽移作默认值。
- 路面、人行道与绿化共用实际边界。共面范围优先形成原生整面，仅在真实坡折、材质交界或构造变化处分段。简化后读回面覆盖、边界和孔洞，用近景查看接缝与坡折。
- 路面或桥面边改变后，仅裁切受影响的台地，剖看边缘是否形成尖柱、狭长缺口或悬浮面。先识别退化面，保留有实际用途的窄条。

分区调整地形时，依项目边界划出保护区、重塑区和交接带。先记录边界折点、道路标高和受保护对象的接地点，只在获准区域内改形。沿路肩、建筑基座和塔基取横断面，检查高差、遮挡、悬空和裂缝，按原测点复量保护区。

### 闭合环路被地形覆盖

先核对标高和净空。桥下或上下层道路可以有投影交叠，只有同层且设计要求互不占用的区域才按重叠排查。

1. 在二维图上检查多边形是否保留内环，确认孔洞轮廓及其所属外环。
2. 叠合三维地形网格与路面的俯视投影，量出交叠范围，核对成面时是否填掉内孔。
3. 在实际模型中沿车道查看上方遮挡，用剖面确认遮挡物与车道的关系。对照前两步定位首次出现偏差的环节。修复时保留能复现问题的最小闭环样例，按同样三步复测。

## 滨水设施并入场地与出图

- 从已保存的原生场地模型读取几何和原点，在同一坐标下对照总图的河岸、桥和待接入构筑物。
- 获准导入后，以原模型水面核对浮体标高，以原地形复量引桥岸端与步道接点。沿引桥横向和纵向抽测净空。按要求保存后，重新打开文件复量接合点。
- 需要汇报图时，先在总图标出活动范围、进出路径与岸上观察点，用典型剖面核对上下水路径和视线。按最终机位检查画面能否看清人从哪里进入、在哪里停留，以及从岸上何处能看到水上活动。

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
