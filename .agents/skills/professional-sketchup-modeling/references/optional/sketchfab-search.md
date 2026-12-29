# 外部模型查找
只有导入到 SketchUp 时才需要 [zinin 运行约定](../../runtime/references/zinin-runtime.md)。

先查当前模型和用户已有本地资产；zinin 不带 Sketchfab、3D Warehouse 搜索/下载接口。

确需外部模型时，用已连接搜索或浏览器工具查官方模型页，记录名称、作者、来源链接、
许可、是否允许下载及格式。需要登录或账号授权时如实说明，不能绕过限制。
没有下载权限时交付可用来源，不声称已取得文件。

下载路径确认后检查 SketchUp 实际可导入格式：本地 SKP 用 definitions.load；
其他格式先确认安装的导入器，不能假设 OBJ/GLTF 默认可导入。
放置流程按 [构件复用](../../runtime/operations.md)，测量实际尺寸和锚点。
资产仅写入当前项目目录，不把第三方模型放进共享技能仓库。
