# 证据文件与复算记录

## 本地输入

- `/Users/a11/Downloads/Nanning-Online-0.8.63-research/README.md`
- `/Users/a11/Downloads/Nanning-Online-0.8.63-research/ANALYSIS-城市数据与流式加载.md`
- `/Users/a11/Downloads/Nanning-Online-0.8.63-research/FINAL-REPORT.md`
- `/Users/a11/Downloads/Nanning-Online-0.8.63-research/深度挖掘报告.md`
- `/Users/a11/Downloads/Nanning-Online-0.8.63-research/街景真实感方法论.md`
- `/Users/a11/Downloads/Nanning-Online-0.8.63-research/knowledge/graph.json`
- `/Users/a11/Downloads/Nanning-Online-0.8.63-research/knowledge/life-schema.json`
- `/Users/a11/Downloads/Nanning-Online-0.8.63-research/knowledge/streets.json`
- `/Users/a11/Downloads/Nanning-Online-0.8.63-research/knowledge/terrain-verify.json`
- `/Users/a11/Downloads/Nanning-Online-0.8.63-research/knowledge/pads.json`
- `/Users/a11/Downloads/Nanning-Online-0.8.63-research/worker-assets/tile.worker-CLVxuCzz.js`
- `/Users/a11/Downloads/Nanning-Online-0.8.63-research/claude-research-sanitized-v1/modules/Terrain-l67Rsm7c.js`
- `/Users/a11/Downloads/Nanning-Online-0.8.63-research/claude-research-sanitized-v1/modules/CollisionPacker-CUuXMEcS.js`

## 可复算命令

```sh
cd /Users/a11/Downloads/Nanning-Online-0.8.63-research
python3 audit-coverage.py
python3 audit-dynamic-closure.py
python3 deep-life.py
python3 deep-terrain.py
python3 deep-pads.py
python3 deep-streets.py
python3 build-graph.py
```

这些脚本只读本地研究包并写回其 `knowledge/`，不从网络重新下载整套资料。执行前应检查输入包的版本和文件哈希，不能把新版站点资源混进本次结论。

## 已记录的关键校验

- 资源覆盖交叉表：静态 912、动态 5,433、休眠 0。
- 动态资源闭包：4,053 条，缺失 0。
- 代码图：366 模块、2,023 条边、约 40.4 MB 代码、6,345 个数据文件。
- 生活层：7,495 plans、85,819 floors、47,710 props、15,534 trees、36,281 clear polygons。
- 道路档案：14,798 条有效 `rp`，定长 9 字段，16,892 个 `ri` 没有档案。
- 地形：TER1 2083×1871、20 m、头长 566、1,257 pads。

## 权限和公开边界

本目录只提交研究结论和可独立实现的抽象接口，不提交南宁原始 JS、二进制、纹理、模型、音频、账户资料或完整私有研究包。原始学习包保留在本机授权范围内。任何将研究结果用于发布的代码和数据都要重新核对来源许可、署名和再分发边界。
