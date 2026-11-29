// 音效（WebAudio 现场合成，不用音频文件）和震动
(function (root) {
  'use strict';
  let ac = null, master = null, noiseBuf = null;
  let on = true, vibeOn = true, voices = 0, bus = null;   // bus：当前这个声音的音量节点
  const last = {};     // 每种声音上次播放的时间，限频
  const loops = {};    // 持续音：name → { stop, seen }

  function ensure() {
    if (ac) return ac;
    const AC = root.AudioContext || root.webkitAudioContext;
    if (!AC) return null;
    ac = new AC();
    const comp = ac.createDynamicsCompressor();
    comp.threshold.value = -16; comp.ratio.value = 6;
    master = ac.createGain(); master.gain.value = 0.55;
    master.connect(comp); comp.connect(ac.destination);
    noiseBuf = ac.createBuffer(1, ac.sampleRate, ac.sampleRate);
    const d = noiseBuf.getChannelData(0);
    for (let i = 0; i < d.length; i++) d[i] = Math.random() * 2 - 1;
    return ac;
  }
  // 手机浏览器要在点击里解锁
  function unlock() {
    if (!on) return;
    const c = ensure();
    if (c && c.state === 'suspended') c.resume();
  }

  // 失真曲线（BOSS 吼叫、尖叫）
  let distCurve = null;
  function shaper() {
    if (!distCurve) {
      distCurve = new Float32Array(1024);
      for (let i = 0; i < 1024; i++) { const x = i / 1023 * 2 - 1; distCurve[i] = Math.tanh(x * 4); }
    }
    const w = ac.createWaveShaper(); w.curve = distCurve; return w;
  }
  // 噼啪声的采样（燃烧、火堆）：稀疏的小爆音
  let crackleBuf = null;
  function crackle() {
    if (crackleBuf) return crackleBuf;
    const n = ac.sampleRate * 2;
    crackleBuf = ac.createBuffer(1, n, ac.sampleRate);
    const d = crackleBuf.getChannelData(0);
    for (let i = 0; i < 70; i++) {
      const at = (Math.random() * (n - 800)) | 0, len = 60 + ((Math.random() * 500) | 0), amp = 0.2 + Math.random() * 0.8;
      for (let j = 0; j < len; j++) d[at + j] += (Math.random() * 2 - 1) * amp * Math.exp(-j / (len * 0.25));
    }
    return crackleBuf;
  }

  function env(g, t, a, dur, peak) {
    g.gain.setValueAtTime(0.0001, t);
    g.gain.exponentialRampToValueAtTime(peak, t + a);
    g.gain.exponentialRampToValueAtTime(0.0001, t + dur);
  }
  function done(node, end) { voices++; node.onended = () => { voices--; }; node.stop(end + 0.05); }

  // 噪声：滤波器从 f0 扫到 f1
  function noise(o) {
    const t = ac.currentTime + (o.at || 0), dur = o.dur;
    const src = ac.createBufferSource(); src.buffer = noiseBuf; src.loop = true;
    src.playbackRate.value = o.rate || 1;
    const f = ac.createBiquadFilter(); f.type = o.type || 'lowpass'; f.Q.value = o.q || 0.8;
    f.frequency.setValueAtTime(o.f0, t);
    if (o.f1) f.frequency.exponentialRampToValueAtTime(o.f1, t + dur);
    const g = ac.createGain(); env(g, t, o.a || 0.004, dur, o.gain);
    src.connect(f);
    if (o.am) {                         // 调幅：翅膀扑打、咕噜声
      const am = ac.createGain(); am.gain.value = 0.5;
      const lfo = ac.createOscillator(), lg = ac.createGain(); lfo.type = o.amType || 'sine'; lfo.frequency.value = o.am; lg.gain.value = 0.5;
      lfo.connect(lg); lg.connect(am.gain); f.connect(am); am.connect(g);
      lfo.start(t); lfo.stop(t + dur + 0.05);
    } else f.connect(g);
    g.connect(bus);
    src.start(t, Math.random() * 0.5); done(src, t + dur);
  }
  // 振荡器：频率从 f0 滑到 f1
  function tone(o) {
    const t = ac.currentTime + (o.at || 0), dur = o.dur;
    const os = ac.createOscillator(); os.type = o.type || 'sine';
    os.frequency.setValueAtTime(o.f0, t);
    if (o.f1) os.frequency.exponentialRampToValueAtTime(o.f1, t + dur);
    const g = ac.createGain(); env(g, t, o.a || 0.003, dur, o.gain);
    os.connect(g); g.connect(bus);
    os.start(t); done(os, t + dur);
  }
  // 嗓音：锯齿波 + 颤音，过几个共振峰带通（僵尸低吼、狗叫、尖叫）
  function voice(o) {
    const t = ac.currentTime + (o.at || 0), dur = o.dur;
    const os = ac.createOscillator(); os.type = o.type || 'sawtooth';
    os.frequency.setValueAtTime(o.f0, t);
    if (o.f1) os.frequency.exponentialRampToValueAtTime(o.f1, t + dur);
    const lfo = ac.createOscillator(), lg = ac.createGain();
    lfo.frequency.value = o.vib || 6; lg.gain.value = o.vibAmt !== undefined ? o.vibAmt : o.f0 * 0.05;
    lfo.connect(lg); lg.connect(os.frequency);
    const g = ac.createGain(); env(g, t, o.a || 0.04, dur, o.gain);
    let src = os;
    if (o.dist) { const w = shaper(); os.connect(w); src = w; }
    for (const [f, q, k] of (o.formants || [[600, 4]])) {
      const b = ac.createBiquadFilter(); b.type = 'bandpass'; b.Q.value = q;
      b.frequency.setValueAtTime(f, t);
      if (o.fs) b.frequency.exponentialRampToValueAtTime(f * o.fs, t + dur);
      const bg = ac.createGain(); bg.gain.value = k || 1;
      src.connect(b); b.connect(bg); bg.connect(g);
    }
    g.connect(bus);
    os.start(t); lfo.start(t); lfo.stop(t + dur + 0.05); done(os, t + dur);
  }
  // 频率按折线走的振荡器（警报）
  function sweep(o) {
    const t = ac.currentTime + (o.at || 0), dur = o.pts[o.pts.length - 1][0];
    const os = ac.createOscillator(); os.type = o.type || 'sawtooth';
    os.frequency.setValueAtTime(o.pts[0][1], t);
    for (const [tt, f] of o.pts.slice(1)) os.frequency.linearRampToValueAtTime(f, t + tt);
    const f = ac.createBiquadFilter(); f.type = 'lowpass'; f.frequency.value = o.lp || 2000;
    const g = ac.createGain(); env(g, t, o.a || 0.15, dur, o.gain);
    os.connect(f); f.connect(g); g.connect(bus);
    os.start(t); done(os, t + dur);
  }
  const vr = (x, k) => x * (1 + (Math.random() - 0.5) * (k || 0.12));
  const rnd = (a, b) => a + Math.random() * (b - a);

  // ---------------------------------------------------------------- 声音表：[最短间隔秒, 音量倍率, 函数]
  const SFX = {
    shot_rifle: [0.03, 10.7, () => { noise({ type: 'bandpass', f0: vr(2200), f1: 500, q: 0.9, dur: 0.1, gain: 0.32 }); tone({ type: 'square', f0: vr(170), f1: 55, dur: 0.06, gain: 0.1 }); }],
    shot_shotgun: [0.05, 4.2, () => { noise({ f0: 4000, f1: 250, dur: 0.28, gain: 0.6 }); tone({ f0: 110, f1: 38, dur: 0.18, gain: 0.45 }); }],
    shot_sniper: [0.05, 4.3, () => { noise({ type: 'highpass', f0: 2600, dur: 0.05, gain: 0.5 }); noise({ f0: 1200, f1: 160, dur: 0.55, gain: 0.22, a: 0.01 }); tone({ f0: 95, f1: 36, dur: 0.22, gain: 0.4 }); }],
    shot_gatling: [0.055, 22.2, () => { noise({ type: 'bandpass', f0: vr(2600, 0.2), f1: 1100, q: 1.2, dur: 0.045, gain: 0.22 }); }],
    shot_rail: [0.1, 1.7, () => { tone({ type: 'sawtooth', f0: 220, f1: 1800, dur: 0.12, gain: 0.07 }); noise({ type: 'highpass', f0: 3000, dur: 0.3, gain: 0.3, at: 0.1 }); tone({ type: 'square', f0: 1500, f1: 120, dur: 0.3, gain: 0.12, at: 0.1 }); }],
    heli_gun: [0.06, 14, () => { noise({ type: 'bandpass', f0: vr(1500, 0.2), f1: 700, q: 1, dur: 0.05, gain: 0.14 }); }],
    boom: [0.05, 3.9, (k) => { const s = Math.min(1.6, Math.max(0.5, k || 1)); noise({ f0: 1400, f1: 70, dur: 0.5 + 0.5 * s, gain: 0.45 + 0.25 * s }); tone({ f0: vr(75), f1: 28, dur: 0.35 + 0.3 * s, gain: 0.5 * s }); }],
    boom_small: [0.06, 10.0, () => { noise({ f0: 1800, f1: 200, dur: 0.22, gain: 0.22 }); }],
    gas: [0.15, 4.0, () => { noise({ type: 'bandpass', f0: 900, f1: 300, q: 0.6, dur: 0.9, gain: 0.25, a: 0.08 }); }],
    splash: [0.1, 10.0, () => { noise({ type: 'bandpass', f0: 1200, f1: 400, q: 0.7, dur: 0.35, gain: 0.25 }); }],
    heal: [0.3, 4.3, () => { [660, 880, 1100].forEach((f, i) => tone({ type: 'triangle', f0: f, dur: 0.25, gain: 0.08, at: i * 0.06 })); }],
    zap: [0.06, 11.1, () => { noise({ type: 'bandpass', f0: 3800, f1: 1600, q: 2, dur: 0.2, gain: 0.3 }); tone({ type: 'square', f0: vr(70), f1: 140, dur: 0.22, gain: 0.08 }); }],
    chain: [0.08, 20.0, () => { noise({ type: 'bandpass', f0: 5000, q: 3, dur: 0.08, gain: 0.12 }); }],
    ice: [0.08, 5.5, () => { noise({ type: 'highpass', f0: 4500, dur: 0.4, gain: 0.22 }); tone({ type: 'triangle', f0: vr(1800), f1: 2600, dur: 0.3, gain: 0.06 }); tone({ type: 'sine', f0: vr(2900), f1: 3600, dur: 0.25, gain: 0.04, at: 0.05 }); }],
    laser: [0.06, 20.0, () => { tone({ type: 'square', f0: vr(1500), f1: 450, dur: 0.07, gain: 0.04 }); }],
    spit: [0.12, 37.5, () => { noise({ type: 'bandpass', f0: 700, f1: 1500, q: 1.5, dur: 0.15, gain: 0.12 }); }],
    death: [0.045, 30.0, () => { noise({ type: 'bandpass', f0: vr(520, 0.3), f1: 180, q: 1.4, dur: 0.14, gain: 0.16 }); }],
    wall: [0.12, 6.4, (k) => { noise({ f0: 500, f1: 90, dur: 0.18, gain: 0.25 + 0.2 * Math.min(1, k || 0) }); tone({ f0: 85, f1: 48, dur: 0.14, gain: 0.3 }); }],
    jet: [0.5, 4.7, () => { noise({ type: 'bandpass', f0: 400, f1: 2200, q: 0.7, dur: 1.2, gain: 0.25, a: 0.4 }); }],
    launch: [0.08, 8.3, () => { noise({ f0: 600, f1: 2000, dur: 0.18, gain: 0.15 }); tone({ f0: 160, f1: 90, dur: 0.12, gain: 0.15 }); }],
    cannon: [0.2, 4.4, () => { noise({ f0: 2200, f1: 120, dur: 0.45, gain: 0.5 }); tone({ f0: 70, f1: 30, dur: 0.4, gain: 0.6 }); }],
    engine: [0.5, 7.0, () => { tone({ type: 'sawtooth', f0: 55, f1: 95, dur: 0.8, gain: 0.12, a: 0.05 }); noise({ f0: 300, f1: 600, dur: 0.8, gain: 0.15, a: 0.05 }); }],
    levelup: [0.3, 4.2, () => { [523, 659, 784, 1047].forEach((f, i) => tone({ type: 'triangle', f0: f, dur: 0.18, gain: 0.12, at: i * 0.07 })); }],
    pick: [0.05, 21.4, () => { tone({ type: 'square', f0: 900, f1: 1300, dur: 0.05, gain: 0.06 }); }],
    win: [1, 4.8, () => { [523, 659, 784, 1047, 1319].forEach((f, i) => tone({ type: 'triangle', f0: f, dur: 0.35, gain: 0.13, at: i * 0.11 })); }],
    lose: [1, 7.3, () => { [392, 330, 262, 196].forEach((f, i) => tone({ type: 'sawtooth', f0: f, f1: f * 0.94, dur: 0.4, gain: 0.07, at: i * 0.18 })); }],

    // ---------- 界面 ----------
    ui_click: [0.04, 7.1, () => { noise({ type: 'highpass', f0: 2600, dur: 0.03, gain: 0.3 }); tone({ type: 'square', f0: 2100, f1: 1500, dur: 0.025, gain: 0.05 }); }],
    ui_tab: [0.05, 3.9, () => { tone({ type: 'triangle', f0: 330, f1: 190, dur: 0.08, gain: 0.3 }); noise({ type: 'bandpass', f0: 1900, q: 2, dur: 0.05, gain: 0.25 }); }],
    ui_deny: [0.15, 9.3, () => { tone({ type: 'square', f0: 150, dur: 0.08, gain: 0.08 }); tone({ type: 'square', f0: 140, dur: 0.1, gain: 0.08, at: 0.11 }); }],
    ui_up: [0.08, 6.4, () => {      // 棘轮咔咔 + 上扬的叮
      for (let i = 0; i < 3; i++) noise({ type: 'bandpass', f0: 2800 + i * 450, q: 5, dur: 0.025, gain: 0.35, at: i * 0.035 });
      tone({ type: 'triangle', f0: 784, dur: 0.12, gain: 0.12, at: 0.1 }); tone({ type: 'triangle', f0: 1175, dur: 0.24, gain: 0.12, at: 0.17 });
    }],
    ui_claim: [0.15, 9.7, () => {   // 一把硬币
      for (let i = 0; i < 7; i++) { const f = rnd(2100, 3600); tone({ type: 'triangle', f0: f, f1: f * 0.98, dur: 0.1, gain: 0.07, at: i * 0.04 + Math.random() * 0.02 }); }
      noise({ type: 'highpass', f0: 6000, dur: 0.35, gain: 0.05 });
    }],
    ui_equip: [0.1, 3.5, () => {    // 金属扣上
      noise({ type: 'bandpass', f0: 2400, q: 6, dur: 0.12, gain: 0.35 });
      tone({ type: 'triangle', f0: 1350, f1: 1320, dur: 0.2, gain: 0.07 }); tone({ type: 'triangle', f0: 2030, dur: 0.12, gain: 0.04 });
      tone({ f0: 150, f1: 80, dur: 0.08, gain: 0.3 });
    }],
    ui_salvage: [0.12, 4.7, () => { for (let i = 0; i < 4; i++) noise({ type: 'bandpass', f0: rnd(500, 1300), f1: 250, q: 1.5, dur: 0.09, gain: 0.3, at: i * 0.05 }); tone({ f0: 110, f1: 60, dur: 0.12, gain: 0.25 }); }],
    ui_start: [0.4, 2.8, () => {    // 拉枪栓 + 低沉一声
      noise({ type: 'bandpass', f0: 2200, q: 3, dur: 0.04, gain: 0.4 }); noise({ type: 'bandpass', f0: 1600, q: 3, dur: 0.05, gain: 0.45, at: 0.12 });
      noise({ f0: 900, f1: 120, dur: 0.55, gain: 0.35, at: 0.22 }); tone({ f0: 72, f1: 38, dur: 0.5, gain: 0.55, at: 0.22 });
    }],
    ui_open: [0.1, 17.0, () => { noise({ type: 'bandpass', f0: 300, f1: 1400, q: 0.8, dur: 0.16, gain: 0.25, a: 0.06 }); }],
    coin_tick: [0.035, 22.4, () => { tone({ type: 'triangle', f0: vr(2500, 0.08), dur: 0.035, gain: 0.08 }); }],
    card_flip: [0.03, 13.6, () => { noise({ type: 'bandpass', f0: vr(2600), f1: 1100, q: 1.2, dur: 0.07, gain: 0.3 }); }],
    stamp: [0.3, 1.4, () => { tone({ f0: 130, f1: 48, dur: 0.22, gain: 0.6 }); noise({ f0: 700, f1: 120, dur: 0.18, gain: 0.3 }); }],
    box_shake: [0.5, 7.3, () => { for (let i = 0; i < 5; i++) { noise({ type: 'bandpass', f0: rnd(600, 1100), q: 3, dur: 0.06, gain: 0.35, at: i * 0.11 }); tone({ type: 'triangle', f0: rnd(180, 240), dur: 0.06, gain: 0.15, at: i * 0.11 }); } }],
    box_open: [0.3, 3.5, (k) => {   // k = 最好的品质 0~4
      const r = Math.max(0, Math.min(4, k | 0));
      noise({ type: 'bandpass', f0: 400, f1: 3000, q: 0.7, dur: 0.3, gain: 0.3, a: 0.1 });
      tone({ f0: 90, f1: 45, dur: 0.3, gain: 0.4 });
      const notes = [523, 659, 784, 1047, 1319, 1568].slice(0, 2 + r);
      notes.forEach((f, i) => tone({ type: 'triangle', f0: f, dur: 0.3 + r * 0.08, gain: 0.1, at: 0.12 + i * 0.07 }));
      if (r >= 3) for (let i = 0; i < 10; i++) tone({ type: 'sine', f0: rnd(2500, 5000), dur: 0.12, gain: 0.035, at: 0.3 + i * 0.05 });
      if (r >= 4) { [523, 659, 784].forEach(f => tone({ type: 'sawtooth', f0: f, dur: 1.1, gain: 0.035, a: 0.05, at: 0.55 })); tone({ f0: 60, f1: 35, dur: 0.8, gain: 0.5, at: 0.5 }); }
    }],
    wave: [0.5, 2.0, () => {        // 鼓 + 短促铜管
      tone({ f0: 95, f1: 45, dur: 0.35, gain: 0.55 }); noise({ f0: 2500, f1: 500, dur: 0.15, gain: 0.2 });
      voice({ f0: 196, dur: 0.38, gain: 0.25, a: 0.02, vib: 5, vibAmt: 1.5, formants: [[700, 2], [1300, 3, 0.5]] });
    }],
    wave_big: [0.5, 2.1, () => {
      tone({ f0: 95, f1: 45, dur: 0.35, gain: 0.55 }); tone({ f0: 95, f1: 45, dur: 0.35, gain: 0.55, at: 0.22 });
      voice({ f0: 196, dur: 0.22, gain: 0.25, a: 0.02, vib: 5, vibAmt: 1.5, formants: [[700, 2], [1300, 3, 0.5]] });
      voice({ f0: 262, dur: 0.5, gain: 0.25, a: 0.02, vib: 5, vibAmt: 2, formants: [[800, 2], [1500, 3, 0.5]], at: 0.22 });
    }],
    siren: [3, 2.2, () => {         // 防空警报两声 + 重鼓
      sweep({ pts: [[0, 300], [0.7, 720], [1.0, 720], [1.5, 420], [1.9, 720], [2.2, 720], [2.8, 300]], gain: 0.22, lp: 1600 });
      sweep({ pts: [[0, 302], [0.7, 726], [1.0, 726], [1.5, 423], [1.9, 726], [2.2, 726], [2.8, 302]], gain: 0.16, lp: 1600, type: 'square' });
      for (let i = 0; i < 4; i++) tone({ f0: 80, f1: 38, dur: 0.4, gain: 0.6, at: i * 0.55 });
    }],
    heartbeat: [0.7, 2.4, () => { tone({ f0: 62, f1: 40, dur: 0.13, gain: 0.7 }); tone({ f0: 56, f1: 36, dur: 0.15, gain: 0.5, at: 0.17 }); }],

    // ---------- 怪 ----------
    z_walker: [0.5, 10.4, () => voice({ f0: vr(95, 0.3), f1: vr(72, 0.2), dur: rnd(0.6, 1.0), gain: 0.3, vib: 5, vibAmt: 6, a: 0.12, formants: [[vr(480), 5], [vr(1050), 6, 0.5]], fs: 0.85 })],
    z_runner: [0.5, 10.8, () => voice({ f0: vr(320, 0.2), f1: 190, dur: 0.42, gain: 0.22, vib: 11, vibAmt: 25, a: 0.02, dist: true, formants: [[1300, 4], [2500, 5, 0.5]] })],
    z_dog: [0.35, 8.2, () => { for (let i = 0; i < 2; i++) { voice({ f0: vr(460), f1: 270, dur: 0.1, gain: 0.35, a: 0.005, vibAmt: 0, formants: [[900, 3], [1900, 4, 0.6]], at: i * 0.17 }); noise({ type: 'bandpass', f0: 1300, q: 1.5, dur: 0.07, gain: 0.12, at: i * 0.17 }); } }],
    z_bloater: [0.8, 7.7, () => { noise({ f0: 380, dur: 0.8, gain: 0.35, am: 13, a: 0.08 }); tone({ f0: 58, f1: 44, dur: 0.75, gain: 0.25, a: 0.1 }); }],
    z_flyer: [0.6, 9.8, () => { noise({ type: 'bandpass', f0: 520, q: 0.8, dur: 0.55, gain: 0.35, am: 14, amType: 'square' }); voice({ f0: 950, f1: 1350, dur: 0.24, gain: 0.08, vib: 24, vibAmt: 70, formants: [[2500, 3]], at: 0.1 }); }],
    z_rammer: [0.6, 7.6, () => voice({ f0: 78, f1: 130, dur: 0.65, gain: 0.3, dist: true, vib: 7, vibAmt: 5, a: 0.05, formants: [[550, 3], [1300, 4, 0.5]] })],
    z_drowner: [0.6, 7.4, () => { noise({ type: 'bandpass', f0: 1100, f1: 350, q: 0.8, dur: 0.4, gain: 0.3 }); noise({ f0: 300, dur: 0.6, gain: 0.25, am: 9, at: 0.15 }); }],
    z_toxic: [0.7, 4.7, () => { noise({ type: 'highpass', f0: 3200, dur: 0.5, gain: 0.12, a: 0.06 }); for (let i = 0; i < 3; i++) tone({ f0: rnd(260, 380), f1: rnd(500, 700), dur: 0.05, gain: 0.15, at: 0.1 + i * 0.12 }); }],
    z_spitter: [0.7, 28.9, () => { for (let i = 0; i < 3; i++) noise({ type: 'bandpass', f0: rnd(500, 800), q: 2, dur: 0.08, gain: 0.3, at: i * 0.12 }); }],
    clang: [0.07, 5.6, () => { tone({ type: 'triangle', f0: vr(1900, 0.1), dur: 0.15, gain: 0.08 }); tone({ type: 'triangle', f0: vr(2750, 0.1), dur: 0.1, gain: 0.05 }); noise({ type: 'bandpass', f0: 3500, q: 5, dur: 0.05, gain: 0.18 }); }],
    boss_roar: [1.5, 3.6, () => {
      voice({ f0: 62, f1: 42, dur: 1.7, gain: 0.5, a: 0.15, vib: 4, vibAmt: 4, dist: true, formants: [[350, 2], [820, 3, 0.6], [1600, 4, 0.3]], fs: 0.8 });
      noise({ f0: 900, f1: 200, dur: 1.5, gain: 0.2, a: 0.25 }); tone({ f0: 46, f1: 30, dur: 1.6, gain: 0.45, a: 0.1 });
    }],
    boss_step: [0.35, 2.8, () => { tone({ f0: 55, f1: 32, dur: 0.24, gain: 0.55 }); noise({ f0: 320, f1: 80, dur: 0.2, gain: 0.15 }); }],
    boss_die: [1, 3.4, () => {
      voice({ f0: 90, f1: 34, dur: 1.4, gain: 0.45, a: 0.05, vib: 5, vibAmt: 6, dist: true, formants: [[420, 2], [900, 3, 0.5]], fs: 0.6 });
      tone({ f0: 70, f1: 28, dur: 1.0, gain: 0.6, at: 0.5 }); noise({ f0: 1200, f1: 80, dur: 1.0, gain: 0.35, at: 0.5 });
    }],
    death_blast: [0.06, 5.4, () => { noise({ f0: 1300, f1: 180, dur: 0.3, gain: 0.3 }); noise({ type: 'bandpass', f0: 600, q: 1, dur: 0.15, gain: 0.2, am: 30 }); }],
    death_ice: [0.06, 2.1, () => { noise({ type: 'highpass', f0: 5000, dur: 0.25, gain: 0.25 }); for (let i = 0; i < 4; i++) tone({ type: 'triangle', f0: rnd(2800, 5200), dur: 0.08, gain: 0.04, at: i * 0.03 }); }],
    death_burn: [0.08, 3.3, () => { noise({ type: 'highpass', f0: 2500, dur: 0.5, gain: 0.12, a: 0.03 }); voice({ f0: vr(150), f1: 90, dur: 0.35, gain: 0.12, a: 0.02, formants: [[700, 4]] }); }],
    death_big: [0.2, 4.4, () => { voice({ f0: vr(110), f1: 48, dur: 0.9, gain: 0.35, a: 0.03, vib: 6, vibAmt: 5, formants: [[500, 3], [1000, 4, 0.5]], fs: 0.7 }); tone({ f0: 70, f1: 35, dur: 0.3, gain: 0.45, at: 0.4 }); }],

    // ---------- 攻城 ----------
    st_hit: [0.09, 4.0, () => { noise({ type: 'bandpass', f0: vr(900, 0.25), f1: 300, q: 1.1, dur: 0.12, gain: 0.3 }); tone({ type: 'triangle', f0: vr(140), f1: 80, dur: 0.08, gain: 0.2 }); }],
    st_hit_flesh: [0.1, 18, () => { noise({ type: 'bandpass', f0: vr(650, 0.3), f1: 220, q: 1.3, dur: 0.14, gain: 0.3, am: 38 }); }],
    st_ram: [0.4, 3.8, () => {        // 车头顶路障：咚 + 金属刮擦
      tone({ f0: 62, f1: 40, dur: 0.25, gain: 0.5 }); noise({ f0: 700, f1: 150, dur: 0.22, gain: 0.3 });
      noise({ type: 'bandpass', f0: 1700, f1: 1200, q: 3, dur: 0.3, gain: 0.12, at: 0.03 });
    }],
    st_break: [0.3, 2.3, () => {      // 路障塌：一声闷响 + 一串碎石 + 铁皮哐啷
      tone({ f0: 70, f1: 32, dur: 0.6, gain: 0.55 }); noise({ f0: 1200, f1: 90, dur: 0.9, gain: 0.4 });
      for (let i = 0; i < 9; i++) noise({ type: 'bandpass', f0: rnd(700, 2400), q: 2, dur: rnd(0.04, 0.09), gain: rnd(0.15, 0.35), at: 0.08 + i * rnd(0.04, 0.09) });
      tone({ type: 'triangle', f0: rnd(620, 760), f1: 560, dur: 0.35, gain: 0.06, at: 0.2 }); tone({ type: 'triangle', f0: rnd(1150, 1350), dur: 0.25, gain: 0.04, at: 0.22 });
    }],
    nest_spit: [0.25, 2.3, () => {    // 尸巢吐怪：咕噜一声喷出来
      noise({ f0: 320, dur: 0.3, gain: 0.3, am: 16, a: 0.05 });
      tone({ f0: 210, f1: 90, dur: 0.18, gain: 0.25, at: 0.18 }); noise({ type: 'bandpass', f0: 900, f1: 400, q: 1.2, dur: 0.2, gain: 0.25, at: 0.2 });
    }],
    nest_burst: [0.2, 2.2, () => {    // 尸巢瘪掉：湿漉漉地炸开 + 泄气的低吼
      noise({ f0: 1500, f1: 120, dur: 0.5, gain: 0.45 }); tone({ f0: 90, f1: 38, dur: 0.4, gain: 0.4 });
      voice({ f0: 75, f1: 45, dur: 0.6, gain: 0.25, a: 0.02, vib: 7, vibAmt: 5, formants: [[380, 3], [800, 4, 0.5]], fs: 0.7, at: 0.05 });
      noise({ type: 'bandpass', f0: 600, q: 1, dur: 0.35, gain: 0.2, am: 22, at: 0.15 });
    }],
    core_die: [1, 2.5, () => {        // 核心炸开：连着几声小爆 → 大爆 + 一声长嚎
      for (let i = 0; i < 4; i++) noise({ f0: 1600, f1: 200, dur: 0.18, gain: 0.3, at: i * 0.11 });
      tone({ f0: 60, f1: 26, dur: 1.3, gain: 0.65, at: 0.45 }); noise({ f0: 1400, f1: 60, dur: 1.4, gain: 0.5, at: 0.45 });
      voice({ f0: 85, f1: 36, dur: 1.6, gain: 0.4, a: 0.1, vib: 5, vibAmt: 6, dist: true, formants: [[400, 2], [900, 3, 0.5]], fs: 0.6, at: 0.4 });
    }],

    // ---------- 环境里偶尔一声 ----------
    crow: [3, 3.7, () => { for (let i = 0; i < 2; i++) voice({ f0: vr(720), f1: 560, dur: 0.22, gain: 0.2, a: 0.01, vib: 30, vibAmt: 40, dist: true, formants: [[1400, 3], [2600, 4, 0.5]], at: i * 0.3 }); }],
    gull: [3, 3.1, () => { for (let i = 0; i < 3; i++) voice({ type: 'triangle', f0: vr(1700), f1: 1150, dur: 0.18, gain: 0.12, a: 0.01, vib: 18, vibAmt: 50, formants: [[1800, 2], [3200, 3, 0.4]], at: i * 0.22 }); }],
    drip: [1, 3.2, () => { tone({ f0: vr(1400), f1: 600, dur: 0.07, gain: 0.15 }); tone({ f0: vr(900), f1: 500, dur: 0.06, gain: 0.06, at: 0.2 }); }],
    far_boom: [4, 2.9, () => { noise({ f0: 400, f1: 60, dur: 1.6, gain: 0.35, a: 0.05 }); tone({ f0: 50, f1: 28, dur: 1.2, gain: 0.35 }); }],
    owl: [5, 2.7, () => { [0, 0.5].forEach(at => tone({ f0: 390, f1: 350, dur: 0.35, gain: 0.08, a: 0.08, at })); }],
  };

  // pan：-1 左 ~ 1 右（按怪在场地上的横向位置）
  function play(name, k, pan) {
    if (!on || !ac || ac.state !== 'running') return;
    const s = SFX[name];
    if (!s || voices > 40) return;
    const now = ac.currentTime;
    if (last[name] !== undefined && now - last[name] < s[0]) return;
    last[name] = now;
    bus = ac.createGain(); bus.gain.value = s[1] * vol(name);
    if (pan && ac.createStereoPanner) { const p = ac.createStereoPanner(); p.pan.value = Math.max(-1, Math.min(1, pan)); bus.connect(p); p.connect(master); }
    else bus.connect(master);
    s[2](k);
  }
  // 分组音量：界面音效轻一点，怪叫再轻一点（总音量在 master）
  const GROUP = { ui_: 0.7, z_: 0.75, coin: 0.6, card: 0.7 };
  function vol(name) { for (const p in GROUP) if (name.indexOf(p) === 0) return GROUP[p]; return 1; }

  // 持续音：每帧调用 loop(name, true/false)，停止调用 0.2 秒后自动停
  const LOOP = {
    flame: () => {
      const src = ac.createBufferSource(); src.buffer = noiseBuf; src.loop = true;
      const f = ac.createBiquadFilter(); f.type = 'lowpass'; f.frequency.value = 1100; f.Q.value = 0.5;
      const g = ac.createGain(); g.gain.value = 0;
      const lfo = ac.createOscillator(), lg = ac.createGain(); lfo.frequency.value = 9; lg.gain.value = 0.2;
      lfo.connect(lg); lg.connect(g.gain);
      src.connect(f); f.connect(g); g.connect(master);
      g.gain.linearRampToValueAtTime(0.9, ac.currentTime + 0.08);
      src.start(); lfo.start();
      return { g, nodes: [src, lfo] };
    },
    heli: () => {
      const src = ac.createBufferSource(); src.buffer = noiseBuf; src.loop = true;
      const f = ac.createBiquadFilter(); f.type = 'lowpass'; f.frequency.value = 260;
      const g = ac.createGain(); g.gain.value = 0;
      const am = ac.createGain(); am.gain.value = 0.6;
      const lfo = ac.createOscillator(), lg = ac.createGain(); lfo.frequency.value = 16; lg.gain.value = 0.5;
      lfo.connect(lg); lg.connect(am.gain);
      src.connect(f); f.connect(am); am.connect(g); g.connect(master);
      g.gain.linearRampToValueAtTime(1.6, ac.currentTime + 0.4);
      src.start(); lfo.start();
      return { g, nodes: [src, lfo] };
    },
  };
  // ---------- 环境底噪（每帧 loop(name, true)，level 0~1 调强弱） ----------
  const CONVOY_VOL = 0.42;   // 开着走时响度和环境底噪差不多（≈0.035）
  function lfoTo(param, rate, depth, type) {
    const l = ac.createOscillator(), g = ac.createGain(); l.type = type || 'sine'; l.frequency.value = rate; g.gain.value = depth;
    l.connect(g); g.connect(param); l.start(); return l;
  }
  function noiseSrc(rate) { const s = ac.createBufferSource(); s.buffer = noiseBuf; s.loop = true; s.playbackRate.value = rate || 1; s.start(0, Math.random()); return s; }
  function biq(type, f, q) { const b = ac.createBiquadFilter(); b.type = type; b.frequency.value = f; b.Q.value = q || 0.7; return b; }
  function ambOut(vol) { const g = ac.createGain(); g.gain.value = 0; g.connect(master); g.gain.linearRampToValueAtTime(vol, ac.currentTime + 1.5); return g; }
  Object.assign(LOOP, {
    amb_wind: () => {                  // 风：低频呼呼 + 偶尔的口哨声
      const g = ambOut(0.32), src = noiseSrc(0.7);
      const lp = biq('lowpass', 420, 0.5), wh = biq('bandpass', 850, 9), whg = ac.createGain(); whg.gain.value = 0.25;
      const swell = ac.createGain(); swell.gain.value = 0.7;
      const l1 = lfoTo(swell.gain, 0.09, 0.3), l2 = lfoTo(wh.frequency, 0.07, 320);
      src.connect(lp); lp.connect(swell); src.connect(wh); wh.connect(whg); whg.connect(swell); swell.connect(g);
      return { g, nodes: [src, l1, l2] };
    },
    amb_snow: () => {                  // 雪地：风更尖、口哨更明显
      const g = ambOut(0.3), src = noiseSrc(0.8);
      const lp = biq('lowpass', 600, 0.5), wh = biq('bandpass', 1300, 14), whg = ac.createGain(); whg.gain.value = 0.6;
      const swell = ac.createGain(); swell.gain.value = 0.7;
      const l1 = lfoTo(swell.gain, 0.12, 0.35), l2 = lfoTo(wh.frequency, 0.1, 500);
      src.connect(lp); lp.connect(swell); src.connect(wh); wh.connect(whg); whg.connect(swell); swell.connect(g);
      return { g, nodes: [src, l1, l2] };
    },
    amb_rain: () => {                  // 雨：沙沙声 + 低沉的雨幕
      const g = ambOut(0.11), src = noiseSrc(1);
      const hp = biq('highpass', 1400), lp = biq('lowpass', 7000), rum = biq('lowpass', 220), rg = ac.createGain(); rg.gain.value = 0.8;
      src.connect(hp); hp.connect(lp); lp.connect(g); src.connect(rum); rum.connect(rg); rg.connect(g);
      return { g, nodes: [src] };
    },
    amb_waves: () => {                 // 海浪：低通噪声慢慢起伏
      const g = ambOut(0.3), src = noiseSrc(0.6);
      const lp = biq('lowpass', 480, 0.6), sw = ac.createGain(); sw.gain.value = 0.5;
      const l1 = lfoTo(sw.gain, 0.13, 0.45), l2 = lfoTo(lp.frequency, 0.13, 220);
      src.connect(lp); lp.connect(sw); sw.connect(g);
      return { g, nodes: [src, l1, l2] };
    },
    amb_hum: () => {                   // 化工区：变压器嗡嗡 + 漏气嘶嘶
      const g = ambOut(0.18), oscs = [60, 120, 180].map((f, i) => { const o = ac.createOscillator(); o.frequency.value = f; const og = ac.createGain(); og.gain.value = [0.5, 0.3, 0.12][i]; o.connect(og); og.connect(g); o.start(); return o; });
      const src = noiseSrc(1), hs = biq('bandpass', 3200, 2), hg = ac.createGain(); hg.gain.value = 0.15;
      const l1 = lfoTo(hg.gain, 0.05, 0.12);
      src.connect(hs); hs.connect(hg); hg.connect(g);
      return { g, nodes: [src, l1].concat(oscs) };
    },
    amb_night: () => {                 // 夜：虫鸣
      const g = ambOut(0.08), o = ac.createOscillator(); o.frequency.value = 4300;
      const am = ac.createGain(); am.gain.value = 0.5;
      const l1 = lfoTo(am.gain, 32, 0.5, 'square'), gate = ac.createGain(); gate.gain.value = 0.5;
      const l2 = lfoTo(gate.gain, 0.9, 0.5, 'square');
      o.connect(am); am.connect(gate); gate.connect(g); o.start();
      return { g, nodes: [o, l1, l2] };
    },
    amb_fire: () => {                  // 废墟：远处火堆噼啪
      const g = ambOut(0.66), src = ac.createBufferSource(); src.buffer = crackle(); src.loop = true;
      const bp = biq('bandpass', 1800, 0.6); src.connect(bp); bp.connect(g); src.start();
      return { g, nodes: [src] };
    },
    convoy: () => {                    // 攻城：车队柴油机，低频轰鸣按缸数调幅；level 0.5 开着走，1 顶路障（转速、音量都上去）
      const o = ac.createOscillator(); o.type = 'sawtooth'; o.frequency.value = 40;
      const src = noiseSrc(0.6), lp = biq('lowpass', 260, 0.9), nlp = biq('lowpass', 420, 0.7);
      const og = ac.createGain(); og.gain.value = 0.55; const ng = ac.createGain(); ng.gain.value = 0.5;
      const am = ac.createGain(); am.gain.value = 0.6;
      const lfo = ac.createOscillator(), lg = ac.createGain(); lfo.frequency.value = 12; lg.gain.value = 0.4;
      lfo.connect(lg); lg.connect(am.gain);
      o.connect(lp); lp.connect(og); og.connect(am); src.connect(nlp); nlp.connect(ng); ng.connect(am);
      const g = ac.createGain(); g.gain.value = 0; am.connect(g); g.connect(master);
      o.start(); lfo.start();
      return { g, nodes: [o, src, lfo], set: v => {
        const t = ac.currentTime;
        g.gain.setTargetAtTime(CONVOY_VOL * (0.5 + 0.5 * v), t, 0.25);
        o.frequency.setTargetAtTime(32 + 20 * v, t, 0.3); lfo.frequency.setTargetAtTime(9 + 9 * v, t, 0.3);
        lp.frequency.setTargetAtTime(170 + 200 * v, t, 0.3);
      } };
    },
    amb_horde: () => {                 // 远处尸群的低吟：几个跑调的低音各自慢慢起伏；level 按场上怪的数量
      const g = ac.createGain(); g.gain.value = 0; g.connect(master);
      const lp = biq('lowpass', 420, 0.8); lp.connect(g);
      const nodes = [];
      [82, 97, 113, 131].forEach((f, i) => {
        const o = ac.createOscillator(); o.type = 'sawtooth'; o.frequency.value = f;
        const og = ac.createGain(); og.gain.value = 0.12;
        nodes.push(lfoTo(og.gain, [0.17, 0.23, 0.31, 0.13][i], 0.11), lfoTo(o.frequency, [0.5, 0.4, 0.6, 0.35][i], 3));
        o.connect(og); og.connect(lp); o.start(); nodes.push(o);
      });
      return { g, nodes, set: v => g.gain.setTargetAtTime(0.45 * v, ac.currentTime, 0.8) };
    },
  });
  function loop(name, active, level) {
    if (!ac || !LOOP[name]) return;
    const L = loops[name];
    if (active && on && ac.state === 'running') {
      if (!L) loops[name] = Object.assign(LOOP[name](), { seen: ac.currentTime });
      else L.seen = ac.currentTime;
      const M = loops[name];
      if (M.set && level !== undefined && Math.abs((M.lv || 0) - level) > 0.02) { M.lv = level; M.set(level); }
    } else if (L) stopLoop(name);
  }
  function stopLoop(name) {
    const L = loops[name];
    if (!L) return;
    const t = ac.currentTime;
    const fade = name.indexOf('amb_') === 0 ? 0.6 : 0.12;   // 环境音淡出慢一点
    L.g.gain.cancelScheduledValues(t); L.g.gain.setValueAtTime(L.g.gain.value, t); L.g.gain.linearRampToValueAtTime(0, t + fade);
    for (const n of L.nodes) n.stop(t + fade + 0.03);
    delete loops[name];
  }
  function stopAll() { if (ac) for (const k in loops) stopLoop(k); }
  setInterval(() => { if (ac) for (const k in loops) if (ac.currentTime - loops[k].seen > 0.2) stopLoop(k); }, 100);

  // ---------------------------------------------------------------- 震动
  // 安卓用 navigator.vibrate；iPhone 的 Safari 没有这个接口，借 iOS 18 开关控件的触感反馈（只在点击时有效）
  let sw = null;
  function vibe(ms) {
    if (!vibeOn) return;
    if (navigator.vibrate) { navigator.vibrate(ms); return; }
    if (!sw) {
      sw = document.createElement('label'); sw.style.display = 'none';
      const i = document.createElement('input'); i.type = 'checkbox'; i.setAttribute('switch', '');
      sw.appendChild(i); document.body.appendChild(sw);
    }
    sw.click();
  }

  function set(o) {
    if (o.sound !== undefined) { on = !!o.sound; if (!on) stopAll(); }
    if (o.vibe !== undefined) vibeOn = !!o.vibe;
  }
  document.addEventListener('visibilitychange', () => {
    if (!ac) return;
    if (document.hidden) { stopAll(); ac.suspend(); } else if (on) ac.resume();
  });

  // 离线渲染一个声音量响度（tools/audio_levels.py 用来定音量倍率）：返回 50ms 窗口最大 RMS（先滤掉 150Hz 以下）和峰值
  async function measure(name, k) {
    const sr = 44100, oc = new OfflineAudioContext(1, sr * 4, sr);
    const save = [ac, master, noiseBuf, bus, crackleBuf];
    ac = oc; crackleBuf = null;
    const hp = oc.createBiquadFilter(); hp.type = 'highpass'; hp.frequency.value = 150; hp.connect(oc.destination);
    master = oc.createGain(); master.connect(hp);
    noiseBuf = oc.createBuffer(1, sr, sr);
    const nd = noiseBuf.getChannelData(0); for (let i = 0; i < nd.length; i++) nd[i] = Math.random() * 2 - 1;
    bus = oc.createGain(); bus.gain.value = 1; bus.connect(master);
    const isLoop = !SFX[name];
    try { if (isLoop) { const L = LOOP[name](); if (L.set) L.set(k === undefined ? 1 : k); } else SFX[name][2](k); } finally { [ac, master, noiseBuf, bus, crackleBuf] = save; }
    const d = (await oc.startRendering()).getChannelData(0), win = Math.round(sr * 0.05), hop = Math.round(win / 2);
    let peak = 0, best = 0;
    for (let i = 0; i < d.length; i++) peak = Math.max(peak, Math.abs(d[i]));
    for (let i = 0; i + win < d.length; i += hop) { let e = 0; for (let j = 0; j < win; j++) e += d[i + j] * d[i + j]; best = Math.max(best, Math.sqrt(e / win)); }
    if (isLoop) {                     // 持续音：取 1.5 秒以后的平均 RMS
      let e = 0, n = 0; for (let i = Math.round(sr * 1.5); i < d.length; i++) { e += d[i] * d[i]; n++; }
      return { rms: Math.sqrt(e / n), peak, mul: 1 };
    }
    return { rms: best, peak, mul: SFX[name][1] };
  }

  root.ZD_AUDIO = { unlock, play, loop, stopAll, vibe, set, get ready() { return !!ac && ac.state === 'running'; }, _measure: measure, _names: () => Object.keys(SFX), _loops: () => Object.keys(LOOP) };
})(window);
