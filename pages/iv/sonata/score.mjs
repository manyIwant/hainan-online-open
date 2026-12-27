// Original Hainan Online score. Durations use eighth notes, pitch in MIDI units.
// One eight-bar call/response, then a thinner reprise with an octave answer.
export const album = {
  title: ['海口来信', '海口主题', 89, 'glass', 1, 0],
  dawn: ['晨光落在窗沿', '新市民', 67, 'felt', 0, 2],
  day: ['穿过椰林', '城市漫游', 99, 'wood', 2, 0],
  coast: ['越过海峡的风', '世纪大桥 · 滨海', 92, 'air', 1, 5],
  arcade: ['廊下茶香', '骑楼老街', 81, 'string', 1, -2],
  lane: ['巷口午后', '住宅街区', 75, 'wood', 0, -5],
  shops: ['国贸一刻', '商业区', 111, 'glass', 3, 3],
  night: ['尾灯如潮', '夜间驾驶', 96, 'neon', 2, -5],
  rain: ['玻璃上的雨', '雨天', 63, 'felt', 0, -2],
  home: ['留灯的人', '归家', 71, 'felt', 0, -5],
  tension: ['逆风赶路', '紧张时刻', 122, 'neon', 3, 0],
}
const chords = [
  [43,54,57,59,62],[38,54,57,61,64],[42,52,57,61,64],[35,54,57,61,62],
  [40,55,59,62,66],[45,55,59,61,64],[38,54,57,59,64],[38,54,57,61,62],
]
const melody = [
  [[0,71,2],[2,76,1],[3,74,3],[7,69,1]],
  [[0,66,3],[4,69,1],[5,73,2]],
  [[1,69,1],[2,76,2],[4,73,3]],
  [[0,74,4],[5,71,1],[6,66,2]],
  [[0,67,2],[2,71,1],[3,78,3],[6,76,2]],
  [[1,73,2],[3,71,2],[6,69,1],[7,64,1]],
  [[0,66,3],[4,71,1],[5,76,1],[6,74,2]],
  [[0,69,3],[4,62,3]],
]
const timbres = {
  felt: [[1,1],[2,.18],[3.01,.065]], wood: [[1,1],[3.94,.16]],
  string: [[1,1],[2,.32],[3,.15],[4.03,.065]], air: [[1,1],[1.005,.44],[2,.1]],
  glass: [[1,1],[2,.19],[5,.07]], neon: [[1,1],[.5,.32],[1.997,.21]],
}
const hz = n => 440 * 2 ** ((n - 69) / 12)

export function phrase(ctx, out, noise, id, index, time) {
  const [,,bpm,voice,beat,key] = album[id]
  const bar = Math.floor(index / 8) % 8, step = index % 8, repeat = index % 128 >= 64
  const eighth = 30 / bpm
  const offset = id === 'tension' || id === 'night' ? 3 : id === 'rain' ? 4 : 0
  const line = (bar + offset) % 8, chord = chords[line]
  const start = time + (step % 2 && ['arcade','day','lane'].includes(id) ? .038 : 0)
  function note(pitch, length, level, partials = [[1,1]], attack = .009, delay = 0) {
    const t = start + delay
    for (const [ratio,scale] of partials) {
      const osc = ctx.createOscillator(), env = ctx.createGain()
      const duration = length * eighth * (ratio > 1.1 ? .45 : 1)
      osc.frequency.value = hz(pitch + key) * ratio
      env.gain.setValueAtTime(0,t)
      env.gain.linearRampToValueAtTime(level*scale,t+attack)
      env.gain.exponentialRampToValueAtTime(.00004,t+duration)
      osc.connect(env).connect(out)
      osc.start(t)
      osc.stop(t+duration+.02)
    }
  }
  if (!step) {
    note(chord[0], 8, .09, [[1,1],[2,.12]], .027)
    chord.slice(1).forEach((pitch,i) => note(pitch, 10, .032, undefined, .18, i*.033))
  }
  if (step === 5 && beat >= 2) note(chord[0]+12, 3, .06)
  if ((step === 3 || step === 6) && beat || (repeat && step === 2)) {
    note(chord[step === 6 ? 2 : 4], 3.5, .036, timbres.wood)
  }
  for (const [pos,pitch,duration] of melody[line]) {
    if (pos !== step || (repeat && bar % 2 && pos > 2)) continue
    const rise = repeat && bar % 2 === 0 ? -12 : 0
    if (id === 'arcade' && duration >= 3) note(pitch + rise - 2, .6, .042)
    note(pitch + rise, duration + (voice === 'felt' ? 3 : 1.5), .102,
      timbres[voice], voice === 'air' ? .12 : .007, id === 'arcade' ? .05 : 0)
  }
  if (!beat || (repeat && bar === 7)) return
  if (!step || (step === 4 && beat >= 2) || (beat === 3 && step % 2 === 0)) {
    const drum = ctx.createOscillator(), gain = ctx.createGain()
    drum.frequency.setValueAtTime(122,start)
    drum.frequency.exponentialRampToValueAtTime(48,start+.09)
    gain.gain.setValueAtTime(.043*beat,start)
    gain.gain.exponentialRampToValueAtTime(.0001,start+.25)
    drum.connect(gain).connect(out)
    drum.start(start)
    drum.stop(start+.26)
  }
  if (step % 2 || step === 6) {
    const hit = ctx.createBufferSource(), gain = ctx.createGain(), filter = ctx.createBiquadFilter()
    hit.buffer = noise
    filter.type = 'highpass'
    filter.frequency.value = step === 6 ? 1900 : 6500
    gain.gain.setValueAtTime(.009*beat,start)
    gain.gain.exponentialRampToValueAtTime(.0001,start+(step===6?.18:.09))
    hit.connect(filter).connect(gain).connect(out)
    hit.start(start, step*.15, .2)
  }
}
