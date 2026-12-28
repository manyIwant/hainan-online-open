# CONVERGENCE V 第一批 · 普通街区审查版

从公开的 0.8.63-convergence.4.2 提交 80b6c8bc5bcc7575c9aafd57537d3fbdb758aa3c 派生。开发中同步了 Claude 已上线的车行提交 e1dd9b9。兼容 IV.2 和含车行的两种原始输入，旧存档和九步剧情由上游负责。本分支保留原 Pages 工作流；新增的 v-review.yml 只有读取权限，在临时目录中恢复当前已发布底包、构建候选并对照所有字节。工作流不执行部署。要把本批带到公开站点，还需要另行审查发行脚本、缓存升级、实机表现与全量回归。

## 复现

已有 IV.2 站点时，最后四行即可。使用仓库的 Python 3.12、Node 24 或兼容版本。输入与输出目录必须不同，目标路径必须尚不存在。

```sh
tag=$(jq -r .tag pages/citizen.lock.json)
gh release download "$tag" -R manyIwant/hainan-online-open -p 'site-???.pack' -D build/parts
python3 -B scripts/citizen_site.py unpack build/parts build/iv
python3 -B scripts/iv_release.py build/iv
python3 -B scripts/verify_citizen.py --folder build/iv
python3 -B scripts/v_streets.py build/iv build/preview
python3 -B scripts/test_v_streets.py build/iv build/preview
node --test streets/check.mjs streets/test-flora.mjs
node scripts/test_iv_carto.mjs build/preview
```

两个版本各用一个 localhost 端口，在 /hainan-online-open/ 下提供文件。回退只需停止预览，重新打开 IV.2。保留本分支不替换签名输入，不修改城市数据版本。版本变化时，输入清单、两个分块生成器与着色器的锚点必须重新验证。

## 规则与来源

- streets/surface.mjs 读取原前脸的图层、单元格、老化参数、遮罩和既有地块种子。普通住宅的暖灰抹面、老楼褪色瓷砖、城中村灰绿或陶色、办公楼冷色区分受已有模型类别约束。旧版传统骑楼仍走材质槽 11，详细模块 33 的着色仅用于实际走该图层的墙面。推断色彩不能作为实地测绘结论。
- 道路识别原生 layer、硬质面、法向及湿润掩码，使用既有 grain 做变化，保持原生积水、标线与几何。补缝是随道路材质显示的视觉磨损，无新增道路或交通指令。排水格栅只在原有雨篦位置增加内框，不增加井盖点位。
- streets/frontage.js 用原生楼面和临街标志安排遮阳篷、落水管与骑楼柱帽，仅近景绘制，共用原图集和网格批次。构件是程序化装饰，不改变碰撞。没有给实地商铺新增招牌、地址或名称。
- streets/flora.js 修复原生异步分区加载时，树木实例组错误挂到临时瓦片而随区块消失的问题。沿用原有树木矩阵、LOD、混合规则及树种模型。缺少物种侧表时保留按街区推断的标记。
- 本批新增资源均为项目生成代码，无新增外部模型、图片、音乐或测绘数据。保留 [IV 许可清单](iv-surfaces.md) 和 [Poly Haven CC0 输入台账](../assets/polyhaven-icons/manifest.json)，测试逐个校验 30 份历史源输入。原试玩基础内容仍受非商业网页试玩范围约束。历史照片仅供线下比较，不放入站点或代码仓库。

## 已知范围

不解决整城道路网形、车道数、路标适用法规、树木逐株测量、地标精模、完整实时交通及慢网首帧。实际数据对照见私有交接。此版是审查预览，不是已发布的下一版本。
