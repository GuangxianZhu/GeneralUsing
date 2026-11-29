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
    src.connect(f); f.connect(g); g.connect(bus);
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
  const vr = (x, k) => x * (1 + (Math.random() - 0.5) * (k || 0.12));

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
  };

  function play(name, k) {
    if (!on || !ac || ac.state !== 'running') return;
    const s = SFX[name];
    if (!s || voices > 40) return;
    const now = ac.currentTime;
    if (last[name] !== undefined && now - last[name] < s[0]) return;
    last[name] = now;
    bus = ac.createGain(); bus.gain.value = s[1]; bus.connect(master);
    s[2](k);
  }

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
  function loop(name, active) {
    if (!ac) return;
    const L = loops[name];
    if (active && on && ac.state === 'running') {
      if (!L) loops[name] = Object.assign(LOOP[name](), { seen: ac.currentTime });
      else L.seen = ac.currentTime;
    } else if (L) stopLoop(name);
  }
  function stopLoop(name) {
    const L = loops[name];
    if (!L) return;
    const t = ac.currentTime;
    L.g.gain.cancelScheduledValues(t); L.g.gain.setValueAtTime(L.g.gain.value, t); L.g.gain.linearRampToValueAtTime(0, t + 0.12);
    for (const n of L.nodes) n.stop(t + 0.15);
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

  root.ZD_AUDIO = { unlock, play, loop, stopAll, vibe, set, get ready() { return !!ac && ac.state === 'running'; } };
})(window);
