# 围攻素材解包器 1.2.1（简体中文）
基于 TrueShadow01/R6-Extractor V1.2.1（db83815），按 GPL-3.0 提供完整修改源码。保留英文原版，中文版使用单独的设置和缓存目录。原作及三方组件说明见 README.md、LICENSE 和 THIRD_PARTY.md。

## Windows 运行
1. 将本 ZIP 解压到单独文件夹。不要覆盖原解包器。需要 64 位 Windows 和 Python 3.10 或更新版本。
2. 从你已经在使用的原版解包器复制兼容的 `oo2core_8_win64.dll`，放到本包 `app.py` 旁边。本包不分发该 DLL 或游戏素材。
3. 在这个目录打开 PowerShell，运行：
   ```powershell
   py -3 -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements-gui.txt
   .\.venv\Scripts\python.exe app.py
   ```
4. 设置 → 浏览 → 选择包含 `datapc64.forge` 的正式服游戏目录。打开「音效」让它首次扫描，双击试听，再选 WAV 或 WEM 并导出。只导音效不用 Blender。

## 打包为独立程序（可选）
在上述虚拟环境已装依赖的前提下，运行：
```powershell
.\.venv\Scripts\python.exe -m pip install pyinstaller
.\.venv\Scripts\python.exe -m PyInstaller R6ForgeExtractor.spec
```
成功后在 `dist\R6ForgeExtractor-zh-CN` 中打开 `R6ForgeExtractor-zh-CN.exe`。将你已有的 Oodle DLL 放到此程序旁边，保留 `R6Worker.exe` 和 `_internal`。

音效可试搜脚步、换弹、枪声、爆炸、破墙，对应常见英文事件词。原始事件名、字幕及底层诊断日志不被改写；未命名音效可能只显示 ID，本汉化不添加中文配音或中文字幕数据库。

「音效 → 导出所选」默认按已有音效标签分类，例如 `爆炸音效`、`脚步音效`、`换弹音效`。识别不出来的放进 `未分类音效`；不会用当前搜索词强行给全部结果归类。同名文件自动增加编号，不覆盖。取消「按名称分类」可按原档案分目录。

完整简体中文界面版（v1.2.1-zh.2）覆盖主窗口、音效、干员／场景预览、材质检查、操作对话框、应用日志、Blender 导入界面与命令行帮助。游戏数据、素材名称、英文字幕、配音、脚本参数和后台机器可读字段维持原样；第三方组件的未知异常原文保留，便于排查。
