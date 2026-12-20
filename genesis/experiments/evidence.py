"""Verify 8815 capture pairs and build a local, self-contained evidence index."""
from pathlib import Path
import json,math,subprocess,sys,hashlib
D=Path(sys.argv[1])
if not __debug__:raise RuntimeError('assertions required')
def read(k):return json.loads((D/k).read_text())
def probe(path):
    raw=subprocess.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_frames',
        '-show_entries','frame=best_effort_timestamp_time','-of','json',str(path)])
    times=[float(k['best_effort_timestamp_time']) for k in json.loads(raw)['frames']]
    assert len(times)>20 and times[-1]-times[0]>3 and times==sorted(times)
    return dict(decoded=len(times),seconds=round(times[-1]-times[0],3),maxGap=round(max(b-a for a,b in zip(times,times[1:])),3))
w=read('worker.json');raw=read('sections.json');cfg=read('surface.json')
assert w['B']['workerSHA256']==cfg['modules']['/assets/tile.worker-CLVxuCzz.js']['served']
assert w['A']['workerSHA256']==cfg['modules']['/assets/tile.worker-CLVxuCzz.js']['original']
assert w['A']['deliverySHA256']==w['B']['deliverySHA256']
names={'fucheng':'府城 · 高登东街','haidian':'海甸岛 · 海甸四东路','century':'世纪大桥片区 · 碧海大道'}
summary={}
def plot(site,kind):
    curves=[]
    for phase in 'AB':
        sec=raw[phase]['regions'][site]['section']
        for j,color in [(1,'#ab896b' if phase=='A' else '#03796c'),(2,'#da7c46' if phase=='A' else '#1850a5'),(3,'#c64980')]:
            if j==3 and phase=='A':continue
            curves.append((phase,j,color,sec[kind]))
    ys=[v[j] for _,j,_,a in curves for v in a if v[j]!=None]
    lo=math.floor(min(ys)*5)/5-.1;hi=math.ceil(max(ys)*5)/5+.1
    a=curves[0][3];s=a[0][0];e=a[-1][0]
    X=lambda x:74+(x-s)/(e-s)*780
    Y=lambda y:295-219*(y-lo)/(hi-lo)
    title='沿道路中心线' if kind=='longitudinal' else '路段中点横断面'
    text=f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 380" style="font:14px system-ui;fill:#23404a"><rect width="900" height="380" fill="#fafaf7"/><text x="25" y="29" font-size="18">{names[site]}　{title}　{sec["way"]}</text><text x="25" y="54">原生网格高程 / 米　·　断线表示该层无三角面命中</text>'
    for i in range(6):
        y=lo+(hi-lo)*i/5
        text+=f'<path stroke="#dce3e4" d="M74 {Y(y)}H855"/><text x="12" y="{Y(y)+5}">{y:.2f}</text>'
        x=s+(e-s)*i/5
        text+=f'<text x="{X(x)}" y="320" text-anchor="middle">{x:.1f} m</text>'
    for i,(phase,j,col,values) in enumerate(curves):
        flag='M';path=''
        for row in values:
            if row[j] is None:flag='M';continue
            path+=f'{flag}{X(row[0]):.2f},{Y(row[j]):.2f}';flag='L'
        dash='stroke-dasharray="4 4"' if j==3 else ''
        label=phase+['',' 地形',' 路面',' 碰撞'][j]
        text+=f'<path fill="none" stroke="{col}" stroke-width="2" {dash} d="{path}"/><text x="{80+i*151}" y="354" fill="{col}">{label}</text>'
    name=site+'-'+kind+'.svg'
    (D/name).write_text(text+'</svg>')
    return name
