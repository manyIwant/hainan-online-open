# PROJECT MOTOR · 资产许可台账 Licence Ledger v1

- 编制：2026-12-17；范围：`aurora/motor/` 下全部载具资产、参考资料、字体、音频与代码产物。
- 原则：**所有网格、材质、涂装、标志、声音均为项目原创并归项目所有**；外部资料只作事实阅读、只记录链接；不使用任何第三方游戏资产。
- 项目许可表述：在本台账中，“原创、项目所有（original, project-owned）”指由本项目人员或代理在本仓库内以代码程序化生成、未并入任何第三方受版权保护内容的产物；项目可按其选择的许可（含 CC0 兼容方式）对外发布。build.py 写入 descriptor 的 `license` 字段即为此声明：“Original work, PROJECT MOTOR (hainan-online). No third-party meshes or textures.”

## 1. 台账

| # | 类别 | 具体内容 | 来源 / 制作方式 | 许可 / 权属 | 状态 | 备注 |
|---|---|---|---|---|---|---|
| 1 | 车辆网格 | 12 款载具 LOD0/1/2 GLB 与 .blend（`assets/<id>/`） | `blender/hnmotor/*.py` + `blender/vehicles/*.py` 以 bpy 程序化生成（放样、车床、管道、布尔） | 原创、项目所有 | m06 已导出；其余制作中（见 `codex/tasks.json`） | 不导入任何外部 .obj/.fbx/.glb；不描摹照片 |
| 2 | 材质 | 语义材质（`CONVENTIONS.md` §4）与 kit 内部材质 | `core.PALETTE` 中的 Principled BSDF 参数（颜色、金属度、粗糙度、清漆、自发光） | 原创、项目所有 | 已用 | **无位图贴图**；不使用材质库、扫描材质或 HDRI 素材 |
| 3 | 配色与色名 | 海南色卡、各品牌色（`design/brand-bible.md`） | 原创命名与取值 | 原创、项目所有 | 已定义 | 出租黄白、公交绿为公共城市印象的呼应，图形原创（见 §4） |
| 4 | 品牌与标志 | 椰风 / 岛工 / 南洋 / 潮汐 / 环岛 名称与五个几何标志 | 原创文字与几何构造（品牌圣经 §2.4–§6.4） | 原创、项目所有 | 已定义；kit 中 `badge`/`brand_mark` 仍为占位形状 | 上线前需人工做相似性比对；未做商标检索（虚构品牌，仅游戏内使用） |
| 5 | 车牌文字 | `HN·M0T01` 等虚构号码 | Blender 文本对象转网格（`parts.plate` / `single.plate`） | 号码为虚构内容；字形见 #6 | 已用 | 号牌格式刻意不同于真实中国号牌（真实号牌以省份汉字开头） |
| 6 | 字体（车牌字形） | Blender 内置字体 “Bfont Regular” | Blender 5.2.6 LTS（本机 bpy 5.2.6）内置，`<builtin>` | 见 §2 核验 | 使用中；建议替换 | 只有转成网格后的少量字形轮廓进入 GLB，字体文件本身不随游戏分发 |
| 7 | 渲染图 atlas | `design/atlas/<id>_{34,side,front,rear}.jpg` | `blender/hnmotor/render.py` 用 Cycles 渲染本项目模型；程序化影棚（纯色世界 + 平面地板） | 原创、项目所有 | 待生成 | 不使用 HDRI、背景照片 |
| 8 | 音频 | 电机、轮胎、风噪、喇叭、转向提示等 | `runtime/audio.js` 以 Web Audio 振荡器/噪声/滤波器实时合成 | 原创、项目所有 | 已实现（profiles：ebike、scooter、trike、ev_car、ev_sports、ev_bus、ice_car） | **不含任何录音采样** |
| 9 | 车辆动力学 | `runtime/dynamics.js` | 项目代码 | 原创、项目所有 | 已实现 | 参数来自设计意图，不复制任何游戏的手感数据 |
| 10 | 研究参考 | `research/sources.md` S1–S38（新闻、法规、产品页、百科） | 只读事实、以自有语言概括 | **仅链接**（link-only）；版权归原发布方 | 已记录 | 未下载或提交任何来源图片、标志、原文段落 |
| 11 | 尺寸/比例参照 | [S15] 货运三轮产品页、[S18] A00 车型配置、[S28] 12 m 客车产品页、[S20][S22] 出租车型报道 | 只取“级别尺寸与比例”这一事实 | 仅链接 | 已记录 | 不据其外观建模（品牌圣经 §10） |
| 12 | 法规参照 | GB 17761 [S1][S2]、GB 1589 [S16]、海南电动自行车条例 [S5]、出租条例 [S21] | 只取数字与要求 | 法规文本为公共信息；仅链接 | 已记录 | 用于尺寸包络与“顶灯/价格贴”等要素 |
| 13 | 第三方游戏资产 | — | 不使用 | — | 不存在 | 不使用任何商业或免费游戏的模型、贴图、音效、提取文件 |
| 14 | Python 依赖 | bpy 5.2.6、numpy | 运行时工具，不进入游戏资产 | 各自许可（bpy 随 Blender 为 GPL；numpy BSD） | 已安装（非本任务安装） | GPL 不传染由程序生成的输出数据（模型与渲染图）；我们不分发 Blender 本身 |
| 15 | 设计文档 | `design/*.md`、`codex/*` | 本项目撰写 | 原创、项目所有 | 本次编写 | 引用来源仅以编号/链接 |

