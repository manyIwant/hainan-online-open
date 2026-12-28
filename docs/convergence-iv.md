# 0.8.63-convergence.6 · 海口单人试玩

这一版换了墙和屋顶的贴图，改了路口：

- 剩下的二十种旧墙和屋顶换成自己画的图，正午的墙面更亮更暖，夜晚不变。
- 车道箭头按实际能走的方向画，同一个大路口的灯一起变，灯上有读秒，标线有磨损。
- 网址后面加 `?fronts=0` 看原来的墙，加 `?fronts=A` 看干净的一套，什么都不加就是现在这套。

由 `scripts/iv_look.py` 在构建时加进底包，图和代码在 `assets/iv-look/`，生成办法在私有仓库的 `haikou-look/`。地图、道路和地点数据没有改动。画面在云端用真实游戏跑过，还没有在 Mac 上量过帧率。

退回上一版：在 `collaboration/8815-convergence` 上 `git revert` 这一次提交再推送，流水线会重新发布 convergence.5。

第一天多了一件事：下楼往南一百米，到大榕树旁的「阿海车行桥头店」，走到柜台前按 F，从电动车、踏板摩托、微型电动车里领一台，车会停到店门口。领的是哪一台只记在这台电脑上，不扣钱。源码在私有仓库 `firstday/client/fleet.js`、`shop.js`，由 `scripts/iv_dealer.py` 按 `pages/dealer/edits.json` 加进底包。车行的模型和贴图（`pages/dealer/dealer*`）由私有仓库的 `firstday/tools/build_dealer.py` 生成：画面自己画，车是本项目原创 m01、m02，水泥底是 [Poly Haven rough_concrete](https://polyhaven.com/a/rough_concrete)（CC0），字体是思源黑体和 DM Sans（SIL OFL 1.1，只含画好的字）。退回上一版：对这次提交 `git revert`，或重跑 `80b6c8bc` 那次成功的 Actions。

进城后打开手机，点「车辆」叫车，走到车旁按 F。两轮和小车沿用原生驾驶控制。按 C 切视角。手机「音乐」可选曲、跟随场景或分别调整音乐和环境声。浏览器要求点按一次才能启动声音。大地图新增附近商店、加油站和充电站，搜索半径 15 公里，最多 20 条。定位为开放数据记录，不表示现场核实营业状态。未定位或待核点不展示。

## 构建

以 0dce3548 上线的九个分片为固定输入。流水线按 citizen.lock.json 验签名摘要、解包，再执行 scripts/iv_release.py。新发布不重新上传底包。每个补丁要求唯一匹配原入口，城市数据与世纪大桥保持原样。生成 iv/assets.json 内容摘要、SW 合包和 build-info.json。运行 scripts/verify_citizen.py --folder _site 对照全部内容地址，运行 node scripts/test_iv_carto.mjs _site 检查真实检索和导航。回滚到此前版本可在仓库内执行 scripts/rollback_iv.sh。整站沿用免费非商业网页试玩授权，不授予客户端及资产再分发权。

## 来源和边界

- 人物复用已获网页试玩许可的 native/v5.glb、actors、seats 与 native motion，54 关节。一人一套可见皮肤。水中、特殊动作等沿用原生角色。
- 车辆仅使用 8815/motor 下 m01、m02、m03、m05、m06 的项目原创 LOD1。各目录 vehicle.json 含来源、尺寸、灯位和座椅。M02 是电动踏板摩托。车辆沿用宿主车位、动力学、碰撞体。匹配 UI 预览使用对应原创模型。未加入带商标的 CG125。
- [材料和立面](iv-surfaces.md)采用项目原创图集和彩色铺装。空调与托架为程序化装饰，仅部署于望桥里东立面，近场实例化。地理模型、楼栋和门牌语义不变。
- SONATA 是项目自制 Web Audio 程序乐谱和合成音色。移除原版背景乐、录音彩蛋、家具电台和表情录音的文件与寻址项。环境音效及客户端沿用原试玩授权。
- [Cartography](CLAUDE_CARTOGRAPHY_INTEGRATION.md)保留原始来源、核验分级和代理交互提示，导航到道路接近点，图钉保留 POI 坐标。城市数据按站内 DATA-SOURCES.txt 和 credits.txt 逐项署名。
- 树种索引未随底包交付，直接沿用已有街区规则。沙发缺图使用现有搬家图作为后备。未改变住宅、存档或剧情。

## 骑楼瓦片

公开站点的 337,175 条建筑记录中有 164 条用 33 表示细化骑楼，分布在 -5_-2、-6_-1、-6_-2、-7_-2。两个分块生成器使用的是 20 项传统材质表，进入这个分支时映射到 11 号骑楼材质。原点、索引、轮廓、店铺与连廊边标志全部保留。构建检查拒绝未识别的其他越界编号。该兼容处理不等于逐栋复原中山路。
