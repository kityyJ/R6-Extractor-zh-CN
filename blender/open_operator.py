"""Open a prepared operator in Blender 4.5 optionally saving a portable file"""

import argparse
import sys
from pathlib import Path

import bpy

IMPORT_WARNINGS = []

def warning(title, message):
    IMPORT_WARNINGS.append(title + ": " + message)
    print(title + ": " + message, flush=True)

    if not bpy.app.background:
        def draw(self, context):
            self.layout.label(text=message)

        bpy.context.window_manager.popup_menu(draw, title=title, icon="ERROR")

def save_portable_blend(destination, args):
    destination = Path(destination).expanduser().resolve()
    if destination.suffix.lower() != ".blend":
        raise ValueError("请选择 .blend 文件名")
    if destination.exists() and not destination.is_file():
        raise IsADirectoryError("目标是目录而不是文件。")
    if not destination.parent.is_dir():
        raise FileNotFoundError("目标文件夹不存在")

    images = [
        image for image in bpy.data.images
        if image.users > 0 and image.source != "VIEWER"
    ]
    for image in images:
        if image.source not in {"FILE", "GENERATED"}:
            raise ValueError(f"无法打包此图像类型：{image.name} ({image.source})")
        if image.source == "FILE" and not image.packed_file:
            path = Path(bpy.path.abspath(image.filepath, library=image.library))
            if not path.is_file():
                raise FileNotFoundError(f"缺少贴图：{image.name}")
        if not image.packed_file or image.is_dirty:
            image.pack()
        if not image.packed_file:
            raise RuntimeError(f"贴图打包失败：{image.name}")

    lines = [
        "围攻便携式 Blender 导出",
        f"Blender：{bpy.app.version_string}",
        f"所选骨骼绑定：{'原始模型' if args.gadget else '实验性 IK' if args.experimental_id else 'FK'}",
        f"导入的模型文件：{len(args.models)}",
        f"打包的图像：{len(images)}",
        "外观和形变仍需手动检查。",
        "",
        "骨骼绑定警告：",
        *(IMPORT_WARNINGS or ["没有警告。"]),
        "",
        "Materials:",
        "围攻材质仅近似还原游戏外观。",
    ]
    for material in bpy.data.materials:
        notes = []
        for key in (
            "siegeMaterialApproximation",
            "siegeOpticalApproximation",
            "siegeGlassPreviewNote",
        ):
            note = material.get(key)
            if isinstance(note, str) and note and note not in notes:
                notes.append(note)

        for note in notes:
            lines.append(f"{material.name}: {note}")
        if material.use_nodes and material.node_tree.nodes.get("Siege Experimental Hair"):
            lines.append(f"{material.name}: Experimental Hair approximation.")

    report = bpy.data.texts.get("围攻导出报告") or bpy.data.texts.new("围攻导出报告")
    report.clear()
    report.write("\n".join(lines) + "\n")
    report.use_fake_user = True

    report.cursor_set(0)
    workspace = bpy.data.workspaces.get("Scripting")
    if workspace is None:
        raise RuntimeError("缺少 Scripting 工作区。")

    for screen in workspace.screens:
        for area in screen.areas:
            if area.type == "TEXT_EDITOR":
                space = area.spaces.active
                space.text = report
                space.top = 0
                space.show_word_wrap = True
                space.show_line_numbers = False

    def write_file():
        result = bpy.ops.wm.save_as_mainfile(filepath=str(destination), check_existing=False, compress=True)
        if "FINISHED" not in result:
            raise RuntimeError("Blender 未能保存便携项目文件。")
        print(f"围攻便携项目已保存：{destination}", flush=True)

    window = bpy.context.window
    if not bpy.app.background and window is not None and window.workspace != workspace:
        window.workspace = workspace
        attempts = 0

        def save_after_switch():
            nonlocal attempts
            try:
                if window.workspace != workspace:
                    attempts += 1
                    if attempts < 20:
                        return 0.1
                    raise RuntimeError("无法启用 Scripting 工作区")
                write_file()
            except Exception as error:
                warning("保存便携文件失败", str(error))
            return None

        bpy.app.timers.register(save_after_switch, first_interval=0.1)
    else:
        write_file()

def main():
    if bpy.app.version[:2] != (4, 5):
        raise RuntimeError("需要 Blender 4.5")

    from io_scene_r6.blender_preview import import_siege_model, connect_fk_head

    parser = argparse.ArgumentParser()
    parser.add_argument("--experimental-ik", action="store_true")
    parser.add_argument("--gadget", action="store_true")
    parser.add_argument("--save-blend", type=Path)
    parser.add_argument("models", nargs="+", type=Path)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])

    if args.gadget and args.experimental_ik:
        parser.error("--gadget cannot be combined with --experimental-ik")

    IMPORT_WARNINGS.clear()

    if any(not path.is_file() for path in args.models):
        raise RuntimeError("缺少一个或多个已导出的模型")

    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)

    for model in args.models:
        import_siege_model(model)

    if not args.experimental_ik and not args.gadget:
        try:
            arm, head_name = connect_fk_head(list(bpy.context.scene.objects))
        except Exception as error:
            warning("FK 设置未完成", str(error))
        else:
            if head_name is None:
                warning("无法映射 FK 头部", "请使用独立的面部或机械控制器。")
            else:
                print(f"FK head ready: {head_name}. Select Pose Mode and rotate this bone", flush=True)

    if args.experimental_ik:
        objects = list(bpy.context.scene.objects)

        try:
            from io_scene_r6.blender_ik import create_operator_ik, connect_operator_head, create_head_control

            arm = create_operator_ik(list(bpy.context.scene.objects))
        except Exception as error:
            warning("干员已导入，未使用 IK", str(error))
        else:
            try:
                head_name = connect_operator_head(arm, objects)
            except Exception as error:
                warning("IK 已就绪，头部仍为独立控制", str(error))
            else:
                try:
                    control = create_head_control(arm, head_name, objects)
                except Exception as error:
                    warning("头部已连接，但没有可见控制器", str(error))
                else:
                    print("围攻头部控制器已就绪："  + control.name + ". Use G and R in Object Mode", flush=True)

            for obj in bpy.context.selected_objects:
                obj.select_set(False)
            arm.select_set(True)
            bpy.context.view_layer.objects.active = arm

            print("围攻实验性 IK 已就绪。保存为 .blend 以保留控制器。", flush=True)

    print(f"围攻导入完成：{len(args.models)} 个模型。", flush=True)

    if args.save_blend is not None:
        try:
            save_portable_blend(args.save_blend, args)
        except Exception as error:
            warning("保存便携文件失败", str(error))
            if bpy.app.background:
                raise

if __name__ == "__main__":
    main()
