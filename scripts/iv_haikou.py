"""把界面和街上还写着南宁的内容换成海口的。

只改玩家看得到的字、店、柜、留影地标和路牌目的地；存档里用的编号、价格和字段都不动。
数据在 assets/iv-haikou/。店名是编的，地标、路名和地名是真的。
城市瓦片、授权说明、原作署名和 DATA-SOURCES 不碰。
"""
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'assets/iv-haikou'
WORLD = ('Petting-CBnkSCHP.js', 'npcWorld.worker-D1Q2kArU.js', 'rebuild.worker-cHpRAae2.js', 'tile.worker-CLVxuCzz.js')
# 这些文件不做整体换词：城市几何和道路（字是用来对数据的）、资源清单、停用的联名活动、过滤词表
SKIP = WORLD + ('createCityWorld-', 'storeThemes-', 'nanningTrees-', 'citySurvey-', 'data-', 'facadeTextures', 'delivery-index',
                'wuxuAirport', 'yongchengPromo-', 'inspectPage-', 'NativeMaterialRegistry-', 'ShellGamepad-')
# 真实的学校、医院和机关名后面跟着这些字时不改：它们只是没启用的旧数据，改了会变成假的海口单位
REAL = r'(?![一-鿿（）·、\d ]{0,18}(?:医院|中学|小学|学校|大学|学院|校区|幼儿园|保健院|党委|政府|人大|政协|纪委|监委|法院|高院|检察院|公安|国安|军区|武警|主席|书记|市长|市委|警备区|医院院区))'
TRAD = dict(zip('宁广兴凤岭壮区乡东国门园滨龙华车站场线县绿锦骑骏岛桥红饭云马机际务体罗后鸡鸭渔两条黄灯笼湾头连号总轨道铁树汤贸种粪',
                '寧廣興鳳嶺壯區鄉東國門園濱龍華車站場線縣綠錦騎駿島橋紅飯雲馬機際務體羅後雞鴨漁兩條黃燈籠灣頭連號總軌道鐵樹湯貿種糞'))


def load(name):
    return json.loads((DATA / f'{name}.json').read_text())


def once(src, old, new, where):
    if src.count(old) != 1:
        raise ValueError(f'Haikou: unexpected host in {where}: {old[:60]}')
    return src.replace(old, new)


def dump(value):
    """写成 JSON.parse('…') 里的内容"""
    return json.dumps(value, ensure_ascii=False, separators=(',', ':')).replace('\\', '\\\\').replace("'", "\\'")


def parsed(src, name):
    """源码里 name=JSON.parse('…') 的值和位置"""
    head = f"{name}=JSON.parse('"
    if src.count(head) != 1:
        raise ValueError(f'Haikou: {name} not found once')
    a = src.index(head) + len(head)
    b = src.index("')", a)
    return json.loads(src[a:b].replace("\\'", "'").replace('\\\\', '\\')), a, b


def array(src, start):
    """从 start 处的 [ 找到配对的 ]"""
    depth, quote, i = 0, None, start
    while True:
        c = src[i]
        if quote:
            if c == '\\':
                i += 1
            elif c == quote:
                quote = None
        elif c in '"`\'':
            quote = c
        elif c in '[{':
            depth += 1
        elif c in ']}':
            depth -= 1
            if not depth:
                return i + 1
        i += 1


def delivery(src):
    """外卖店和取餐柜：编号、菜的 skuId 和价钱照旧，位置和名字换成海口的。没有房子的粉店和便利店条目去掉"""
    data = load('delivery')
    old, a, b = parsed(src, 'uR')
    menus = {}
    for shop in old:
        menus.setdefault(shop['brandId'], shop['menu'])
    shops = []
    for s in data['shops']:
        swap = data['menu'].get(s['brandId'], {})
        menu = [{**m, 'name': swap.get(m['name'], m['name'])} for m in menus[s['brandId']]]
        shops.append({**s, 'supportedBrands': list(data['brands']), 'type': 'restaurant', 'minimum': 50, 'menu': menu,
                      'placement': 'haikou-20261228'})
    src = src[:a] + dump(shops) + src[b:]
    _, a, b = parsed(src, 'fR')
    src = src[:a] + dump(data['lockers']) + src[b:]
    before = {'chunhong': '春红烧腊', 'kajing': '卡颈大排挡', 'weixiang': '味祥猪脚饭', 'lingfeng': '凌峰柠檬鸭', 'weishu': '韦叔烧鸭粉'}
    for key, name in before.items():
        src = src.replace(name, data['brands'][key])
    src = once(src, '春 红 烧 腊', ' '.join(data['brands']['chunhong']), 'startGame')
    # 另外四家的招牌原来把一行字画在 1024×512 上再压扁，字看不清；照烧腊店的画法，用 1024×128 画满
    src = once(src, 'a.panel(e-.8,.75,0,3.45,.27,.8,s2([t.name],i))', 'a.panel(e-.8,.86,0,3.45,.27,.8,o=>{o.fillStyle=i,o.fillRect(0,0,1024,128),'
               'o.fillStyle="#f6e7bc",o.textAlign="center",o.font=`bold 92px ${cr}`,o.fillText([...t.name].join(" "),512,97)},128)', 'startGame')
    # 三个旧接驳点在海口悬在半空或水里，没有车站
    return once(src, 'super(t,_4.map(e=>', 'super(t,[].map(e=>', 'startGame')


