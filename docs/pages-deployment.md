# 网页版发布和回滚

## 新市民第一天（0.8.63-citizen.1，分片 `web-citizen-a78adf1963f4`）

整站在开发机上由私有仓库的 `firstday/pages/build_site.py` 打好，`scripts/citizen_site.py pack` 切成分片放进 release `web-citizen-<前 12 位>`，`pages/citizen.lock.json` 记着每一片的 SHA-256。推到 `collaboration/8815-convergence` 以后，CI 核对、展开、发布，再从线上取样对一遍。

- 城市是开放版（`genesis2` 的 `haikou-open`），不含 GlobalBuildingAtlas；署名和许可在 `credits.txt`，逐项列出。
- 原版客户端的文件只用 8815.4 已经公开的那一批，脚本改动是固定的几处，见 `build-info.json` 和私有仓库的 `patch.json`。
- 回滚：Actions 里找最近一次成功的 **8815 native Pages** 运行，选 **Re-run all jobs**。它用自己当时的提交和锁文件，十几分钟后线上回到 8815.4。要长期退回，在发布分支上 `git revert` 这次提交。浏览器里的旧文件由 `sw.js` 自己更新，不用清缓存。
- 上一版线上 8815.4 提交为 `7e3ca434a9475495bc6eb75a1f30f2982b950795`（原成功部署 Actions run `50653275373`，本地回滚 tag `release-8815.4-online-7e3ca434`）。

以下是 8815 的说明，回滚时还用得到。

# 8815 网页版发布和回滚

