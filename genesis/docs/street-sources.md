# 实际打开的平台与街景证据登记

本次在 Mac Safari 逐一打开并观察了以下平台。没有绕过登录、验证码、位置权限或访问限制，也没有下载或提交街景图像。

| 平台 | 实际观察 | 可用性结论 |
|---|---|---|
| [高德地图](https://www.amap.com/) | 搜索“海口 海达路”返回结果，页面提供卫星地图切换。随后出现验证码输入框。 | 可作 GCJ-02 地图位置和道路名称人工参考。没有把它记为连续街景覆盖，也没有提交验证码。 |
| [百度地图](https://map.baidu.com/) | 搜索“海口市琼山区高登东街”定位到道路。右键菜单显示“全景预览”，但本轮没有获得可连续前进的街景序列。 | 可作 BD-09 道路定位和全景入口参考。没有把菜单出现写成已经验证的全景影像。 |
| [腾讯地图](https://map.qq.com/) | 搜索“海口市渡海路”返回 7 条结果，页面明确提示“街景、地形功能正在升级优化”。 | 本轮不可作为连续街景证据。 |
| [Mapillary](https://www.mapillary.com/app/?lat=20.029394&lng=110.391999&z=12) | 以 8815 WGS84 原点打开海口地图，搜索框可用，页面显示海口底图。没有确认指定实验道路上的连续序列。 | 可继续按 WGS84 bbox 查询序列元数据。当前只登记为未核验覆盖，不伪造覆盖率。 |
| [KartaView](https://kartaview.org/map/@20.029394,110.391999,13z) | 以同一 WGS84 原点打开地图，显示海口底图和搜索框。没有确认指定实验道路上的连续序列。 | 可继续按序列 API 核对。当前只登记为未核验覆盖。 |

## 可追溯的离散照片

Wikimedia Commons 的 [Streets in Haikou 分类](https://commons.wikimedia.org/wiki/Category:Streets_in_Haikou)、[Haidian Island 分类](https://commons.wikimedia.org/wiki/Category:Streets_in_Haidian_Island) 和 [Zhongshan Road 分类](https://commons.wikimedia.org/wiki/Category:Zhongshan_Road,_Haikou) 返回了带文件页、作者、许可证和部分 GPS/拍摄日期的离散照片。此次登记了 40 个文件页的元数据，未下载原图。样本包括和平大道、海府路、海甸岛环岛公路、滨海大道、长堤路、琼山大道和府城路口。

一条可复查样本是 [海口滨江路与高登路丁字路口景观](https://commons.wikimedia.org/wiki/File:%E6%B5%B7%E5%8D%97%E5%9B%BD%E9%99%85%E6%97%85%E6%B8%B8%E5%B2%9B%E2%80%94%E2%80%94%E6%B5%B7%E5%8F%A3%E6%BB%A8%E6%B1%9F%E8%B7%AF%E4%B8%8E%E9%AB%98%E7%99%BB%E8%B7%AF%E4%B8%81%E5%AD%97%E8%B7%AF%E5%8F%A3%E6%99%AF%E8%A7%82%EF%BC%88%E8%A5%BF%E5%90%91%EF%BC%89_-_panoramio.jpg)。文件页给出 WGS84 `20.007301, 110.372268`、2013-03-17、作者“川号子”和 CC BY-SA 3.0。它是离散照片证据，不能替代连续道路街景。

另一个样本是 [海甸岛环岛公路北段](https://commons.wikimedia.org/wiki/File:%E6%B5%B7%E5%8F%A3%E5%B8%82%E6%B5%B7%E7%94%B8%E5%B2%9B%E7%8E%AF%E5%B2%9B%E5%85%AC%E8%B7%AF%E5%8C%97%E6%AE%B5-By_Bigball_-_panoramio.jpg)，文件页登记 WGS84、拍摄日期和 CC BY-SA 3.0。它只用于人工观察道路、绿化和建筑退界，未经许可不进入材质或训练集。

## 坐标边界

高德、腾讯使用 GCJ-02，百度使用 BD-09。Mapillary、KartaView 和 Wikimedia 文件页若给出坐标，按 WGS84 读取。进入 8815 前必须通过 `ingest.py` 的 Haikou 原点转换，X 向东、Z 向南，不能把互联网地图坐标直接叠到游戏世界。