def album(src):
    """留影册：50 处换成海口的，奖金总数不变"""
    old, a, b = parsed(src, 'xu')
    places = load('album')
    assert len(old) == len(places) == 50
    money = sum(x['money'] for x in old) // 50
    return src[:a] + dump([{'heightTolerance': 6, 'money': money, 'experience': 5, 'qualitySource': 'haikou-tiles', **p} for p in places]) + src[b:]


def signs(site):
    """蓝色指路牌：目的地换成海口的，方向按真实位置算；指不准方向的那几块不再补字"""
    data = load('signs')
    rows = data['destinations']
    new = {r['old']: (r['name'], r['en']) for r in rows} | {k: tuple(v) for k, v in data['names'].items()}
    index = None
    for file in WORLD:
        path = site / 'assets' / file
        src = path.read_text()
        head = "JSON.parse('" + '["双拥路","南湖公园"'
        assert src.count(head) == 1, file
        a = src.index(head) + 12
        b = src.index("')", a)
        names = json.loads(src[a:b].replace("\\'", "'"))
        index = {k: names.index(k) for k in new}
        for k, i in index.items():
            names[i] = new[k][0]
        src = src[:a] + dump(names) + src[b:]
        latin = "JSON.parse('" + '["Shuangyong Lu","Nanhu Gongyuan"'
        if latin in src:
            a = src.index(latin) + 12
            b = re.compile(r"(?<!\\)'\)").search(src, a).start()
            en = json.loads(src[a:b].replace("\\'", "'"))
            for k, i in index.items():
                en[i] = new[k][1]
            src = src[:a] + dump(en) + src[b:]
        # 目的地坐标
        m = re.search(r'\[(?:\{idx:(\w+)\("[^"]+"\),x:[-\de.]+,z:[-\de.]+\},?)+\](?=\.filter)', src)
        assert m, file
        look = m[1]
        table = ','.join(f'{{idx:{look}({json.dumps(r["name"], ensure_ascii=False)}),x:{r["x"]},z:{r["z"]}}}' for r in rows)
        src = src[:m.start()] + '[' + table + ']' + src[m.end():]
        # 各区的凑数名单：不看方向，指出来是错的，空着
        src, n = re.subn(r'\[(?:"[一-鿿]+",?)+\](?=\.map\(' + re.escape(look) + r'\)\.filter)', '[]', src)
        assert n == 6, (file, n)
        path.write_text(src)


def shopfronts(site):
    """街上店招、写字楼名、竖幅和招牌电话"""
    data = load('signs')
    path = site / 'assets/NativeMaterialRegistry-BNnbpXf7.js'
    src = path.read_text()
    a = src.index('jh=["阿明"') + 3
    b = array(src, a)
    names = json.loads(src[a:b])
    src = src[:a] + json.dumps([data['prefixes'].get(n, n) for n in names], ensure_ascii=False, separators=(',', ':')) + src[b:]
    for old, (name, sub) in data['types'].items():
        src, n = re.subn(r'\["' + old + r'",(\d),(Ft\.\w+),"(\w+)","[^"]*"\]', lambda m: f'["{name}",{m[1]},{m[2]},"{m[3]}","{sub}"]', src)
        assert n == 1, old
    path.write_text(src)
    path = site / 'assets' / WORLD[0]
    src = path.read_text()
    src = once(src, '`0771-${Math.floor(2e6+r()*7999999)}`', '`0898-0${Math.floor(1e6+r()*8999999)}`', path.name)
    for head, swap in (('Pi=["五象金控"', data['towers']), ('e3=["火热招商中"', data['banners'])):
        assert src.count(head) == 1, head
        a = src.index(head) + 3
        b = array(src, a)
        names = json.loads(src[a:b])
        assert set(swap) <= set(names), set(swap) - set(names)
        src = src[:a] + json.dumps([swap.get(n, n) for n in names], ensure_ascii=False, separators=(',', ':')) + src[b:]
    path.write_text(src)


