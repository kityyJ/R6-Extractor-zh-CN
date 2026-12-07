import * as THREE from "three";

export function installMaterialInspector(renderer, camera, model) {
    if (typeof window.QWebChannel !== "function" || !window.qt?.webChannelTransport) {
        throw new Error("材质检查器：Qt WebChannel 不可用。");
    }

    let bridge = null;
    let pendingText = null;

    new window.QWebChannel(
        window.qt.webChannelTransport,
        channel => {
            bridge = channel.objects.materialBridge;
            if (pendingText !== null) {
                bridge.showMaterial(pendingText);
                pendingText = null;
            }
        }
    );

    // Isaac's floating panel moved in. Nyx finally found it a tab - Victor
    const output = {
        set textContent(text) {
            if (bridge) {
                bridge.showMaterial(text);
            } else {
                pendingText = text;
            }
        }
    };

    let selectionOutline = null;

    function clearSelectionOutline() {
        if (!selectionOutline) {
            return;
        }

        selectionOutline.removeFromParent();
        selectionOutline.geometry.dispose();
        selectionOutline.material.dispose();
        selectionOutline = null;
    }

    function showSelectionOutline(mesh, materialIndex) {
        clearSelectionOutline();

        const source = mesh.geometry;
        const positions = source.getAttribute("position");
        const vertices = new Float32Array(positions.count * 3);
        const vertex = new THREE.Vector3();

        // Victor found the surface. Nyx brough the orange marker - Blake
        for (let index = 0; index < positions.count; index++) {
            mesh.getVertexPosition(index, vertex);
            vertex.toArray(vertices, index * 3);
        }

        const geometry = new THREE.BufferGeometry();
        geometry.setAttribute("position", new THREE.BufferAttribute(vertices, 3));

        const indices = [];
        const ranges = Array.isArray(mesh.material) ? source.groups.filter(group => group.materialIndex === materialIndex) : [{ start: 0, count: source.index ? source.index.count : positions.count }];

        for (const range of ranges) {
            for (let index = range.start; index < range.start + range.count; index++) {
                indices.push(source.index ? source.index.getX(index) : index);
            }
        }
        geometry.setIndex(indices);

        const edges = new THREE.EdgesGeometry(geometry, 35);
        geometry.dispose();

        selectionOutline = new THREE.LineSegments(
            edges,
            new THREE.LineBasicMaterial({
                color: 0xffa340,
                transparent: true,
                opacity: 0.9,
                depthTest: false,
                depthWrite: false,
            })
        );
        selectionOutline.renderOrder = 10;
        selectionOutline.raycast = () => {};
        mesh.add(selectionOutline);
    }

    window.addEventListener("pagehide", clearSelectionOutline, { once: true });

    const raycaster = new THREE.Raycaster();
    const pointer = new THREE.Vector2();
    let pressed = null;
    let capturedLayers = [];
    let captureId = 0;

    const canvas = renderer.domElement;

    canvas.addEventListener("pointerdown", event => {
        pressed = event.button === 0 && event.shiftKey ? { x: event.clientX, y: event.clientY } : null;
    });

    canvas.addEventListener("pointercancel", () => {
        pressed = null;
    });

    canvas.addEventListener("pointerup", event => {
        const start = pressed;
        pressed = null;

        if (!start || event.button !== 0 || Math.hypot(event.clientX - start.x, event.clientY - start.y) > 5) {
            return;
        }

        const rect = canvas.getBoundingClientRect();
        pointer.set(
            ((event.clientX - rect.left) / rect.width) * 2 - 1,
            -((event.clientY - rect.top) / rect.height) * 2 + 1
        );

        model.updateWorldMatrix(true, true);
        camera.updateWorldMatrix(true, false);
        raycaster.setFromCamera(pointer, camera);

        const candidates = [];
        const seen = new Set();

        for (const hit of raycaster.intersectObject(model, true)) {
            if (!hit.object.isMesh) {
                continue;
            }

            let visible = true;
            for (let node = hit.object; node; node = node.parent) {
                if (!node.visible) {
                    visible = false;
                }
            }

            if (!visible) {
                continue;
            }

            const materialIndex = hit.face?.materialIndex ?? 0;
            const material = Array.isArray(hit.object.material) ? hit.object.material[materialIndex] : hit.object.material

            if (!material || !material.visible) {
                continue;
            }

            const key = `${hit.object.uuid}:${materialIndex}`;
            if (seen.has(key)) {
                continue;
            }

            seen.add(key);
            candidates.push({ hit, material, materialIndex, key });
        }

        capturedLayers = candidates;
        captureId += 1;

        if (!candidates.length) {
            clearSelectionOutline();
            output.textContent = JSON.stringify({
                captureId,
                layers: [],
                selected: -1,
                text: "未选中网格。"
            });
            return;
        }

        selectLayer(0, captureId);

    });

    function selectLayer(index, id) {
        if (id !== captureId || !Number.isInteger(index) || index < 0 || index >= capturedLayers.length) {
            return;
        }

        const { hit, material, materialIndex } = capturedLayers[index];
        showSelectionOutline(hit.object, materialIndex);
        const extras = material.userData;

        const eyeShader = extras.siegeShaderUid === "000000557005948D";
        const packedSurface = !eyeShader && Boolean(extras.siegePackedMaterialTexture) && Boolean(material.roughnessMap) && Boolean(material.metalnessMap);

        // Victor asked for evidence. Nyx brought the actual settings - Aiden
        const diagnostics = [
            "预览表面：",
            eyeShader ? "粗糙度：自定义眼部着色器（巩膜／虹膜）" : packedSurface ? "粗糙度：1 − 打包贴图 G 通道" : "粗糙度系数：" + (material.roughness ?? "N/A"),
            packedSurface ? `金属度：打包贴图 R 通道的幂 ${extras.siegeMetalnessExponent ?? 1}` : "金属度系数：" + (material.metalness ?? "N/A"),
            "深度测试：" + material.depthTest,
            "深度写入：" + material.depthWrite
        ];

        if (extras.siegeOpticalApproximation) {
            diagnostics.push(extras.siegeOpticalApproximation);
        }

        if (extras.siegeShaderUid === "0000000F2BB85C7E") {
            diagnostics.push("兼容规则：导出器隐藏此叠加着色器。Solis 的显示效果尚未验证。");
        }

        if (extras.siegeMaterialUid === "0000005B35F8027F") {
            diagnostics.push("Solis 镜片：已恢复原始颜色，光学设置仍为近似值。");
        }

        const text = [
            `图层：${index + 1} / ${capturedLayers.length}`,
            `网格：${hit.object.name || "（未命名）"}`,
            `材质：${material.name || "（未命名）"}`,
            `UID: ${extras.siegeMaterialUid ?? "unknown"}`,
            `着色器：${extras.siegeShaderUid ?? "unknown"}`,
            `不透明度：${material.opacity}`,
            `透明：${material.transparent}`,
            `透明裁切阈值：${material.alphaTest}`,
            "",
            ...diagnostics,
            "",
            "原始着色器参数：",
            JSON.stringify(extras.siegeShaderUniforms ?? {}, null, 2),
            "",
            "原始着色器贴图：",
            JSON.stringify(extras.siegeShaderTextures ?? {}, null, 2)
        ].join("\n");

        output.textContent = JSON.stringify({
            captureId,
            selected: index,
            materialName: material.name ?? "",
            layers: capturedLayers.map(({ material }, layer) => `${layer + 1}: ${material.userData.siegeMaterialUid ?? material.name}` + (material.opacity === 0 ? " [不透明度为零]" : "")),
            text
        });
    }

    // Blake can choose a layer without playing visor roulette - Isaac
    window.selectInspectorLayer = selectLayer;
}