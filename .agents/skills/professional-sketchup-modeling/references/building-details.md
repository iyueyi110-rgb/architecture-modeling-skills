# 建筑形体与构造

## 主形与代表段

从交付视角找决定轮廓的屋面、曲面、退台、洞口及负空间。先核对整体比例和开敞关系，再在实际安装位置做代表段与转角或端头。按剖面量厚度、退进、高差和接触位置，确认后再推广同类构件。

影响轮廓、净空或投影的洞口、滴边、叠级和留缝保留原生几何。同规格构件共享定义。平面重复纹样可按实物比例和方向定位贴图。方案简模仍需表达可见厚度、分板和纹理。

## 屋面、歇山与檐沟

- **山面与檐角**　根据批注拆分底板、外层木条、瓦坡、脊和檐边，标出可改层与须保留的原饰面。由两坡交线定角脊走向，用相邻两道檐口的外表面裁出收头。正面近景核轮廓与材质，斜侧近景或剖面核挑出、退进和穿插，再复查同类转角。
- **瓦片**　菱形瓦在实际坡面排样，从同一顶点沿两条相邻实边量边长，搭接量、排距分别记录。俯视投影长度不能代替坡面实长。
- **沟道**　在样件同一横断面分别标明沟带总宽和沟底净宽各自的两条边界。先画外轮廓和净空，再建立底板与边壁。直通段保留整面，按实际开口、坡折、断面或构造缝分段。保存后逐角检查连接，在各侧代表断面复量总宽、净宽、底厚和两壁高差，查饰面等邻件是否占用沟道。落水孔按本次出图要求表达。要求封孔时逐孔检查旧孔处的沟底面与整圈沟道连续性。

## 立面、门窗与材料

- **包柱与饰面**　按同款产品规格先排一个真实柱面，量整板和裁板的长宽，核对方向、转角与拼缝宽度。保存后从板背量到饰面核成品厚度，另量槽深和纹理节距。资料缺项注明暂定值及依据。
- **门窗**　以洞口内外墙完成面为基准，实测墙厚和框厚，结合用途及项目要求定安装进深。确认墙体有真实开口。每樘可独立选取，框、扇、玻璃、上亮与五金归入同一组或组件。保存后复量框两侧到对应墙完成面的距离，从外侧逐樘点选并查原位置有无残留或重叠件。
- **牌匾**　从下横框沿竖柱追到牌匾支承处，按 [两端接触核验](landscape-joints.md) 检查。出檐和轴线尺寸按 [图纸基准](plans-and-scale.md) 复量。

曲面构件先区分等截面、变截面与重复单元。按[几何类型](sketchup-modeling.md)选方法，执行遵循 [zinin 运行约定](../runtime/references/zinin-runtime.md)。

古建截面放样、支座与翼角可查 [截面与承托示例](legacy/examples/ruby/ancient-construction-patterns.rb)。[多边形檐环示例](legacy/examples/ruby/polygon-eave-shell.rb) 适用于顶点对应、逆时针且内外嵌套的凸多边形，按竖向厚度生成中心留空的屋壳。歇山屋脊或任意复杂曲面应另选构造方法。

两个示例仅供提取几何函数。先核对参数单位、材料、当前宿主和目标实体集合，用 [本库 Ruby 事务](../runtime/references/zinin-ruby.md) 组织写入，再复量截面与支承关系。跳过旧托管入口和会话控制代码。

<!--
The contents of this file are subject to the Common Public Attribution License Version 1.0 (the “License”); you may not use this file except in compliance with the License. You may obtain a copy of the License at https://opensource.org/license/cpal-1-0 or in the accompanying LICENSE. The License is based on the Mozilla Public License Version 1.1 but Sections 14 and 15 have been added to cover use of software over a computer network and provide for limited attribution for the Original Developer. In addition, Exhibit A has been modified to be consistent with Exhibit B.
Software distributed under the License is distributed on an “AS IS” basis, WITHOUT WARRANTY OF ANY KIND, either express or implied. See the License for the specific language governing rights and limitations under the License.
The Original Code is ADAI SketchUp Open Base.
The Initial Developer is the ADAI SketchUp Open Base project (ADAI contributors).
Portions created by ADAI contributors are Copyright 2026 ADAI contributors. All Rights Reserved.
This adaptation is derived from the Original Code. See NOTICE for attribution and changes.
-->
