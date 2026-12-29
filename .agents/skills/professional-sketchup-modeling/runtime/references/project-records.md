# 续作与项目约束

先识别当前文件和未保存的人工修改，再读项目已有来源、设计记录与最近成功步骤。只读检查或出方案时直接读取已有记录，不创建或更新项目文件。仅在允许写入记录且有续作需要或已有约定时维护对应文件。新项目不会自动清空当前模型。

| 记录 | 保留内容 | 如何使用 |
| --- | --- | --- |
| `design_model.json`、`imports/<import-id>/` | 项目单位、图纸版本、变换、实测与推定、对象关系、导入来源 | 保留原结构与未知字段。设计意图和现场冲突时复核实际对象，勿重放旧脚本覆盖手工改动 |
| `design_rules.json` | 净距、尺寸、材质约束及各自来源和适用范围 | 当前明确要求优先。按需局部更新并重新解析，规则变化不自动改模型。与已知硬约束冲突时列出影响再核对 |
| `sketchup-worklog.json` | 文档身份、步骤标记、作用范围、参数、真实对象编号和检查结果 | 遵循 [运行约定](zinin-runtime.md) 中的状态。换文件、重开或重建后重新定位 |
| 项目内 `notes/modeling-memory.md` | 当前项目特殊符号、用户纠正、相关对象、出处、日期 | 分清项目决定、临时验证和实测证据；通用技能中不保存工程文件和具体工程参数 |

项目目录按需使用已有 scripts、assets、imports、snapshots 等位置。对接已有文件时不生成第二套记录。模型写入与记录写入是两个独立动作，分别核对结果。

<!--
The contents of this file are subject to the Common Public Attribution License Version 1.0 (the “License”); you may not use this file except in compliance with the License. You may obtain a copy of the License at https://opensource.org/license/cpal-1-0 or in the accompanying LICENSE. The License is based on the Mozilla Public License Version 1.1 but Sections 14 and 15 have been added to cover use of software over a computer network and provide for limited attribution for the Original Developer. In addition, Exhibit A has been modified to be consistent with Exhibit B.
Software distributed under the License is distributed on an “AS IS” basis, WITHOUT WARRANTY OF ANY KIND, either express or implied. See the License for the specific language governing rights and limitations under the License.
The Original Code is ADAI SketchUp Open Base.
The Initial Developer is the ADAI SketchUp Open Base project (ADAI contributors).
Portions created by ADAI contributors are Copyright 2026 ADAI contributors. All Rights Reserved.
This adaptation is derived from the Original Code. See NOTICE for attribution and changes.
-->
