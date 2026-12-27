# Cartography City API · TypeScript 类型定义与 JSON Schema

这些文件与线上 `https://manyiwant.github.io/hainan-online-open/cartography/` 中的运行代码一一对应：

- `index.d.mts`：核心 City API 类型（`CityAPI`、`CityPlace`、`PlaceFilters`、`CityError` 等）
- `interface.d.mts`：`attachInterface` UI 桥接类型（`InterfaceAttachment`、`PlaceDetails`、`HandsetModel` 等）
- `claude.d.mts`：兼容旧式 `mapProvider` 类型
- `traffic/index.d.mts`：交通语义类型（`RoadLanes`、`Intersection`、`Crossing`、`TrafficControl`，含 A/B/C 证据分级）
- `schema/cityplace.schema.json`：Draft 2020-12 JSON Schema
- `examples/minimal.mjs`：浏览器内直接运行的最小调用示例
- `examples/place-mcdonalds-osm-node-5784817854.json`：真实 OSM 麦当劳门店完整 `CityPlace` 数据样例（取自线上打包数据）

**IDE 类型解析提示**：`index.d.mts` 内的相对导入写作 `./traffic/index.mjs`。若希望 TypeScript 自动把类型绑定到运行模块，请把上述文件按相同相对路径放到运行时 `cartography/` 文件夹内（`index.d.mts` 与 `index.mjs` 同级，`traffic/index.d.mts` 与 `traffic/index.mjs` 同级），或仅通过 `import type` 引用类型并在运行时访问 `window.haikouCityAPI` / `window.haikouCartography`。

接入说明见上级目录 [`../CLAUDE_CARTOGRAPHY_INTEGRATION.md`](../CLAUDE_CARTOGRAPHY_INTEGRATION.md)。
