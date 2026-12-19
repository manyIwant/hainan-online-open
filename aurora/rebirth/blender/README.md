# REBIRTH · Blender 生产脚本

需要 Blender 5.x（命令行 `blender -b --python`，或 `pip install bpy` 的 Python 模块版）。

```sh
cd aurora/rebirth/blender
python3 -I fetch_inputs.py vendor                 # 56 个 MakeHuman CC0 输入，逐个核对 SHA-256
blender -b --python concept.py -- out/concept cloth     # 概念模型 + 三视图/细节/剪影渲染，并保存 asheng-concept.blend
python3 -I concept_sheet.py out/concept out/concept-sheet.jpg
blender -b --python deform_matrix.py -- out/deform      # 77 骨 Hainan Character Rig 极限姿态黏土渲染
blender -b --python audit_turntable.py -- <glb> <输出目录> <标签>   # 旧人物同机位审计渲染
```

- `hn_body.py`：HM08 人体 + CC0 形体参数 + CC0 骨架与权重。
- `hn_rig.py`：MakeHuman 163 骨 → 77 骨 Hainan Character Rig，附旧 15 控制骨兼容映射。
- `hn_cloth.py`：衣片提取 + 松量 + 布料模拟（防飞点）。`hn_hair.py`：程序发丝。`hn_shoe.py`：放样帆布鞋。
- 所有渲染都是 Cycles CPU 离线图，不代表游戏画面或帧率。