def interface(src):
    """地图上 21 个没有东西的旧点拿掉；攻略换成海口现在真能玩的"""
    for name in ('rd(s=Nl.docks)', 'ld()', 'dd()', 'hd()', 'ud()'):
        head = f'function {name}{{return'
        assert src.count(head) == 1, name
        a = src.index(head) + len(head)
        src = src[:a] + '[]' + src[array(src, a):]
    src = once(src, 'return[...t,{...Vd,order:t.length}]', 'return t', 'GameUI')
    # 家具城在海口没有房子。原来靠名字里的“五象”被界面层藏起来，改名以后要在这里拿掉
    src = once(src, 'xo(s,e).map(i=>i.id==="livat-nanning"?{...i,name:"五象易居（家具超市）"}:i)', 'xo(s,e).filter(i=>i.id!=="livat-nanning")', 'GameUI')
    a = src.index('gi=[{id:"start"') + 3
    b = array(src, a)
    return src[:a] + json.dumps(load('guide'), ensure_ascii=False, separators=(',', ':')) + src[b:]


def words(site):
    """整体换词。简体、繁体（含日文汉字）和拉丁拼写各一遍；locale 的键和源码一起换，所以译文还对得上"""
    data = load('terms')
    zh = [tuple(x) for x in data['zh']]
    trad = str.maketrans(TRAD)
    known = {a for a, _ in zh}
    more = [(a.translate(trad), b.translate(trad)) for a, b in zh if a.translate(trad) not in known]
    more += [('南寧', '海口'), ('広西', '海南'), ('瑯東', '海口東'), ('ナンニン', '海口')]
    table = {}
    for a, b in zh + more:
        table.setdefault(a, b)
    keep = {'南宁', '广西', '南寧', '廣西', '広西'}
    han = re.compile('|'.join(re.escape(a) + (REAL if a in keep or len(a) <= 2 else '') for a in sorted(table, key=len, reverse=True)))
    latin = dict(map(tuple, data['latin']))
    # 大写牌子在代码里也当键用（YONGQI、GUANGXI…），所以全局一起换；字体名和驼峰标识符不动
    west = re.compile(r'(?<![A-Za-z_$/-])(?<![A-Za-z_$)\]]\.)(?:' + '|'.join(re.escape(a) for a in sorted(latin, key=len, reverse=True)) + r')(?![A-Za-z_$/-])(?! Sans)')
    changed = []
    for path in sorted((site / 'assets').glob('*.js')):
        if path.name.startswith(SKIP):
            continue
        src = path.read_text()
        # 离路和小区都远时的南宁区名留着：界面层（interface/client/places.js）认这几个词，换成最近的海口区
        held = re.search(r'qa=\{qingxiu:.*?\}\}', src) if path.name.startswith('GameUI-') else None
        new = src.replace(held[0], 'qa=\0') if held else src
        new = han.sub(lambda m: table[m[0]], new)
        new = west.sub(lambda m: latin[m[0]], new)
        if held:
            new = once(new, 'qa=\0', held[0], path.name)
        if path.name.startswith(('en-', 'ja-', 'zh-TW-')):
            # 上一轮把没加引号的键“网上南宁”换成了“海口 Online”，带空格，整份译文都读不进来；补上引号
            new = re.sub(r'(?<=[,{])([^"\'`,{}:()\s][^"\'`,{}:()]* [^"\'`,{}:()]*)(?=:["\'`])', r'"\1"', new)
        if new != src:
            path.write_text(new)
            changed.append(path.name)
    return changed


def apply(site: Path):
    for name, change in (('startGame-BHCmz2UI.js', delivery), ('main-DiIRlPxv.js', album), ('GameUI-46ua2qt_.js', interface)):
        path = site / 'assets' / name
        path.write_text(change(path.read_text()))
    pad = site / 'assets/ShellGamepad-KHECwN-x.js'
    pad.write_text(once(pad.read_text(), '南宁在线 · 游戏内输入', '海口 Online · 游戏内输入', pad.name))
    signs(site)
    shopfronts(site)
    print('Haikou text:', len(words(site)), 'files')


if __name__ == '__main__':
    import sys
    apply(Path(sys.argv[1]).resolve())
