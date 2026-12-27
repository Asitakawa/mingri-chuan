// Small original scores, rendered locally with soft bell harmonics and a stream of filtered noise.
const songs = [
  { beat: 0.68, keys: [50,57,66,69,73,69,66,0, 47,54,62,66,71,66,62,0,
                       43,50,59,62,69,67,66,62, 45,52,61,64,69,64,61,0,
                       50,57,62,66,71,69,66,62, 42,49,57,61,66,64,61,0,
                       43,50,59,62,66,62,59,57, 45,52,61,64,62,0,0,0] },
  { beat: 0.53, keys: [48,55,62,64,67,64,62,0, 45,52,60,64,69,67,64,0,
                       41,48,57,60,65,67,69,64, 43,50,59,62,67,0,62,0,
                       48,55,64,67,72,67,64,62, 45,52,60,64,67,64,60,0,
                       41,48,57,60,64,65,67,64, 43,50,62,59,60,0,0,0] }
]

function compose(context: AudioContext, score: typeof songs[number]) {
  const rate = 22050
  const result = context.createBuffer(1, Math.floor(rate * score.beat * score.keys.length), rate)
  const samples = result.getChannelData(0)
  score.keys.forEach((key, step) => {
    if (!key) return
    const start = Math.floor(step * score.beat * rate)
    const frequency = 440 * Math.pow(2, (key - 69) / 12)
    const bass = step % 8 === 0
    for (let i = 0; i < 4 * rate; i++) {
      const t = i / rate
      const phase = 2 * Math.PI * frequency * t
      const envelope = (1 - Math.exp(-52 * t)) * Math.exp(-(bass ? 1.55 : 2.2) * t)
      const wave = Math.sin(phase) + Math.sin(2.003 * phase) * .24 + Math.sin(3 * phase) * .055
      const index = (start + i) % samples.length
      samples[index] = samples[index]! + envelope * wave * (bass ? .14 : .17)
    }
  })
  return result
}

function breeze(context: AudioContext) {
  const rate = 22050
  const noise = context.createBuffer(2, rate * 13, rate)
  for (let channel = 0; channel < 2; channel++) {
    let last = 0
    const samples = noise.getChannelData(channel)
    for (let i = 0; i < samples.length; i++) {
      const angle = 2 * Math.PI * i / samples.length
      last = (last + .035 * (Math.random() * 2 - 1)) / 1.035
      const swell = .4 + .19 * Math.sin(2 * angle) + .12 * Math.sin(5 * angle + channel * .5)
      samples[i] = last * swell * Math.min(i / 1600, (samples.length - i) / 1600, 1)
    }
  }
  return noise
}

export function riverAudio() {
  const ctx = new AudioContext()
  const main = ctx.createGain()
  main.gain.value = 0
  main.connect(ctx.destination)
  const wind = ctx.createGain()
  const music = ctx.createGain()
  music.connect(main)
  wind.connect(main)
  function loop(buffer: AudioBuffer, into: GainNode) {
    const source = ctx.createBufferSource()
    source.buffer = buffer
    source.loop = true
    source.connect(into)
    source.start()
    return source
  }
  let current = -1
  let notes: AudioBufferSourceNode | undefined
  const air = loop(breeze(ctx), wind)
  function set(volume: number, ambient: boolean, track: number) {
    if (current !== track) {
      notes?.stop()
      notes?.disconnect()
      notes = track < 0 ? undefined : loop(compose(ctx, songs[track]!), music)
      current = track
    }
    main.gain.setTargetAtTime(volume, ctx.currentTime, .045)
    wind.gain.setTargetAtTime(ambient ? .9 : 0, ctx.currentTime, .08)
  }
  return {
    set,
    resume: () => ctx.resume(),
    pause: () => ctx.suspend(),
    async close() {
      air.stop()
      notes?.stop()
      await ctx.close()
    }
  }
}