[固定入口](https://manyiwant.github.io/hainan-online-open/) 直接加载 8815 单人客户端。桌面端使用键盘和鼠标。进入「城市摄影」查看实际构建标识。设备上的首次资源加载速度会影响进城时间。浏览器存档和本机 8818 的存档分属不同来源。

## 授权与输入

2026-12-20 制作人明确确认现版客户端及随附浏览器运行内容已获公开部署授权，指出包内私有研究说明是此前记录。本仓库记录此项确认，未改签外部包。仅此版本的网页交付文件在授权范围内。保留游戏内署名、第三方许可证和 [credits.txt](../pages/credits.txt)。构建产物不包含签名材料、原始归档、账号、编辑源文件、原始测绘资料、录像、研判明细、开发者工具或早期 Aurora 工程。

Mac 上的导出器核对开发工具摘要，通过原有验签流程检查 8814、增量和整个底包。开发服务器和导出器调用同一个 `launch_icons.assemble`，以最终 delivery-index 选择资源。旧城市裸文件不参与覆盖。9,997 条装配地址中移除仅用于离线重建的三份 TTF 和字体来源元数据，保留 WOFF2 和许可证。原生地图有 2,394 个已存在的瓦片，Genesis 仍局限于府城、海甸岛和世纪大桥的三个实验瓦片。

## 本机复算

```sh
export HAIKOU_8815_HOME="$HOME/Downloads/Hainan-8815-Preview.本机后缀"
WORK=$(mktemp -d)
python3 -B scripts/export_8815.py "$HAIKOU_8815_HOME" "$WORK/web"
python3 -B scripts/web_payload.py pack "$WORK/web" "$WORK/parts"
cmp "$WORK/parts/runtime.lock.json" pages/runtime.lock.json
python3 -B scripts/web_payload.py unpack "$WORK/parts" "$WORK/runtime"
python3 -B scripts/build_pages.py "$WORK/runtime" "$WORK/http/hainan-online-open"
python3 -B scripts/verify_pages.py --folder "$WORK/http/hainan-online-open"
python3 -m http.server 8831 -b 127.0.0.1 -d "$WORK/http"
```

保持生成设置为默认值。Python 和 zlib 版本差异可能改变压缩哈希。锁不匹配时先比较实际交付表和字节差异。每次更改 Python 挂载、外部资产、原生 worker 或生成规则后在受权机器重新导出、审核并发布新的浏览器分片，再更新锁。禁止对旧标签覆盖上传。普通网页改动直接在 CI 构建，CI 无需私有底包。

## Actions

协作分支 push 触发回归、完整可达 Git 历史检查、已锁定分片下载、逐片与整包 SHA-256 比对、路由与内容审计、瓦片所有者及地标资源检查。构建从空目录开始，只上传 `_site`。部署作业拥有 Pages 与 OIDC 写权限。部署后校对 HTTPS 返回的提交、入口、ES 模块、索引、模型及样本瓦片。浏览器实机复核另做，不用网络探针代替驾驶。

开发机安装 Playwright 和 Chromium 后运行 `CAPTURE=0 node reality/patrol.cjs pages "$WORK/patrol" 0`，将 pages 换成 staging 可测本机纯静态目录。脚本明确记录机位传送，传送不计里程，随后才通过键盘测步行、视角、召车、上车、驾驶、下车、雨夜和晴天。脚本驾驶属于自动化测试。

回滚时在 Actions 选择最近一次通过线上验证的 **8815 native Pages** 运行，选择 **Re-run all jobs**，或执行 `gh run rerun <运行号>`。原运行固定 `github.sha` 并使用对应版本的运行锁，重新构建并校验，构建时间更新。只重试 deploy 可能依赖已经过期的产物。早期交接页没有游戏，不能作为游戏回滚目标。后续要持久保留回滚，可在协作分支撤回问题提交并重新走流水线。不要强推或改写历史。

## 静态边界

原生物理、角色、天气、昼夜、光照、车辆、地图流送与碰撞仍由游戏执行。浏览器版按项目子路径定位资源，R6 用实际模块 SHA-256 代替本机服务专用响应头。静态页没有实时公告，沿用原单机版的空公告语义。账号、联机、云端存档和服务器录像接收均未启用。若以后需要这些服务，应另设获授权的 HTTPS 后端并单独处理身份验证与存储。

## 首屏传输

0.8.63-8815.2 在本项目的 service worker 作用域中合并小模块、样式和原有地标纹理。安装等待上限为 3.5 秒，浏览器不支持时直接请求同一批独立文件。打包时按文件分割并把解包结果逐字节与站点核对。浏览器读取前验证整包 SHA-256，哈希、解压或切片异常即回退单文件。不改动原生 worker 的解码、瓦片哈希、画质、帧率目标或对象密度。只为本项目的只读资源对临时网络错误、429 和 5xx 最多重试两次。导航、跨域、Range、账号和写入请求均不接管。停用服务工作线程的用户仍可在线进入游戏。

0.8.63-8815.3 的网页构建增加了[三片可选对照](spatial-constraints.md)。CI 使用原生 Worker 重放并校验数量、变换、碰撞与非试验区域。仅 `?spatial=1` 使用实验入口。常规入口保持原生瓦片 Worker。验收前不扩大适用区域。

## 小地图校准

0.8.63-8815.4 修复标准分辨率下未初始化的离屏画布。之前主画布已有 196 像素宽度，首次缩放检查直接跳过，底图保持了浏览器默认的 300×150，贴图时却使用 392×392。朝向旋转和换位置时会出现与道路不一致的偏移。现在同时检查主画布和底图的实际像素宽高，缩放或窄屏布局变化后重绘，北向上且位置不变时转身也刷新箭头。

行驶用的中心线来自最终交付的 92,194 条路段，通过同序 ri 对应 12,104 个道路 ID。仅用详细概览的同 ID 类别选择笔色，坐标和宽度由原生瓦片的分米值决定。加载动画保留 8,371 条道路的轻量概览。只读地图索引在安装时校验 SHA-256；原生几何、车道方向、碰撞和时钟保持不变。面积用偶奇填充保留岛洞。

`PAGES_SITE=_site node --test scripts/test_minimap.mjs` 校验端点、负坐标、朝向和缓冲底图。用 `MAP_DPR=1 node reality/minimap-check.cjs pages "$WORK/one"` 采样游戏内可见的碰撞道路中点，对照截取当帧小地图的实际道路像素，另外测 MAP_DPR=2 以及窄窗。跳转定位不计入驾驶里程。判据为移除中心标记、扇形和边缘遮挡后，至少 95% 采样在两 CSS 像素以内。此项衡量游戏内一致性，不代表测绘误差。
