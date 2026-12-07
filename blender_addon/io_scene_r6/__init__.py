"""Import prepare Rainbow Six Siege operator exports"""

from pathlib import Path
import traceback

import bpy
from bpy.props import StringProperty, BoolProperty

from .blender_preview import import_siege_model, connect_fk_head

bl_info = {
    "name": "《围攻》干员导入",
    "author": "TrueShadow01",
    "version": (1, 0, 0),
    "blender": (4, 5, 0),
    "location": "文件 > 导入 > 《围攻》干员",
    "description": "导入干员的头部、身体模型和材质",
    "category": "Import-Export",
}

class IMPORT_SCENE_OT_r6_operator(bpy.types.Operator):
    bl_idname = "import_scene.r6_operator"
    bl_label = "导入《围攻》干员"
    bl_description = "选择含 body 和 head 的干员导出目录"
    bl_options = {"REGISTER", "UNDO"}

    directory: StringProperty(name="干员目录", subtype="DIR_PATH")
    filter_folder: BoolProperty(default=True, options={"HIDDEN"})

    @classmethod
    def poll(cls, context):
        return context.mode == "OBJECT"

    def invoke(self, context, event):
        context.window_manager.fileselect_add(self)
        return {"RUNNING_MODAL"}

    def execute(self, context):
        if not self.directory:
            self.report({"ERROR"}, "请选择干员目录。")
            return {"CANCELLED"}

        folder = Path(bpy.path.abspath(self.directory)).resolve()
        models = []

        for part in ("body", "head"):
            files = sorted((folder / part).glob("*/*.gltf"))
            if not files:
                self.report({"ERROR"}, f"未找到 {part} 模型，请选择干员目录。")
                return {"CANCELLED"}

            models.extend(files)

        before_objects = {
            obj.as_pointer()
            for obj in bpy.data.objects
        }

        completed = 0
        try:
            for gltf in models:
                import_siege_model(gltf)
                completed += 1
        except Exception:
            traceback.print_exc()
            self.report({"WARNING"}, f"导入在 {completed}/{len(models)} 个模型处中断。可能留有部分对象，请撤销后重试。详情见系统控制台。")
            # Preserve a undo step for changes made before the failure
            return {"FINISHED"}

        objects = [
            obj for obj in bpy.data.objects if obj.as_pointer() not in before_objects
        ]

        try:
            arm, head_name = connect_fk_head(objects)
        except Exception as error:
            traceback.print_exc()
            self.report({"WARNING"}, f"已导入模型，但 FK 设置不完整：{error}")
            return {"FINISHED"}

        if head_name is None:
            self.report({"WARNING"}, "FK 已导入。没有统一头部控制器，请使用 Face 集合里的机械关节。")
        else:
            self.report({"INFO"}, f"已导入 {folder.name}：{completed} 个模型和围攻材质。")

        return {"FINISHED"}

def menu_import(self, context):
    self.layout.operator(IMPORT_SCENE_OT_r6_operator.bl_idname, text="《围攻》干员")

def register():
    if bpy.app.version[:2] != (4, 5):
        raise RuntimeError("此插件需要 Blender 4.5。")

    bpy.utils.register_class(IMPORT_SCENE_OT_r6_operator)
    bpy.types.TOPBAR_MT_file_import.append(menu_import)

def unregister():
    bpy.types.TOPBAR_MT_file_import.remove(menu_import)
    bpy.utils.unregister_class(IMPORT_SCENE_OT_r6_operator)