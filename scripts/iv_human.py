"""Keep exactly one actor responsible for the player, without touching MOTOR."""
from pathlib import Path


def apply(site: Path):
    path = site / "native/actors.js"
    text = path.read_text()
    hook = "if(on&&state.hero==='waiting')mount(ex,'hero')"
    if text.count(hook) != 1:
        raise ValueError("unexpected native player hook")
    # A disabled IV module restores the old renderer. During async load or
    # failure, the host avatar remains visible until IV can take ownership.
    replacement = "if((!globalThis.__ivHuman||globalThis.__ivHuman.state.status==='off')&&on&&state.hero==='waiting')mount(ex,'hero')"
    path.write_text(text.replace(hook, replacement))
