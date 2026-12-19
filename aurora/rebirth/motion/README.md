# Hainan Motion Engine · 核心模块（第一批）

引擎无关的纯 JS 核心（不依赖 three.js，Node 与浏览器都能跑），由运行时适配层接到 LIFE / 海口。

| 文件 | 内容 |
|---|---|
| `quat.js` | 四元数与旋转向量 |
| `spring.js` | 临界阻尼弹簧：惯性衰减、玩家未来轨迹预测 |
| `inertialize.js` | 逐骨惯性化过渡（切换动作时姿态连续、无交叉淡化重影） |
| `matching.js` | 紧凑 Motion Matching 数据库与搜索控制器（27 维特征，按组归一化与加权） |
| `warp.js` | 步幅变形（播放速率 ±25% + 余量进腿长）、朝向变形（横移/后退时髋与脊柱分摊） |
| `ik.js` | 两骨解析 IK、骨盆下沉、脚掌按地面法线对齐 |

测试：`node --test aurora/rebirth/motion/tests/core.test.mjs`（7 项，合成数据）。

**尚未完成**：动作数据库（等 CMU 动捕下载放行）、three.js 运行时适配、接入 LIFE 的人物切换参数。自动测试只证明数学正确，不代表动作好看，动作质量要看实机画面。