html='''<!doctype html><html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>道路基础 · 三片区实测</title>
<style>body{margin:0 auto;max-width:1260px;padding:4vw;background:#112327;color:#e8efea;font:15px/1.6 system-ui}h1{font-size:clamp(24px,4vw,52px);line-height:1.2}small,em,a{color:#b7d9bc}a{margin-right:12px}nav{display:flex;flex-wrap:wrap;gap:8px}section{border-top:1px solid #43575a;margin:3em 0;padding-top:1em}main{display:grid;grid-template-columns:1fr 1fr;gap:12px}img,video{width:100%;display:block;border-radius:5px}figure{margin:0}figcaption{margin:9px 0}table{width:100%;border-collapse:collapse}td,th{padding:8px;border-bottom:1px solid #364c50;text-align:left}article{overflow:auto}b{color:#f0d18d}p{max-width:78em}@media(max-width:760px){main{grid-template-columns:1fr}table{white-space:nowrap}}</style>
<small>HAINAN ONLINE　 /　REGENESIS II　 /　8815</small><h1>道路基础　原生实测</h1>
<p><b>限三片试验，暂缓全城发布。</b> A 为 7e3ca43，B 为路面实验。固定相机截图保留原生 HUD。连续录像来自原生渲染画布，另附带 HUD 的结束帧。动态交通、云和加载调度未锁定。驾驶使用同一路段与按键时长，实际里程会变化。世纪大桥片区测的是碧海大道。</p>
<nav>'''+''.join(f'<a href="#{k}">{v}</a>' for k,v in names.items())+'''</nav><p>表格均按 A → B 排列。间隙大于 0.50 米仅作疑点。草地投影与穿出路面分开计算。高差残差为有命中点的最大值，缺样不记零。</p>'''
for name,title in names.items():
    assert read('A/'+name+'-rig.json')==read('B/'+name+'-rig.json')
    html+=f'<section id="{name}"><h2>{title}</h2><a href="http://127.0.0.1:8818/index.html?localPlay=nanning&amp;review=1&amp;gov=0&amp;adaptive=off&amp;road={name}">本机进入试验区 ↗</a><main>'
    for branch in 'AB':
        screen=f'{branch}/{name}-fixed.png'
        html+=f'<figure><figcaption>{branch}　同机位 · 14:00</figcaption><a href="{screen}"><img src="{screen}"></a></figure>'
        rr=w[branch]['regions'][name]
        for field in ('groundSHA256','collisionSHA256','indexSHA256','byKind','crossWay','crossTile'):
            assert rr[field]==raw[branch]['regions'][name][field],(branch,name,field)
    html+='</main><article><table><tr><th>组</th><th>路面命中</th><th>地形缺样</th><th>穿地</th><th>间隙</th><th>草地投影 / 穿出</th><th>碰撞 / 足底 &gt; 5 cm</th><th>跨 way</th><th>跨瓦片</th></tr>'
    for branch in 'AB':
        r=w[branch]['regions'][name];g=r['byKind']['ground']
        def residual(k):
            j=r[k];return f'{1000*j["max"]:.1f} mm · {j["hits"]}/{j["candidates"]}'
        html+='<tr>'+''.join('<td>'+str(v)+'</td>' for v in [branch,g['roadHits'],g['noTerrain'],g['terrainAbove'],g['clearanceOver50cm'],str(g['grassUnder'])+' / '+str(g['grassAbove']),str(g['collisionOver5cm'])+' / '+str(g['footOver5cm']),residual('crossWay'),residual('crossTile')])+'</tr>'
    html+='</table></article><p>纵断面与横断面均取实机路线对应的 Worker 网格。横断面蓝线只覆盖车行带。碰撞查询包含周边设施。</p><main>'
    for kind in ('longitudinal','transverse'):
        src=plot(name,kind);html+=f'<a href="{src}"><img src="{src}"></a>'
    for action,label in [('walk','步行'),('drive','驾驶')]:
        for branch in 'AB':
            k=branch+'/'+name+'-'+action
            t=read(k+'.json');a=t['rows'];assert t['pass'] and t['visible'] and t['playing'] and t['dist']>1
            assert all(len(q)==(13 if action=='drive' else 9) and q[2]==('motor' if action=='drive' else 'pedestrian') and all(math.isfinite(n) for n in q[3:]) for q in a)
            m=probe(D/(k+'.webm'));assert t['authority']['changed']>0 and t['authority']['queries']>0 if branch=='B' else t['authority'] is None
            summary[k]={**m,**{key:t[key] for key in ['dist','heap','frames','p50','p95']},'speedMax':max(abs(q[6]) for q in a),'maxActorVsCollision':max(abs(q[4]-q[7]) for q in a)}
            html+=f'<figure><figcaption>{branch}　{label}　{t["dist"]:.1f} m　·　P95 {t["p95"]:.1f} ms　·　JS 堆 {t["heap"]/1048576:.0f} MiB</figcaption><video controls playsinline preload="none" poster="{k}.png" src="{k}.webm"></video><a href="{k}.webm">原始录像</a><a href="{k}.json">逐帧数据</a></figure>'
    html+='</main></section>'
html+='<a href="worker.json">Worker 数据</a><a href="sections.json">剖面数据</a><a href="metrics.json">录像校验</a><a href="REPORT.md">复核报告</a><p>© OpenStreetMap contributors · 8815 授权本机研究。请勿公开分发。</p></html>'
(D/'index.html').write_text(html)
(D/'metrics.json').write_text(json.dumps(summary,indent=2))
print('Verified',len(summary),'recordings, three camera pairs, two independent mesh runs')
