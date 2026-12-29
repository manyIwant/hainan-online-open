// 最小调用示例：在线上公开版页面 Console 或任意同源 ES 模块中运行
async function demo() {
  const s = window.__haikouCartographyBoot;
  if (!s?.attached) throw new Error('Cartography 尚未挂载完成，请稍候或检查 ?carto=0 是否关闭');

  const api = window.haikouCityAPI;
  const ui = window.haikouCartography;

  console.log('版本与 epoch:', api.version, api.epoch, api.getStats().places);
  console.log('分类图例（前 5）:', ui.getLegend().slice(0, 5));

  // 1. 搜真实商店
  const mcd = ui.search('麦当劳', { limit: 5 });
  console.log('麦当劳:', mcd.map(p => ({ id: p.id, name: p.name, x: p.x, z: p.z })));

  // 2. 查附近加油站
  const fuel = ui.nearbyFuel(null, 15000, { limit: 5 });
  console.log('附近加油站:', fuel.map(p => ({ name: p.name, distanceM: Math.round(p.distanceM || 0) })));

  // 3. 地点详情、交互判断与导航
  if (mcd[0]) {
    const cityId = mcd[0].cartography.id;
    const details = await ui.getDetails(cityId);
    console.log('详情:', details.displayName, details.wgs84, details.interaction);
    console.log('交互判断:', await ui.canInteract(cityId));

    const target = await api.getNavigationTarget(cityId);
    console.log('道路接近点与真实 POI 坐标:', target?.world, target?.destination);

    // 取消下一行注释即可在页面上真正发起导航：
    // await ui.navigate(cityId, { open: true });
  }
}
demo().catch(console.error);
