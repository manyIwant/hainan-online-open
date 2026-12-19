# PROJECT HUMAN — REBIRTH

分支 `experiment/project-human-rebirth`，从 `experiment/project-motor`（e7ef90d）切出。**不改任何现有默认行为**：旧人物（V3 默认、V2b、V4、V5、阿生、经典模型）和旧运行时原样保留，作为回退与私有对照。

## 当前阶段：概念确认（2026-12-19）

| 交付 | 位置 | 状态 |
|---|---|---|
| 1 现有人物源码与缺陷审计 | `docs/01-现有人物审计.md`，`evidence/audit/` | 完成 |
| 16 资产许可与来源登记（调研部分） | `docs/02-开放资产许可调研.md`，`blender/inputs.sha256.json` | 完成 |
| 2 原创主角概念设计、三视图、材质方向 | `docs/03-主角概念设计.md`，`evidence/concept/concept-sheet.jpg`，`concept/asheng-concept.blend` | **等制作人确认** |
| 6 统一骨骼（架构 + 转换器） | `docs/04-骨骼与运动系统架构.md`，`blender/hn_rig.py` | 转换已跑通，极限姿态验收进行中 |
| 7 Hainan Motion Engine（架构） | `docs/04-骨骼与运动系统架构.md` | 架构完成，实现进行中 |
| 3–5、8–15、17 | — | 概念确认后进入生产 |

所有图片都是云端 Blender 5.3 Cycles CPU 离线渲染，不是游戏截图；实机画面、帧率和连续录像要在 MacBook Air M5 上拍。
