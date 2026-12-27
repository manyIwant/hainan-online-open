"""Bind the native phone and audio mixer. Abort on a changed client contract."""
from pathlib import Path


def apply(site: Path):
    def edit(name, before, after):
        path = site / name
        src = path.read_text()
        if src.count(before) != 1:
            raise ValueError(f'SONATA: changed {name}: {before[:45]}')
        path.write_text(src.replace(before, after))

    tile = 'interface/phones/tiles.js'
    edit(tile, 'const T = {', '''const T = {
  sonata: ['coral', '<circle class="F" cx="24" cy="24" r="17"/><circle class="T" cx="24" cy="24" r="7"/><path class="L" d="M12 23q1-8 9-11M36 25q-1 8-9 11"/>'],''')
    edit(tile, 'export const ART = {', "export const ART = {sonata:'sonata',")
    edit('interface/client/icons.js', 'export const P = {', '''export const P = {
  sonata: '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="3"/>',''')
    # Reuse exactly the accessors used by the engine settings and its mute-on-blur option.
    mixer = 'assets/main-DiIRlPxv.js'
    edit(mixer, 'function rA(e){e.minimapMode', '''
globalThis.__ivMix={
 get:()=>({master:Ji(),music:Q.musicVolume,ambient:Q.ambienceVolume}),
 set:(k,v)=>{if(Number.isFinite(v)&&v>=0&&v<=1)
   rA(k==="music"?{musicVolume:v}:{ambienceVolume:v})}
};
function rA(e){e.minimapMode''')
    # Never start old music or the street performance recording. Preserve world FX.
    backend = 'assets/GMDebugOverlay-ni4c78E4.js'
    edit(backend, 'playlist(t,e){this.music.setPlaylist(t,e)}', 'playlist(){}')
    edit(backend, ',this.street?.update(t,e,s,r,a)}ambience(t)', '}ambience(t)')