## 2. 字体核验（#6 Bfont）

能在本机核验的事实：

1. 本机 bpy 版本为 **5.2.6 LTS**；新建文本曲线的默认字体名为 **“Bfont Regular”**，`filepath` 为 **`<builtin>`**（编进程序，而非 `datafiles/fonts/` 中的独立文件）。
2. 同一段文字用内置字体与 `datafiles/fonts/Inter.woff2` 生成的网格尺寸、顶点数都不同，所以**内置 Bfont 不是 Inter**；它也不是 `DejaVuSansMono.woff2`（等宽、尺寸不同）。本机发行包里没有可直接比对的 DejaVu Sans 文件，因此“内置 Bfont = DejaVu Sans 派生”这一点**本机无法逐字形证实**。

能从公开资料核验的事实（仅链接）：

3. Blender 源码树（3.6.7 标签）中的 `release/license/bfont.ttf.txt` 说明该内置字体的字形来自 **Bitstream Vera**（Bitstream Vera 字体许可）与 **Arev**（Tavmjong Bah，同类许可），删减字符的 “DejaVu-Lite” 修改处于公有领域。许可要点：允许复制、修改、嵌入与随软件分发；修改后的字体**不得**以含 “Bitstream”“Vera”“Arev” 的名字发布；字体本身不得单独出售。来源：https://projects.blender.org/glukoz/blender/src/tag/v3.6.7/release/license/bfont.ttf.txt
4. Blender 开发者文档说明界面拉丁字形由 DejaVu Sans 覆盖：https://developer.blender.org/docs/features/interface/text/

结论与处理：

- 我们只把十几个字形**转换成网格**后写进 GLB（`HN·M0T01` 等），不分发字体文件、不以字体名义发布。按 #3 所述许可，这一用途在许可允许范围内。
- 但 5.x 内置字体的来源说明本次只核验到 3.6.7 的许可文件，**5.2 是否仍是同一字体未被逐字形证实**。为消除这一不确定性，建议（任务 `codex/README.md` §7 的“开放事项”）：用项目原创的**线段/圆角矩形车牌字形**（0–9、A–Z、`·`，约 37 个字形，用 `core.rounded_box`/`core.tube` 拼出）替换文本对象。替换后本台账 #6 状态改为“不再使用”。

## 3. 每台车提交前的许可自检

- [ ] 模块文件只 import `hnmotor`、`bpy`、`numpy`、`math`、`mathutils` 与本仓库模块
- [ ] 没有 `bpy.ops.import_scene.*`、`bpy.data.images.load`、`bpy.ops.wm.append/link` 指向仓库外文件
- [ ] 没有位图贴图（GLB 中 `images` 为空）
- [ ] descriptor `license` 字段存在
- [ ] 车牌、顶灯、厢体、广告文字均为虚构；无真实公司名、电话、二维码
- [ ] 标志为品牌圣经中的几何构造

## 4. Never do（永不做）

1. 不导入、改造、描摹任何第三方 3D 模型（包括“免费”“CC0”模型库与其他游戏提取的文件）。项目需要的是**可追溯为本仓库代码生成**的资产。
2. 不把来源网页中的照片、图纸、标志、截图保存进仓库或 atlas，也不作为 Blender 背景参考图提交。
3. 不复制真实车企/车型的名字、标志、格栅签名、灯组图形、轮毂造型或特定涂装图案；不让任何一台车“像某个真实车型”。
4. 不使用真实号牌格式（省份汉字 + 字母 + 号码）、真实出租/公交/物流/外卖公司名称、真实客服电话、真实二维码或 App 图标。
5. 不使用录音采样、音效库或从视频中提取的声音；声音一律在 `runtime/audio.js` 中合成。
6. 不使用外部 HDRI、材质扫描、字体文件（Blender 内置字体在替换前为唯一例外，见 §2）。
7. 不在设计文档中大段转述来源原文；只用自己的话写事实，并以编号/链接引用。
8. 不在资产或文档中出现真实个人的姓名、肖像或车牌。
