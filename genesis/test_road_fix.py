"""Probe the native profile field in the signed preview, with no source export."""

import hashlib
import json
import subprocess
import sys
from pathlib import Path

from .test_topology import native_inputs

RUN = r"""
import {readFileSync} from 'node:fs';
import assert from 'node:assert/strict';
const input=JSON.parse(readFileSync(0,'utf8'));
const url=text=>'data:text/javascript;base64,'+Buffer.from(text).toString('base64');
globalThis.self={postMessage(){}};
globalThis.delivery=await import(url(input.delivery));
const src=input.baseline.replace('import{collisionDelivery as jc,publicAssets as Ir}from"./delivery-index-a4d5994c55cc8c8a117e94e3.js";',
  'const {collisionDelivery:jc,publicAssets:Ir}=globalThis.delivery;');
const {Z2,u1}=await import(url(src+'\nexport {Z2,u1};'));
const out=[];
for (const [t] of input.tiles.slice(0,3)){
 const row=t.r[0], hash=u1(row), offsets=[-5,7]
 const update=(name,key,count)=>Z2(t,{v:1,[name]:[0,key,count,...offsets]}).r[0]
 const y=update('y',hash,2)
 assert.deepEqual(y,[...row.slice(0,5),-5,...row.slice(6,8),7])
 assert.deepEqual(update('n',hash,2),row)
 assert.deepEqual(update('y',hash^1,2),row)
 assert.deepEqual(update('y',hash,1),row)
 assert.deepEqual([row[5],row[8]],[0,0])
 out.push({owner:t.ix+'_'+t.iz,row:0,hash,
   input:[0,0],n:'unchanged',y:[y[5],y[8]],wrongHash:'unchanged',wrongCount:'unchanged'})
}
console.log(JSON.stringify(out));
"""


def main():
    inputs = native_inputs(Path(sys.argv[1]).resolve())
    run = subprocess.run(
        ["node", "--input-type=module", "-e", RUN],
        input=json.dumps({k: inputs[k] for k in ("baseline", "delivery", "tiles")}),
        capture_output=True,
        check=False,
        text=True,
    )
    if run.returncode:
        raise RuntimeError(run.stderr[-700:])
    print(
        json.dumps(
            {
                "worker": hashlib.sha256(inputs["baseline"].encode()).hexdigest(),
                "test": "Z2 row decoding only",
                "rows": json.loads(run.stdout),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
