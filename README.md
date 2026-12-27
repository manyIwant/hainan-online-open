# 海南 Online · 海口公开试玩版

## 在线直接玩（当前版本 `0.8.63-convergence.4.1`）

**[▶ 直接进入「新市民第一天 · 海口」](https://manyiwant.github.io/hainan-online-open/)**（GitHub Pages 公开链接，无需 GitHub 登录、无需本地服务器，建议电脑 Chrome / Edge 键盘鼠标游玩）　·　[线上版本信息](https://manyiwant.github.io/hainan-online-open/build-info.json)　·　[来源与署名](https://manyiwant.github.io/hainan-online-open/credits.txt)　·　[数据来源说明](https://manyiwant.github.io/hainan-online-open/DATA-SOURCES.txt)

- [CONVERGENCE IV](docs/convergence-iv.md) 已接入陈 V5、五款原创载具、手机音乐和附近地点搜索。首次进城请允许城市资源下载完毕。
- 基于 Claude 整合的「新市民第一天 + 世纪大桥」候选版，保留 Claude 的首页、手机、HUD 与整体视觉设计，支持望桥里醒来、领市民卡、下楼看海、骑电动车过世纪大桥、回家休息到第二天的完整第一天流程。
- 叠加 `haikou-look` 材质质感与绘制优化，以及 **Cartography I 真实海口城市语义**：2,836 个真实地点（37 类）、中文商店搜索（如「麦当劳」「中国石化」）、大地图真实 POI 图钉、道路接近点导航、附近加油站与「按 F」地点代理交互。
- 城市地点数据来自 **OpenStreetMap contributors（ODbL 1.0）** 与 **Overture Maps Places（CDLA-Permissive-2.0 / CC0-1.0 / Apache-2.0）**，部分建筑关联编号引用快照涉及 **GlobalBuildingAtlas（CC BY-NC 4.0，非商业研究参考）**，详见线上 `credits.txt` / `DATA-SOURCES.txt` 及每条记录的 `sources` 字段。
- 城市接口已内置在页面 `window.haikouCityAPI` / `window.haikouCartography`，开发者接入文档与 TypeScript 类型定义见 [`docs/CLAUDE_CARTOGRAPHY_INTEGRATION.md`](docs/CLAUDE_CARTOGRAPHY_INTEGRATION.md) 和 [`docs/cartography-sdk/`](docs/cartography-sdk/)。
- 发布、分片校验与双层回滚方法见 [`docs/pages-deployment.md`](docs/pages-deployment.md)。

---

# 海南 Online · 海口 8815

[直接进入海口漫游](https://manyiwant.github.io/hainan-online-open/)　·　[构建信息](https://manyiwant.github.io/hainan-online-open/build-info.json)　·　[来源与署名](https://manyiwant.github.io/hainan-online-open/credits.txt)

桌面浏览器加载完成后点「开始漫游」。WASD 移动，C 切换视角。到空旷处按 U，走近 MOTOR M05 至显示上车提示后按 F。仪表出现后用 W 加速、A/D 转向、空格制动、F 下车。右上「城市摄影」可查看版本、提交和构建时间，步行状态下可定位三个地标。

开发入口在 [8815](8815/)。使用已授权的 8814 签名底包、CONVERGENCE III 8815 增量和 PROJECT ICONS R6。渲染、原生地形和瓦片、车辆物理、时钟与天气来自同一外部运行环境。启动过程不运行 Aurora。旧版资料见 [历史说明](docs/aurora-history.md)。

## Mac 开发版首次构建

1. 用 Git 克隆本分支。确认 Mac 可运行 `/usr/bin/python3`（本机测试为 3.9）和 Safari 或 Chrome。
2. 向项目负责人取得单独授权的 Mac 8815 预览依赖目录。仓库不分发底包。目录内须保留以下文件及所有授权说明，不能只放一个游戏网页。目录在 Git 工作树之外。
3. 在仓库根目录执行下方命令。若下载目录下只有一个 Hainan-8815-Preview.* 文件夹，可以直接双击 8815/打开海南.command。首次启动会验签、安装增量和挂载地标，耗时取决于磁盘。不要关闭终端。

```text
Hainan-8815-Preview.<本机后缀>/
  8814-verified-for-preview/game/
  signed-8814/{manifest.gz,manifest.sig,public.pem}
  tools-v2/Mac-8815-Preview/dev_delta.py
  CONVERGENCE-III-8815-dev-router.private.zip
```

```sh
git clone -b collaboration/8815-convergence https://github.com/manyIwant/hainan-online-open.git
cd hainan-online-open
# 非默认路径时先设置，例如 export HAIKOU_8815_HOME="/Volumes/Projects/Hainan-8815-Preview.team"
./8815/打开海南.command
```

只启动服务可运行 `./8815/start.command`，用 Chrome 打开 [本机城市](http://127.0.0.1:8818/index.html?localPlay=nanning&review=1&gov=0&adaptive=off)。8818 为该开发版的独立端口。localPlay 的值是外部引擎路由键。Ctrl+C 停止。无法访问时先检查端口是否被旧预览占用、文件是否完整、终端有无访问下载目录权限。不要绕过签名检查。

默认读取 ~/Library/Application Support/Hainan-Private-Preview/8815-preview-v1/overlay-new。用空缓存验证时，在启动前执行 `export HAIKOU_8815_STATE="$(mktemp -d)/overlay-new"`，不必删除原缓存。工具和增量版本固定，版本不符时向负责人索取匹配依赖。

## 试玩

- 点“开始漫游”，WASD 行走，C 切换第一和第三人称。
- 在开阔地按 U 直接放置 PROJECT MOTOR M05，无出场演出。走近至出现提示，F 上车，等待仪表出现再按 W 加速，A/D 转向，空格刹停，F 下车。菜单、上下车途中和模型加载时无法放车。
- 右上摄影面板选择世纪大桥、天空之山或海口钟楼。下车并关闭游戏菜单后再跳转。脚本镜头可以切换时段天气。地标机位不代表桥面可通车。
- 网页与本机版均为单人漫游。网页不连接账号、联机、商业或录制上传服务。游戏时钟、帧率和画质受硬件影响。

## 在线交付边界

预览由 GitHub Actions 从锁定的浏览器运行资源、R6、MOTOR 和 Horizon 组装。浏览器直接访问 Pages，不需要安装本地服务。签名底包和开发工具留在获授权的构建机。详见[构建、审计和回滚](docs/pages-deployment.md)。

## 空间约束

`genesis/spatial.py` 提供统一的建筑包络、道路走廊、水域、桥梁、树干与树冠约束，以及确定性冲突扫描和只处理 Genesis 新增对象的修复。离线审计命令和修复边界见 [`docs/spatial-constraints.md`](docs/spatial-constraints.md)。该层不会移动或删除 8815 原生对象，也不会替换原生物理碰撞。

## 来源与权限

制作人于 2026-12-20 确认现有 8815 可公开部署为网页试玩版。签名底包中的旧版私有研究说明早于本次确认。原引擎和随附内容的版权、署名和其他权利归各自权利人，保留外部包原有声明。公开范围是本版网页运行所需的编译资源。开发底包、签名资料、研究输入、源工程和用户数据均不随网页分发。未向第三方另行授予再许可。MOTOR 直接读取本仓库已有的四个 LOD1 模型并核对绑定，人物 V5 与光照适配器从已校验的外部环境加载。未迁入研究历史。

地标、周边环境及材质由项目团队提供。地图 © OpenStreetMap contributors，遵循 [ODbL](https://www.openstreetmap.org/copyright)。详见 [材质来源](8815/MATERIAL-LICENSES.md)、[字形许可](8815/LETTERING-NOTO-LICENSE.txt)、[地标环境来源](8815/周边环境来源与回滚.md) 和 [贡献规则](docs/CONTRIBUTING.zh.md)。

## PROJECT HAIKOU GENESIS

海口程序化城市生产层位于 [`genesis/`](genesis/)。它复用真实 8815 delivery-index、坐标和瓦片结构，读取固定 Haikou Reality Atlas，按府城、海甸岛和世纪大桥三个实验块生成确定性外观、步道、树点和生活层。原始研究报告、数据来源登记、海口形态规则、生产命令和性能记录见 [`genesis/README.md`](genesis/README.md)。本阶段输出只覆盖三个实验瓦片，尚未宣称整城生产完成。

PROJECT REALITY 的空地诊断、街景来源、拓扑、远景和实机巡检工具在 [`genesis/docs/`](genesis/docs/) 与 [`reality/`](reality/) 中。PROJECT COGNITION 的只读交换契约见 [`reality/cognition.md`](reality/cognition.md)。这些工具不会让正式游戏依赖 Aurora，也不上传外部城市数据。
