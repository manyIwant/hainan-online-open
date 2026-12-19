"""Build the private runtime view without copying the client into Git."""
import hashlib
import os
from pathlib import Path
import sys
from launch_icons import main, PIN

root = Path(os.environ['HAIKOU_8815_HOME']).expanduser().resolve(strict=True)
state = Path(os.environ.get('HAIKOU_8815_STATE', Path.home() / 'Library/Application Support/Hainan-Private-Preview/8815-preview-v1/overlay-new')).expanduser().resolve()
tools = root / 'tools-v2/Mac-8815-Preview'
base = root / '8814-verified-for-preview'
signed = root / 'signed-8814'
for path in (root, state):
    if Path.cwd().parent in (path, *path.parents):
        raise SystemExit('请把外部依赖和缓存移出 Git 工作树')
source = (tools / 'dev_delta.py').read_bytes()
if hashlib.sha256(source).hexdigest() != '1a940dc51faf0bebc4bf2d23d5b1e11ff211bba14b59ebc693250fcb7e03799a':
    raise SystemExit('外部开发工具版本不匹配')
import types
d = sys.modules['dev_delta'] = types.ModuleType('dev_delta')
d.__file__ = str(tools / 'dev_delta.py')
exec(compile(source, d.__file__, 'exec'), d.__dict__)
if not (state / 'active.json').exists():
    state.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    d.install(base, signed, root / 'CONVERGENCE-III-8815-dev-router.private.zip', PIN, state)
main(['--bundle','bundle','--base',str(base),'--signed',str(signed),'--state',str(state),'--tools',str(tools)])
