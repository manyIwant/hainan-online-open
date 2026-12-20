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
