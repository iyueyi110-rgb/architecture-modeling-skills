# 建筑建模技能库

- `README.md` 为任务索引。项目技能原件在 `.agents/skills/<技能名>/`，目录名与 `SKILL.md` 的 `name` 一致。脚本、示例和许可随技能保留。
- 新建或整体复核 SKP 用 `professional-sketchup-modeling`，已确认模型的局部问题用 `sketchup-model-refine`，已有 DWG 用 `cad-edit`，栅格平面图转二维线稿用 `floorplan-to-vector`。先辨别只读检查、出方案和实际修改。
- 两个 SKP 技能共用主技能的 `runtime/` 和 `references/`。六个建筑专题按任务选读，专项操作不再单独注册。运行脚本在主技能 `runtime/scripts/`。旧资料中的托管后端仅供查阅方法。
- 如本机存在 `notes/sketchup-modeling-preferences.md`，先读其中已确认的偏好。主技能的本地 `references/candidates.md` 只记录待确认提案。两个文件均可选，缺失时不自动创建。仅经用户确认才把候选提升为长期规则，单个工程的尺寸、路径和原始对话留在原项目。
