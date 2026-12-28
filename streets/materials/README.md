# 海口街区材质离线导出

六组 Poly Haven 材质采用 [CC0-1.0](https://polyhaven.com/license)。由原仓的 [30 张 1K 贴图和摘要](../../assets/polyhaven-icons/manifest.json) 独立生成 KTX2。作者来自六份同名 Poly Haven 元数据，见 [来源清单](sources.json)。只导出到本地新目录，运行时与部署包均不引用这些文件。

在本目录使用 Node 24 和 npm，先检出原仓的 assets/polyhaven-icons。依赖已缓存时可离线执行以下命令。未缓存时需先在可联网的构建环境执行一次不含 --offline 的 npm ci。

```sh
npm ci --offline --ignore-scripts --no-audit --no-fund
npm test
node export.mjs build /tmp/hainan-ktx2
node export.mjs check /tmp/hainan-ktx2
```

输出包含 30 个 KTX2 文件及 registry.json。每项记录源地址、作者关联、许可证、源文件与成品 SHA-256、基级像素摘要、通道含义及格式。build 拒绝覆盖已有目录。check 重新读取源图并比对清单、KTX2 头、数据格式描述、索引、层级长度、Zstd 校验和与解压后像素。未运行 Khronos 官方验证器。

| 原通道 | 存储格式 | 采样与缩小 |
|---|---|---|
| Diffuse | RGBA8 sRGB | 线性光平均，再编码 sRGB |
| nor_gl | RGBA8 UNORM | 原 OpenGL 方向，缩小层法线归一化 |
| AO、Rough | R8 UNORM | 逐像素确认 RGB 等值后提取 R |
| arm | RGBA8 UNORM | 保留原图的环境遮蔽、粗糙度、金属度顺序，各自平均 |

基级保留 JPEG 解码后的通道值，补充的 alpha 恒为 255。每张图含 1024 到 1 的 11 级纹理。[KTX2 Zstandard](https://github.khronos.org/KTX-Specification/ktxspec.v2.html) 逐层压缩，解压后仍为 R8 或 RGBA8。此版未使用 Basis、ETC 或 ASTC，不能据此推断显存或帧率改善。

本次导出原图共 21,160,375 字节，KTX2 共 54,107,484 字节，清单另计。不同平台的 JPEG 解码及 Zstd 版本可能影响摘要，复核时请使用相同工具链。本机采用 Node 24.22.1、sharp 0.34.5、ktx-parse 1.1.0。
