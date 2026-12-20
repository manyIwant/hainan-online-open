# PROJECT HAIKOU GENESIS

这是 8815 的海口程序化数据层。它在已经验证的 R6 水岸挂载之后处理三个实验瓦片，输入与输出都保持在仓库外，运行时通过 `genesis.mount` 在内存中挂载。

## 快速复算

```sh
ATLAS="$HOME/Downloads/Haikou-ANG-45c7bf0-local/atlas/data/haikou"
OUT="$(mktemp -d)"
python3 -B genesis/ingest.py --root "$ATLAS" --out "$OUT" --tiles -4_3 -6_-4 -8_-3
python3 -B genesis/compare_atlas.py --preview "$HOME/Downloads/Hainan-8815-Preview.CQyzXr" --folder "$OUT"
```

`ingest.py` 读取固定的 WGS84 Atlas 快照。它不会联网，也不会修改原始输入。`compare_atlas.py` 用 8815 delivery-index 的哈希路径读取基线，避免误读底包同名城市文件。

## 8815 运行

```sh
export HAIKOU_8815_HOME="$HOME/Downloads/Hainan-8815-Preview.CQyzXr"
export HAIKOU_8815_STATE="$(mktemp -d)/overlay-new"
export GENESIS_REPLAY="/path/to/replay/city"
export GENESIS_PORT=8822
./8815/start.command
```

`GENESIS_REPLAY` 是同一输入复算出的 `city/`。挂载器会逐字段保护 `b`、`r`、`a`、`w`、`g`，再应用三片区规则。重复运行的压缩字节和报告哈希保持一致。`GENESIS_OUTPUT` 可以指定外部输出目录保存生成瓦片、样式、道路和生活层。

默认还会挂载 HLD2 远景补充和实验区护栏连续修复。回退可设置 `GENESIS_HLOD=0`、`GENESIS_TOPOLOGY=1` 或 `GENESIS_TOPOLOGY=0`。`GENESIS_TOPOLOGY=2` 会在 1 的顺坡修复上恢复已验证的同向非机动车道断口。回退只影响内存挂载。

## 片区

- `fucheng` 对应 `-4_3`，府城传统街区
- `haidian` 对应 `-6_-4`，海甸岛现代街区
- `century` 对应 `-8_-3`，世纪大桥滨海区域

树点位置通过瓦片、坐标和道路方向的 SHA-256 排序选择，先排除水面、建筑、道路缓冲和已有占用点。生活层只写新的 `life-genesis-*` 计划。院落层为空，运行时得到显式空 sidecar。

## 文件

`original.md` 记录逆向得到的原始管线。`sources.md` 记录数据、许可和可信度。`morphology.md` 记录海口规则。`compare_atlas.py` 记录三块几何和高度对照。`mount.py` 是 8815 内存挂载层。`rules.py` 是确定性建筑外观、步道、树木和街设规则。
