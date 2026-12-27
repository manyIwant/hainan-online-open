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
    edit(backend, 'setSource(){this.media.src=Yu("audio/easter-eggs/erquan-yingyue.zhang-peijian.mp3",this.base)}',
         'setSource(){}')
    edit(backend, 'musicDuck(t){tu(this.ctx).duck("music",t)}',
         'musicDuck(t){globalThis.__ivMusicDuck=t;tu(this.ctx).duck("music",t)}')
    edit('assets/GameUI-46ua2qt_.js', '路口的音箱仍在播放《二泉映月》', '在手机的音乐里收听海口原声')

    # Retain the native synth fallback for the emote, including distance and stop.
    emote = 'assets/backpackTemplates-B2Q6EGRR.js'
    edit(emote, ',k0=[{url:"audio/emote/laowu.mp3"}]', '')
    edit(emote, ',P0("./")?.load(k0)', '')
    edit(emote, 'const s=t==="laowu"?P0("./"):null,l=s?.peek(k0);s&&l===void 0&&s.load(k0);'
         'const c=[];if(l){const h=i.createBufferSource();h.buffer=l,h.connect(n),h.start(),'
         'c.push(()=>h.stop())}else c.push(this.synthesise(i,t,n));',
         'const c=[this.synthesise(i,t,n)];')

    # Drive the radio through the native spatial oscillator used by other furniture.
    # Keep the channel number, start/stop, listener attenuation, pan and radio bus.
    radio = 'assets/peerTrialPose-D3PRDtun.js'
    edit(radio, 'const $e=["river","kitchen","weave"].map(s=>[{url:`audio/furniture/radio-${s}.ogg`}]);',
         'const $e=[[11,16,14,14,9,6,9,13],[7,11,18,16,13,11,9,4],[6,6,11,16,14,9,2,2]];')
    edit(radio, 'if(o){const q=L.audioAssets("./"),ze=$e[V],he=q?.peek(ze);'
         'if(!he){q?.load(ze),O=g.now+160;return}const ue=M.createBufferSource();'
         'ue.buffer=he,ue.loop=!0,K=ue,ae=g.t%he.duration}else if(X==="water")',
         'if(X==="water")')
    edit(radio, 'K=yt[V][Math.floor(M)%8],ae=z?350:t?',
         'K=(o?$e:yt)[V][Math.floor(M)%8],ae=z?350:o?146.83*2**(K/12):t?')
    edit(radio, 'D=z?.28:t?Math.exp(-2.4*(M%1))', 'D=z?.28:t||o?Math.exp(-2.4*(M%1))')
