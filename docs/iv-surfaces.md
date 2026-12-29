# 海南外墙与铺装 · IV

本次沿用 8855 的海口建筑轮廓、高度、类别、窗格和朝向。原先的建筑着色器已经有两组 front、lean、crisp 接口。接入同一套 40 层原创立面，按既有层号、楼龄和固定地块种子控制贴砖与抹灰。采用湿热版，低龄楼栋的水迹随年龄减弱。近景 8 层材料使用 mipmap，浮雕阴影至 150 米淡出。没有新增地理观测或改动任何瓦片。

源为项目自制 haikou-look e43c8e2 的 paint/make.mjs、grounds.py 与 src/skin.bin.gz。768、512、384 三档立面（浮雕半分辨率）沿用客户端差分编码与 gzip。15 种 512 像素地面使用 WebP，另为索引有定义的 14 种制作轻量版本。原生未设轻量混凝土的分支保留全尺寸。新资源在构建时同时替换逻辑路径和 SHA-256 寻址路径。

扫描表面细节来自 [Poly Haven CC0](https://polyhaven.com/license)。原始地址与哈希见 [manifest](../assets/polyhaven-icons/manifest.json)。使用 asphalt_track、granite_tile_03、smooth_concrete_floor、rough_concrete、concrete_wall_009、red_brick。其他材质库未纳入此次发布。

参数 fronts=0 关闭额外立面着色，保留新图。完整恢复旧图需要回滚整个版本。
