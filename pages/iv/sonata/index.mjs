import {album} from './score.mjs'
import {createAudio} from './audio.mjs'
import {sceneFor} from './scene.mjs'

const all=Object.keys(album)
let ctx, audio, error='', fixed='', scene=sceneFor(), panel, registered
let paused=false
try {paused=localStorage.getItem('hainan.sonata.pause')==='1'} catch {}
const live=()=>fixed || scene.track
const levels=()=>globalThis.__ivMix?.get() ?? {master:1,music:.55,ambient:.45}
const running=()=>ctx?.state==='running' && !error

function failed() {
  error='暂时无法播放，点播放重试'
  ctx?.close().catch(()=>{})
  audio=ctx=null
  render()
}
function unlock() {
  if (running() || document.hidden) return
  try {
    if (!ctx || ctx.state==='closed') {
      ctx=new (window.AudioContext || window.webkitAudioContext)()
      audio=createAudio(ctx)
    }
    error=''
    const attempt=ctx
    ctx.resume().then(tick,()=>{if(ctx===attempt) failed()})
  } catch { failed() }
}
for (const e of ['pointerdown','keydown','click']) addEventListener(e,event=>{
  if (event.isTrusted && !event.repeat && !error) unlock()
},true)
document.addEventListener('visibilitychange',()=>{
  if (!ctx) return
  if (document.hidden) ctx.suspend().catch(()=>{})
  else unlock()
})

function render() {
  if (!panel?.isConnected) return
  const now=live(), vol=levels(), on=running() && !paused
  const set=(key,v)=>{
    const el=panel.querySelector('[data-v="'+key+'"]')
    if (el.textContent!==v) el.textContent=v
  }
  set('track',album[now][0])
  set('info',album[now][1]+' · '+album[now][2]+' BPM')
  set('status',error || (!vol.master?'主音量已静音':!vol.music?'音乐已静音':on?'正在播放':paused?'已暂停':'点播放开启声音'))
  const play=panel.querySelector('[data-action="play"]')
  play.setAttribute('aria-label',on?'暂停':'播放')
  panel.querySelector('[data-action="auto"]').setAttribute('aria-pressed',String(!fixed))
  for (const button of panel.querySelectorAll('[data-song]')) button.setAttribute('aria-pressed',String(button.dataset.song===now))
  for (const slider of panel.querySelectorAll('input')) {
    const value=String(Math.round(vol[slider.name]*100))
    if (slider.value!==value) slider.value=value
    set(slider.name,value+'%')
  }
}

const svg=path=>'<svg aria-hidden="true" width="22" height="22" viewBox="0 0 24 24" fill="currentColor"><path d="'+path+'"/></svg>'
function mount(host) {
  if (panel?.parentNode===host) return
  panel=document.createElement('section')
  panel.id='iv-sonata'
  panel.innerHTML=`
    <header><button data-action="back" aria-label="返回手机">${svg('M15 4 7 12l8 8 1.6-1.6L10.2 12l6.4-6.4Z')}</button>
      <b>音乐</b><button data-action="auto">跟随场景</button></header>
    <div class="so-art">
      <svg aria-hidden="true" viewBox="0 0 320 132" width="100%">
        <rect width="320" height="132" fill="#ffbc89"/><circle cx="236" cy="56" r="31" fill="#fff3cd"/>
        <path fill="#ca7967" d="M0 79h12V60h14v21h7V49h7v30h14v-9h23v12h118V74h18v10h57v-8h8V60h9v13h13V59h20v52H0Z"/>
        <path fill="#358988" d="M0 87h320v45H0z"/>
        <path fill="#fbdba7" d="M203 89h66l-20 4h-30zm13 8h40l-11 3h-22zm-8 7h55l-22 3h-13zm12 9h29l-12 2z"/>
        <g stroke="#173d49" fill="none"><path stroke-width="5" d="M0 80Q160 68 320 81M97 98l7-76 6 74M178 90l5-51 5 54"/>
          <path d="M29 78 104 22l70 52M44 77l60-55 56 52M59 76l45-54 40 52M75 76l29-54 24 52M125 74l58-35 52 37M140 74l43-35 41 37M157 74l26-35 28 37"/></g>
        <path d="M0 105q37-9 80 4t92 6l-54 17H0Zm248 27q30-10 72-7v7Z" fill="#1a6067"/>
      </svg>
      <div><small>HAINAN ONLINE　/　OST</small><strong data-v="track"></strong><span data-v="info"></span></div>
    </div>
    <div class="so-controls">
      <button data-action="prev" aria-label="上一首">${svg('M4 4h3v16H4zM20 4 8 12l12 8Z')}</button>
      <button data-action="play">${svg('M7 3v18l14-9Z')}${svg('M5 4h5v16H5zM14 4h5v16h-5Z')}</button>
      <button data-action="next" aria-label="下一首">${svg('M17 4h3v16h-3zM4 4l12 8-12 8Z')}</button>
    </div>
    <div role="status" data-v="status"></div>
    ${[['music','音乐'],['ambient','环境声']].map(([name,text])=>`<label>${text}<input aria-label="${text}音量" type="range" name="${name}" min="0" max="100" step="1"><span data-v="${name}"></span></label>`).join('')}
    <nav aria-label="海口原声曲目">${all.map((id,i)=>`<button data-song="${id}"><small>${String(i+1).padStart(2,'0')}</small>${album[id][0]}<span>${album[id][1]}</span></button>`).join('')}</nav>`
  panel.addEventListener('input',e=>{
    const {name,valueAsNumber}=e.target
    if (['music','ambient'].includes(name)) globalThis.__ivMix?.set(name,valueAsNumber/100)
    tick()
  })
  panel.addEventListener('click',e=>{
    const button=e.target.closest('button')
    if (!button) return
    const {action,song}=button.dataset
    if (action==='back') return globalThis.__hi.civic.phone.back()
    if (action==='auto') fixed=''
    else {
      if (song) fixed=song
      else if (action!=='play') fixed=all[(all.indexOf(live())+all.length+(action==='prev'?-1:1))%all.length]
      paused=action==='play' && running() && !paused
      try {localStorage.setItem('hainan.sonata.pause',paused?'1':'0')} catch {}
      if (!paused) unlock()
    }
    tick()
  })
  host.replaceChildren(panel)
  host.scrollTop=0
  render()
}
function tick() {
  const hi=globalThis.__hi
  if (hi?.civic?.APPS && registered!==hi.civic) {
    registered=hi.civic
    registered.APPS.sonata={name:'音乐',icon:'sonata',need:()=>true,
      app:{mount,unmount(){panel?.remove();panel=null},back:()=>false}}
  }
  scene=sceneFor(hi?.state,globalThis.__fd,globalThis.__ivContext)
  if (running()) {
    try {audio.update(scene,live(),levels(),paused)} catch {failed()}
  }
  render()
}
const css=document.createElement('link')
css.rel='stylesheet'
css.href=new URL('./phone.css',import.meta.url).href
document.head.append(css)
globalThis.__sonata={get status(){return {scene:scene.track,track:live(),mode:fixed?'manual':'auto',state:ctx?.state??'locked',error,paused,steps:audio?.steps??0,...levels()}}}
setInterval(tick,180)
