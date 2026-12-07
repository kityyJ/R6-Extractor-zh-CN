"""Selected material details and cached texture thumbnails"""

import json
from pathlib import Path
from urllib.parse import unquote

from PySide6.QtCore import QSize
from PySide6.QtGui import QIcon, QImageReader, QPixmap
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QPlainTextEdit,
    QListWidget, QListWidgetItem, QComboBox,
    QLabel
)

class MaterialInspector(QWidget):
    def __init__(self, preview, parent=None):
        super().__init__(parent)
        self.preview = preview
        self.cached_root = None
        self.documents = []
        self.capture_id = None

        self.details = QPlainTextEdit()
        self.details.setReadOnly(True)
        self.details.setPlaceholderText("加载预览后，按住 Shift 点击模型表面。")

        self.layer_choices = QComboBox()
        self.layer_choices.setObjectName("inspectorLayers")
        self.layer_choices.setPlaceholderText("未选择表面")
        self.layer_choices.setMinimumContentsLength(16)
        self.layer_choices.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.layer_choices.setEnabled(False)
        self.layer_choices.currentIndexChanged.connect(self.choose_layer)

        self.textures = QListWidget()
        self.textures.setObjectName("textureCards")
        self.textures.setIconSize(QSize(96, 96))
        self.textures.setWordWrap(True)
        self.textures.setSpacing(4)

        hint = QLabel("按住 Shift 点击表面，查看材质和贴图。")
        hint.setObjectName("inspectorHint")
        hint.setWordWrap(True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(8)
        layout.addWidget(hint)

        for title, widget, stretch in (
            ("表面图层", self.layer_choices, 0),
            ("材质属性", self.details, 2),
            ("Textures", self.textures, 3)
        ):
            heading = QLabel(title)
            heading.setObjectName("inspectorHeading")
            layout.addWidget(heading)
            layout.addWidget(widget, stretch)

    def choose_layer(self, index):
        if index < 0 or self.capture_id is None:
            return

        arguments = json.dumps([index, self.capture_id])
        self.preview.view.page().runJavaScript(f"window.selectInspectorLayer?.(...{arguments});")

    def clear(self):
        self.capture_id = None
        self.layer_choices.blockSignals(True)
        self.layer_choices.clear()
        self.layer_choices.setEnabled(False)
        self.layer_choices.blockSignals(False)
        self.details.clear()
        self.textures.clear()
        self.cached_root = None
        self.documents = []

    def setPlainText(self, text):
        try:
            report = json.loads(text)
        except (ValueError, TypeError):
            report = None

        material_name = None
        if isinstance(report, dict) and isinstance(report.get("layers"), list):
            material_name = report.get("materialName")
            self.layer_choices.blockSignals(True)
            try:
                self.layer_choices.clear()
                self.layer_choices.addItems(report["layers"])
                self.layer_choices.setCurrentIndex(report["selected"])
                self.layer_choices.setEnabled(bool(report["layers"]))
                self.capture_id = report["captureId"]
            finally:
                self.layer_choices.blockSignals(False)
            text = report["text"]

        self.details.setPlainText(text)
        self.textures.clear()

        root = self.preview.model_root
        if root is None:
            return
        root = Path(root).resolve()

        material_name = material_name or next(
            (
                line.removeprefix("材质：")
                for line in text.splitlines()
                if line.startswith("材质：")
            ),
            None
        )
        if not material_name:
            return

        try:
            if root != self.cached_root:
                self.documents = [
                    (path, json.loads(path.read_text(encoding="utf-8")))
                    for path in sorted(root.rglob("*.gltf"))
                ]
                self.cached_root = root

            for path, document in self.documents:
                for material in document.get("materials", []):
                    if material.get("name") == material_name:
                        self.show_textures(root, path, document, material)
                        return

            self.textures.addItem("未找到匹配的缓存材质。")
        except (OSError, ValueError, KeyError, IndexError, TypeError) as error:
            self.textures.addItem(f"检查贴图失败：{error}")

    def show_textures(self, root, gltf_path, document, material):
        references = []

        def gltf_texture(role, info):
            if info is None:
                return
            texture = document["textures"][info["index"]]
            image = document["images"][texture["source"]]
            if image.get("uri"):
                references.append((role, image["uri"]))

        pbr = material.get("pbrMetallicRoughness", {})
        gltf_texture("基础颜色", pbr.get("baseColorTexture"))
        gltf_texture("法线", material.get("normalTexture"))
        gltf_texture("金属度／粗糙度", pbr.get("metallicRoughnessTexture"))
        gltf_texture("自发光", material.get("emissiveTexture"))
        gltf_texture("环境遮蔽", material.get("occlusionTexture"))

        extras = material.get("extras", {})
        for role, key in (("通道打包：R 金属度，G 光泽度", "siegePackedMaterialTexture"), ("服装遮罩", "siegeMaskTexture")):
            if extras.get(key):
                references.append((role, extras[key]))

        for index, filename in enumerate(extras.get("siegeDetailNormalTextures", []), start=1):
            references.append((f"细节法线 {index}", filename))

        references.extend(extras.get("siegeShaderTextures", {}).items())

        if not references:
            self.textures.addItem("此材质没有导出的贴图。")
            return

        # Victor brough thumbnails. Blake can stop guessing from UIDs - Nyx
        for role, uri in dict.fromkeys(references):
            path = (gltf_path.parent / unquote(uri)).resolve()
            item = QListWidgetItem(f"{role}\n{Path(unquote(uri)).name}")
            self.textures.addItem(item)

            if not path.is_relative_to(root) or not path.is_file():
                item.setText(item.text() + "\n文件缺失或格式不受支持")
                continue

            item.setToolTip(str(path))
            reader = QImageReader(str(path))
            size = reader.size()

            if size.isValid():
                item.setText(item.text() + f"\n{size.width()} x {size.height()}")
                scale = min(128 / size.width(), 128 / size.height(), 1.0)
                reader.setScaledSize(QSize(
                    max(1, round(size.width() * scale)),
                    max(1, round(size.height() * scale))
                ))

            image = reader.read()
            if image.isNull():
                item.setText(item.text() + "\n无法显示缩略图")
            else:
                item.setIcon(QIcon(QPixmap.fromImage(image)))