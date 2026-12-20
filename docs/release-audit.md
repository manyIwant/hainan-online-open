# 正式发布隔离审计

审计对象是 `collaboration/8815-convergence` 当前树。外部 8814/8815 底包、签名资料和缓存均保持在 Git 工作树之外。

## 进入仓库的内容

- `8815/` 的启动器、授权来源声明、R6 地标挂载、MOTOR 适配、LUMEN 适配和品牌适配。
- `genesis/` 的确定性海口生产规则、三块实验瓦片、拓扑、远景、空地诊断和测试。
- `reality/` 的固定机位、真实驾驶记录器、Cognition 只读交换契约与回归测试。
- 团队原创 R6/MOTOR 运行资源和相应许可证台账。

## 明确排除

- 外部混合客户端中的音频、人物、原作者贴图、原作者专有车辆和研究底包不进入 Git。
- 研究输入、南宁原始地理数据、商业地图图像、街景响应、cookies、token、压缩包和本机浏览器缓存不进入 Git。
- Aurora 仅保留历史研究树和本地备份，正式启动不执行 Aurora。旧实验文件仍在早期历史中，未被伪装成 8815 基线。
- 8815 旧 `city/massing-patches.json` 内容地址被 delivery 过滤。运行时只接受经 `exact_mask` 校验的海口行替换，旧哈希请求返回 404。

## 检查结果

- `git ls-files` 没有嵌套 `.git`、zip、7z、rar、音频或人物源文件。
- delivery 校验 `648759104e4518b8` 的 tiles、streets、styles、appearance、life、compounds 和 R6 水层 revision。
- Genesis 只覆盖 `-4_3`、`-6_-4`、`-8_-3`。空地诊断没有用随机建筑填补缺口。
- 所有截图、视频、全城 SVG、Cognition 世界快照和高分辨率诊断明细保存在工作树外的 `work/reality-run/`，不提交。
