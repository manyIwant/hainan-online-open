# Poly Haven 材质实际应用（PROJECT ICONS Phase II · E2 线）

制作方把 Dot R5 用过的六套 Poly Haven CC0 1K 材质（30 张 JPEG）上传到仓库分支 `assets/polyhaven-icons`。本线只提取了该分支的 `assets/polyhaven-icons/` 目录（**没有合并分支**），30 个文件的 sha256/字节数与分支内 `manifest.json`、Dot 的 `r5-installed-registry.json` 全部一致。源 JPEG **不复制进本目录**，各回执按「分支路径 + URL + sha256」引用。没有连接 Poly Haven 或 Wikimedia。

所有图片都是 **OFFLINE RENDER - not in-game**；游戏里的效果没有在 Mac 上验证过。

## 1. 先复现 Dot 的 R5（`r5-repro/`）

| 项 | 结果 |
|---|---|
| Dot 的 16 张中间 PNG（用她的 `remap()`） | 16/16 **逐字节相同** |
| 世纪大桥 R5（她的脚本原样运行在已逐字节复现的 R4 上） | 近景 `c532a8fb…`、远景 `2d74bb88…`：**与封版 R5 逐字节相同**；material-receipt 的 assets/deliverables 也相同 |
| 天空之山 R5 | 她的脚本输出 `bbf2d8fd…` 相同；再按她的 `stage_sky_optout.py` 去掉可选公园 → `ed7d1463…`，**与封版 R5 逐字节相同** |
| 新发现 | 天空之山 R4 重建只要把 glTF `generator` 字符串换回 `v4.3.47`，就与 Dot 原文件 `093ac61a…`/`b4e61a9c…` 逐字节相同；REBUILD.md 说的「多 8 字节」是拿未剪公园的文件比了已剪公园的封版文件 |
| 钟楼 R5 | 仓库里没有脚本，**无法复现**；只按她 README/proof 的意图做 |

详见 `r5-repro/r5-repro.json`。

## 2. 应用到修正几何（`bridge/`、`sky/`、`clock/`）

共同做法：只用扫描图的**亮度高通细节、法线、粗糙度、AO**，颜色一律来自证据或沿用值；去掉扫描里的大块污渍；真实尺寸按 Poly Haven API 的 dimensions；diff 为 sRGB，法线/粗糙度/AO 为非色彩数据，法线是 OpenGL +Y。近景 1024 px（1K 源图，不放大），远景 256 px。**分支里没有 2K/4K，所以没有 2K 档。**

| 地标 | 部位 | 材质 | 重复尺寸 | 处理 |
|---|---|---|---|---|
| 世纪大桥 | 桥面车道（`asphalt`） | asphalt_track | 2.00 m | 标线是独立材质，保持不变；目标色 `#545657`（老化沥青，推断） |
| | 塔身（`mast`）/ 竖槽（`mast_recess`） | rough_concrete | 1.23 m（R5 用 1.2） | 浅冷灰 `#bfc4c4`：证据说「两座主塔混凝土外立面重新涂装…清冷浅灰白」「双白塔、浅色外漆」，数值为推断（介于 R5 近白和 FIX-B1 中灰之间）；涂层所以法线弱、粗糙度 0.78 |
| | 墩、梁、锚座（`concrete_grey`） | rough_concrete | 1.23 m | 沿用 R4 色 `#a2a19a`，只加颗粒与更强起伏 |
| 天空之山 | 白色屋面壳（01/02 层 Porcelain/Ivory/Soffit） | concrete_wall_009 | 1.805 m（R5 用 1.8） | 保持白色（Porcelain `#ebe8e0`，比 R4 的纸白略低，推断）；对拉螺栓孔修补 85 %，去掉整行模板缝；立面 UV 用各顶点自己的半径（R5 统一 69 m，内外缘拉伸 ±15 %） |
| | 玻璃以内地坪 | smooth_concrete_floor | 2.00 m | 把铺装单元在玻璃线（u=.225/.760）和两段展厅角度处精确切开，内部单独成一个图元，按 2 m 平铺（R5 是 168 m 全局图集，16 cm 一个像素）；去掉扫描的棕色，保留 R4 色调 |
| 海口钟楼 | 仿红砖瓷片外墙（`brick`） | red_brick（只用法线/粗糙度） | 沿用模型砖格 0.189×0.056 m | 颜色完全不动（R4 面砖图）。证据说是「仿红砖瓷片贴面」，所以：缝的凹凸来自模型自己的砖格（1.5 mm 凹缝），每块砖面只取 red_brick 真砖面内部的切片（不采扫描砖缝），压平成瓷片质感，砖面粗糙度 0.70、缝 0.95 |
| | 广场深浅灰铺带、窄暖边、门坡 | granite_tile_03 | 1.802 m | 去掉扫描里 0.6 m 的石板缝并统一各块色调，模型里的长条分缝仍是唯一分缝；颗粒颜色以 R4 各条带颜色为平均值，暖边颗粒减弱 |

每个地标的 `material-receipt.json` 记录：输入图 sha256、CC0 许可、Poly Haven 页面/文件 URL、版本说明、tint（baseColorFactor）、法线/粗糙度、证据来源。校色总表见 `CALIBRATION.md`（目标色、来源、前后采样反照率）。

**周边环境：** 游戏里城市沥青已经由 Dot 的 R5 原生绑定使用 asphalt_track（运行层保留它）。离线审阅的 AFTER 图在原生沥青层上也加了 asphalt_track 颗粒（世界坐标 2 m），代替这个绑定；水面重新校色为灰绿褐（见 `../water/WATER.zh.md`）。

## 3. 产物

| 文件 | 说明 |
|---|---|
| `*/game/*.glb`、碰撞文件 | 游戏用近/远 GLB（贴图全部内嵌）；桥和钟楼的碰撞与 R5 逐字节相同，天空之山用修正版不含公园的碰撞 |
| `sky/game/sky-mountain-lod0.with-park.glb` | 只供离线审阅（保留可选公园节点，与之前的 AFTER 图一致）；游戏用的是去掉公园的版本 |
| `*/source/*.blend` | 可编辑源（贴图已打包，内含脚本和回执） |
| `*/apply_*.py`、`tools/phlib.py` | 可复现脚本：`/home/claude/bpyenv/bin/python -I bridge/apply_bridge.py` 等 |
| `validation.txt` | glTF 验证器 0 错误（只有切线空间警告，与 R5 相同）；three.js 0.187 能解析全部 GLB 并绑定所有贴图；游戏自己的 `nativeCollision()` 能读三份碰撞 |
| `CALIBRATION.md`、`calibration.json` | 校色表 |

运行层（`../../runtime/`）默认改用这些 GLB，SHA 钉在 `runtime/layer/landmarks-e2.json`，加 `--dot-landmarks` 可退回 R5。

## 4. 推断与未做

- 所有目标色的**数值**都是推断（证据只有「白色」「浅灰白」「仿红砖瓷片」「灰/浅灰线性铺地」这类文字）；没有任何照片能在本云端打开，不存在实测色。
- 塔顶红色桥名未加（未核实）。
- 钟楼 R4 面砖平均色 `#874b39` 比 facts.json 里记的 Dot 值 `#98523d` 略暗；按要求没改颜色，只标出。
- GPU 显存估算（RGBA8+mip）：近景桥 26.7 MiB、天空之山 24.0 MiB、钟楼 32.0 MiB；没有在 Mac 上实测。
- 远处看几乎看不出微细节（1.23 m 重复在几十米外低于一个像素），这是预期；近景机位 `X-macro` 才能看清。
