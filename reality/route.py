"""Test itinerary derived only from explicitly named native road rows; no movement."""
import argparse, gzip, json, math, pathlib, urllib.request

WAYS = ('osm:w214762804', 'osm:w214762711', 'osm:w871919751')

def read(port,rel):
    data=urllib.request.urlopen(f'http://127.0.0.1:{port}/city/{rel}',timeout=15).read()
    return json.loads(gzip.decompress(data) if data.startswith(b'\x1f\x8b') else data)

def itinerary(port):
    index = read(port,'index.bin.gz')
    if index['revision']!='648759104e4518b8':
        raise ValueError('wrong Haikou revision')
    owners=set(read(port,'streets/index.bin.gz')['tiles'])
    path=[]
    for i in range(-16,-3):
        for j in (4,5,6):
            key=f'{i}_{j}'
            if key not in owners:continue
            rows=read(port,'tiles/'+key+'.bin.gz')['r']
            ids=read(port,'streets/'+key+'.json')['ri']
            if len(rows)!=len(ids):raise ValueError('different row counts')
            for n,(r,src) in enumerate(zip(rows,ids)):
                if src not in WAYS:continue
                x,z,u,v=[round(t,1) for t in (1000*i+r[3]/10,1000*j+r[4]/10,1000*i+r[6]/10,1000*j+r[7]/10)]
                if x<=u or r[1]<65:raise ValueError('unexpected direction or width')
                path.append(dict(tile=key,row=n,way=src,a=[x,z],b=[u,v],width=r[1]/10))
    path.sort(key=lambda row:-row['a'][0])
    run=0
    for n,row in enumerate(path):
        if n and math.dist(row['a'],path[n-1]['b'])>.21:
            raise ValueError('not a continuous lane')
        row.update(station=run)
        run+=math.dist(row['a'],row['b'])
    if run<10400:raise ValueError('route length insufficient')
    return dict(name='椰海大道西行',revision=index['revision'],segments=path,length=run)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('out',type=pathlib.Path)
    parser.add_argument('--port',default=8822,choices=[8818,8822],type=int)
    a=parser.parse_args()
    if pathlib.Path(__file__).resolve().parents[1] in a.out.resolve().parents:raise ValueError('export outside Git')
    a.out.parent.mkdir(parents=True,exist_ok=True)
    route=itinerary(a.port)
    a.out.write_text(json.dumps(route,ensure_ascii=False,separators=(',',':'))+'\n')
    print(len(route['segments']),round(route['length'],2),'metres of route only')
