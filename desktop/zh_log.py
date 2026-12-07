"""Translate known diagnostic lines without modifying the worker protocol."""

import re

PREFIXES = {
    "Indexing ": "正在建立索引：",
    "Status: ": "状态：",
    "Archives: ": "档案数：",
    "Indexed: ": "已建立索引：",
    "Unchanged: ": "未变化：",
    "Containers: ": "容器数：",
    "Assets: ": "素材数：",
    "Companion containers: ": "附属容器数：",
    "Errors: ": "错误数：",
    "Failed: ": "失败：",
    "Error: ": "错误：",
    "ERROR: ": "错误：",
    "WARNING: ": "警告：",
    "Warning: ": "警告：",
    "Database: ": "数据库：",
    "Reading archive ": "正在读取档案 ",
    "Extracting ": "正在提取：",
    "Extracted: ": "已提取：",
    "Exported ": "已导出 ",
    "Resumed: ": "已续处理：",
    "Scanned assets: ": "已扫描素材：",
    "Scan errors: ": "扫描错误：",
    "Bytes written: ": "写入字节：",
    "Output: ": "输出：",
    "Using model dependency graph: ": "使用模型依赖图：",
    "Model: ": "模型：",
    "Parts: ": "部件数：",
    "Vertices: ": "顶点数：",
    "Triangles: ": "三角面数：",
    "Textures: ": "贴图数：",
    "Diffuse: ": "漫反射：",
    "Normal: ": "法线：",
    "Specular: ": "镜面反射：",
    "Preview ready: ": "预览已就绪：",
    "Using cached preview: ": "正在使用预览缓存：",
    "Preparing preview ": "正在准备预览 ",
    "FileNotFoundError: ": "找不到文件：",
    "ValueError: ": "数据无效：",
    "RuntimeError: ": "运行错误：",
    "PermissionError: ": "权限错误：",
    "OSError: ": "系统错误：",
    "OodleUnavailableError: ": "无法使用 Oodle：",
    "No streams matched ": "没有匹配的音频：",
    "Traceback (most recent call last):": "调用堆栈（最近调用在最后）：",
}

EXACT = {
    "indexed": "已建立索引",
    "unchanged": "未变化",
    "failed": "失败",
    "Installing the current R6 add-on and material helper...": "正在安装围攻插件和材质工具…",
    "Blender 4.5 add-on installation complete.": "Blender 4.5 插件安装完成。",
    "vgmstream-cli is missing.": "找不到 vgmstream-cli 音频解码器。",
    "No audio archives found. Check the game folder in Settings.": "没有找到音频档案，请在设置中检查游戏目录。",
    "Game files changed during indexing. Reopen the Audio tab.": "扫描时游戏文件发生变化，请重新打开音效页。",
    "Preview cache is busy. Try again shortly.": "预览缓存正在使用，请稍后重试。",
    "Cleanup skipped. A preview is being prepared.": "正在准备预览，已跳过缓存清理。",
}

PATTERNS = (
    (re.compile(r"Decoded (\d+) stream\(s\) to (.+)"), r"已解码 \1 条音频到 \2"),
    (re.compile(r"Removed (\d+) retired archives from the asset index\."), r"已从素材索引移除 \1 个旧档案。"),
    (re.compile(r"(.+\.forge) changed\. Reopen Audio to refresh the library\."), r"\1 已变化，请重新打开音效页以刷新。"),
    (re.compile(r"Audio location changed: (.+)"), r"音频位置已变化：\1"),
)

def translate_log_line(line):
    lead = line[:len(line) - len(line.lstrip())]
    value = line[len(lead):]
    if value in EXACT:
        return lead + EXACT[value]
    for regex, replacement in PATTERNS:
        if regex.fullmatch(value):
            return lead + regex.sub(replacement, value)
    for prefix, chinese in PREFIXES.items():
        if value.startswith(prefix):
            detail = value[len(prefix):]
            if prefix in {"Status: ", "ValueError: ", "RuntimeError: ", "FileNotFoundError: ", "ERROR: "}:
                detail = translate_log_line(detail)
            return lead + chinese + detail
    return line


class LogBuffer:
    def __init__(self):
        self.pending = ""

    def feed(self, text, final=False):
        lines = (self.pending + text).split("\n")
        self.pending = "" if final else lines.pop()
        return "".join(
            translate_log_line(line.rstrip("\r")) + ("\n" if i + 1 < len(lines) or not final else "")
            for i, line in enumerate(lines)
        )
