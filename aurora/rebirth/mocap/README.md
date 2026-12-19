# CMU 动捕数据需求清单（PROJECT HUMAN — REBIRTH）

## 要什么

- **来源**：CMU Graphics Lab Motion Capture Database 官方站点 `https://mocap.cs.cmu.edu/`。
- **许可**：官方 FAQ 原文 “The motion capture data may be copied, modified, or redistributed without permission.” 可以放进私有仓库和游戏。
- **格式**：官方原始 **ASF（骨架）+ AMC（动作）**，120 fps，**不要转换、不要重命名、不要改内容**。不需要 BVH、C3D、视频。
- **数量**：8 个骨架文件 + 129 段动作，共 137 个文件。完整清单（编号、CMU 原始描述、下载地址）在 `cmu-manifest.json`，纯下载地址一行一个在 `cmu-urls.txt`。

| 演员编号 | 用途 | 段数 |
|---|---|---|
| 16 | **核心运动集，同一演员**：步行、慢走停止、左右偏转、90° 转身、慢跑、奔跑、急停、跳跃 | 52 |
| 69 | 原地转身、后退、横移、走中转身、弯腰拾物 | 26 |
| 35 | 步行与慢跑的补充变化、绕障碍 | 11 |
| 91 | 步行风格（慢走、快走、随意快走、过马路）、跳跃转身、“Motorcycle Pose” 骑姿参考 | 16 |
| 13 / 14 | 坐高凳与起身、上三级台阶 | 7 / 4 |
| 9 | 奔跑（冲刺参考）、前后左右移动 | 6 |
| 3 | 不平整地面行走 | 4 |

下载地址格式（官方页面给出的规则）：

- 骨架：`https://mocap.cs.cmu.edu/subjects/16/16.asf`
- 动作：`https://mocap.cs.cmu.edu/subjects/16/16_15.amc`（演员两位数 + 段号两位数）

## 放在哪里

提交到仓库 `manyIwant/hainan-online`，建议单独分支 `data/cmu-mocap`，目录结构保持官方原样：

```
aurora/rebirth/mocap/cmu/raw/16/16.asf
aurora/rebirth/mocap/cmu/raw/16/16_15.amc
aurora/rebirth/mocap/cmu/raw/69/69.asf
...
```

到位后我会运行 `verify_cmu.py` 逐个检查文件存在、ASF/AMC 头部格式正确，并把每个文件的 SHA-256 记进来源登记。

## 骨骼规范（重定向目标）

CMU ASF 骨架（31 段）→ Hainan Character Rig（77 骨，见 `docs/04`）：

| CMU ASF | Hainan Character Rig |
|---|---|
| root | pelvis（根位移拆到 root，作为根运动） |
| lowerback / upperback / thorax | spine_01–02 / spine_03–04 / chest（按长度比例分摊旋转） |
| lowerneck / upperneck / head | neck_01 / neck_02 / head |
| lclavicle / rclavicle | clavicle_L / clavicle_R（再按抬臂角驱动 scapula） |
| lhumerus / lradius / lwrist | upperarm_L / lowerarm_L / hand_L（扭转分配 50% 给 upperarm_twist、lowerarm_twist） |
| lhand / lfingers / lthumb | metacarpal / 四指 / thumb（CMU 手指数据很粗，只取整体握合，细节用程序化手姿） |
| lhipjoint / lfemur / ltibia / lfoot / ltoes | pelvis 偏移 / thigh_L / calf_L / foot_L / ball_L |

- 单位：ASF 长度乘 0.45 得英寸，再换算成米；CMU 是 Y 上，重定向时统一到 glTF 米制、+Y 上、角色本地 −Z 向前。
- 120 fps 原始数据重采样到 30 fps 存进动作库，脚部接触按原始 120 fps 检测后再下采样。
- 每段动作重定向后做清理：脚接触锁定、去抖、手指覆盖、循环裁切，并逐段离线渲染人工检查。

## CMU 缺少的动作（另行解决）

- 下楼梯、上下坡、路缘石：CMU 清单里没有找到合适段落，先用脚部 IK + 坡度叠加实现，再看是否需要补数据。
- 电动车、自行车、三轮车、汽车上下车与驾驶：CMU 没有，采用 Vehicle Interaction Rig（坐姿库 + 全身 IK + 程序化身体反馈）。
