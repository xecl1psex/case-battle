// ===== CASEBATTLE: ЗВУК + ТЕМЫ + МОБИЛЬНЫЙ FAB-КЛАСТЕР =====
// Звуки синтезируются Web Audio API (файлы не нужны).
// Темы: Neon / Midnight через data-theme на <html> + localStorage.
// На мобильных кнопки звука и темы уезжают в плавающий FAB-кластер.

/* ================= ТЕМЫ ================= */
(function themeBootstrap() {
  let saved = 'neon';
  try { saved = localStorage.getItem('cb_theme') || 'neon'; } catch (e) {}
  if (saved !== 'neon' && saved !== 'midnight') saved = 'neon';
  document.documentElement.setAttribute('data-theme', saved);
})();

window.CBTheme = {
  get() { return document.documentElement.getAttribute('data-theme') || 'neon'; },
  set(name) {
    if (name !== 'neon' && name !== 'midnight') name = 'neon';
    document.documentElement.setAttribute('data-theme', name);
    try { localStorage.setItem('cb_theme', name); } catch (e) {}
    document.dispatchEvent(new CustomEvent('cbthemechange', { detail: { theme: name } }));
    updateThemeButton();
    return name;
  },
  toggle() { return this.set(this.get() === 'neon' ? 'midnight' : 'neon'); }
};

window.toggleTheme = function() {
  const next = window.CBTheme.toggle();
  if (window.sound && !window.sound.muted) window.sound.click();
  return next;
};

function updateThemeButton() {
  const btn = document.getElementById('theme-toggle');
  if (!btn) return;
  const t = window.CBTheme.get();
  btn.textContent = t === 'neon' ? '⚡' : '🌙';
  btn.title = t === 'neon' ? 'Тема: Neon (клик → Midnight)' : 'Тема: Midnight (клик → Neon)';
  btn.classList.toggle('midnight', t === 'midnight');
}

function injectThemeButton() {
  const nav = document.querySelector('.top-nav');
  if (!nav || document.getElementById('theme-toggle')) return;
  const btn = document.createElement('button');
  btn.id = 'theme-toggle';
  btn.className = 'theme-btn';
  btn.type = 'button';
  btn.style.cssText = 'margin-left:auto;background:transparent;border:1px solid rgba(100,100,150,0.2);' +
    'color:#94a3b8;padding:6px 12px;border-radius:8px;cursor:pointer;font-size:16px;line-height:1;';
  btn.onclick = window.toggleTheme;
  const soundBtn = document.getElementById('sound-toggle');
  if (soundBtn) { soundBtn.style.marginLeft = '8px'; nav.insertBefore(btn, soundBtn); }
  else nav.appendChild(btn);
  updateThemeButton();
}

/* ================= FAB-КЛАСТЕР (мобильные) ================= */
function manageFab() {
  const mq = window.matchMedia('(max-width: 768px)');
  function apply() {
    const theme = document.getElementById('theme-toggle');
    const sound = document.getElementById('sound-toggle');
    let cluster = document.getElementById('fab-cluster');
    if (mq.matches) {
      if (!cluster) { cluster = document.createElement('div'); cluster.id = 'fab-cluster'; document.body.appendChild(cluster); }
      if (theme && theme.parentElement !== cluster) cluster.appendChild(theme);
      if (sound && sound.parentElement !== cluster) cluster.appendChild(sound);
    } else {
      const nav = document.querySelector('.top-nav');
      if (nav) {
        if (theme && theme.parentElement !== nav) nav.insertBefore(theme, sound || null);
        if (sound && sound.parentElement !== nav) nav.appendChild(sound);
      }
      if (cluster && !cluster.children.length) cluster.remove();
    }
  }
  apply();
  if (mq.addEventListener) mq.addEventListener('change', apply);
  else if (mq.addListener) mq.addListener(apply);
}

/* ================= ЗВУК ================= */
class SoundSystem {
  constructor() {
    this.ctx = null;
    this.muted = localStorage.getItem('sound_muted') === 'true';
    this.volume = parseFloat(localStorage.getItem('sound_volume') || '0.5');
    this.initialized = false;
    this._lastTick = 0;
  }

  init() {
    if (this.initialized) return;
    try {
      const AudioContext = window.AudioContext || window.webkitAudioContext;
      if (!AudioContext) return;
      this.ctx = new AudioContext();
      this.initialized = true;
    } catch (e) { console.warn('Не удалось инициализировать звук:', e); }
  }

  resume() { if (this.ctx && this.ctx.state === 'suspended') this.ctx.resume(); }

  setMuted(muted) { this.muted = muted; localStorage.setItem('sound_muted', muted); }
  setVolume(vol) { this.volume = Math.max(0, Math.min(1, vol)); localStorage.setItem('sound_volume', this.volume); }
  toggleMute() { this.setMuted(!this.muted); return this.muted; }

  playTone(freq, duration, type = 'sine', volume = 1, delay = 0) {
    if (this.muted || !this.initialized) return;
    this.resume();
    const osc = this.ctx.createOscillator();
    const gain = this.ctx.createGain();
    osc.type = type;
    osc.frequency.setValueAtTime(freq, this.ctx.currentTime + delay);
    const attack = 0.005;
    gain.gain.setValueAtTime(0, this.ctx.currentTime + delay);
    gain.gain.linearRampToValueAtTime(this.volume * volume, this.ctx.currentTime + delay + attack);
    gain.gain.exponentialRampToValueAtTime(0.001, this.ctx.currentTime + delay + attack + duration);
    osc.connect(gain); gain.connect(this.ctx.destination);
    osc.start(this.ctx.currentTime + delay);
    osc.stop(this.ctx.currentTime + delay + attack + duration + 0.01);
  }

  playNoise(duration, volume = 1, filterFreq = 1000, filterType = 'bandpass') {
    if (this.muted || !this.initialized) return;
    this.resume();
    const bufferSize = this.ctx.sampleRate * duration;
    const buffer = this.ctx.createBuffer(1, bufferSize, this.ctx.sampleRate);
    const data = buffer.getChannelData(0);
    for (let i = 0; i < bufferSize; i++) data[i] = Math.random() * 2 - 1;
    const noise = this.ctx.createBufferSource();
    noise.buffer = buffer;
    const filter = this.ctx.createBiquadFilter();
    filter.type = filterType; filter.frequency.value = filterFreq; filter.Q.value = 1;
    const gain = this.ctx.createGain();
    gain.gain.setValueAtTime(this.volume * volume, this.ctx.currentTime);
    gain.gain.exponentialRampToValueAtTime(0.001, this.ctx.currentTime + duration);
    noise.connect(filter); filter.connect(gain); gain.connect(this.ctx.destination);
    noise.start(); noise.stop(this.ctx.currentTime + duration);
  }

  tick(minGap = 55) {
    const now = (typeof performance !== 'undefined') ? performance.now() : Date.now();
    if (this._lastTick && now - this._lastTick < minGap) return;
    this._lastTick = now;
    this.playTone(1400, 0.025, 'square', 0.16);
  }

  open() {
    this.playNoise(0.25, 0.4, 900);
    this.playTone(300, 0.25, 'sine', 0.25);
    this.playTone(600, 0.15, 'sine', 0.15, 0.1);
  }

  win(rarity = 'common') {
    const mult = { common: 1, uncommon: 1.1, rare: 1.3, epic: 1.6, legendary: 2.0, mythic: 2.5 }[rarity] || 1;
    const v = 0.35 * mult;
    this.playTone(523.25, 0.4, 'sine', v, 0);
    this.playTone(659.25, 0.4, 'sine', v, 0.08);
    this.playTone(783.99, 0.5, 'sine', v, 0.16);
    if (rarity === 'legendary' || rarity === 'mythic') {
      this.playTone(1046.50, 0.7, 'sine', v * 0.6, 0.24);
      this.playNoise(0.3, 0.2, 2000, 'highpass');
    }
    if (rarity === 'mythic') this.playTone(1318.51, 0.8, 'triangle', v * 0.5, 0.4);
  }

  sell() {
    this.playTone(988, 0.08, 'sine', 0.4, 0);
    this.playTone(1319, 0.1, 'sine', 0.4, 0.08);
    this.playTone(1568, 0.12, 'sine', 0.3, 0.16);
  }

  equip() { this.playTone(1500, 0.04, 'square', 0.3, 0); this.playTone(2000, 0.04, 'square', 0.3, 0.05); }
  unequip() { this.playTone(800, 0.08, 'triangle', 0.25); this.playTone(600, 0.08, 'triangle', 0.2, 0.06); }

  battleStart() {
    if (this.muted || !this.initialized) return;
    this.resume();
    const osc = this.ctx.createOscillator();
    const gain = this.ctx.createGain();
    osc.type = 'sawtooth';
    osc.frequency.setValueAtTime(200, this.ctx.currentTime);
    osc.frequency.exponentialRampToValueAtTime(800, this.ctx.currentTime + 0.5);
    gain.gain.setValueAtTime(this.volume * 0.35, this.ctx.currentTime);
    gain.gain.exponentialRampToValueAtTime(0.001, this.ctx.currentTime + 0.6);
    osc.connect(gain); gain.connect(this.ctx.destination);
    osc.start(); osc.stop(this.ctx.currentTime + 0.6);
  }

  battleWin() { [392, 523.25, 659.25, 783.99, 1046.50].forEach((f, i) => this.playTone(f, 0.35, 'triangle', 0.45, i * 0.12)); }

  battleLose() {
    if (this.muted || !this.initialized) return;
    this.resume();
    const osc = this.ctx.createOscillator();
    const gain = this.ctx.createGain();
    osc.type = 'sine';
    osc.frequency.setValueAtTime(400, this.ctx.currentTime);
    osc.frequency.exponentialRampToValueAtTime(100, this.ctx.currentTime + 0.5);
    gain.gain.setValueAtTime(this.volume * 0.35, this.ctx.currentTime);
    gain.gain.exponentialRampToValueAtTime(0.001, this.ctx.currentTime + 0.5);
    osc.connect(gain); gain.connect(this.ctx.destination);
    osc.start(); osc.stop(this.ctx.currentTime + 0.5);
  }

  click() { this.playTone(1000, 0.03, 'square', 0.2); }
  error() { this.playTone(200, 0.12, 'sawtooth', 0.3); this.playTone(150, 0.12, 'sawtooth', 0.25, 0.1); }
  achievement() {
    [523.25, 659.25, 783.99, 1046.50].forEach((f, i) => this.playTone(f, 0.3, 'triangle', 0.4, i * 0.1));
    this.playNoise(0.2, 0.15, 3000, 'highpass');
  }
  deposit() { this.playTone(880, 0.1, 'sine', 0.35, 0); this.playTone(1108.73, 0.15, 'sine', 0.35, 0.08); }
  dailyReward() { this.playTone(659.25, 0.15, 'sine', 0.3, 0); this.playTone(783.99, 0.15, 'sine', 0.3, 0.1); this.playTone(987.77, 0.2, 'sine', 0.35, 0.2); }
  levelUp() {
    [523.25, 659.25, 783.99, 1046.50, 1318.51].forEach((f, i) => this.playTone(f, 0.25, 'triangle', 0.4, i * 0.09));
    this.playNoise(0.25, 0.18, 2500, 'highpass');
  }
}

window.sound = new SoundSystem();

/* ================= АВТОИНИЦИАЛИЗАЦИЯ ================= */
const initSound = () => {
  window.sound.init();
  document.removeEventListener('click', initSound);
  document.removeEventListener('keydown', initSound);
  document.removeEventListener('touchstart', initSound);
};
document.addEventListener('click', initSound);
document.addEventListener('keydown', initSound);
document.addEventListener('touchstart', initSound);

/* Экономия батареи: suspend контекста когда вкладка скрыта */
document.addEventListener('visibilitychange', () => {
  if (!window.sound || !window.sound.ctx) return;
  if (document.hidden) window.sound.ctx.suspend();
  else window.sound.ctx.resume();
});

/* ================= ГОРЯЧИЕ КЛАВИШИ ================= */
document.addEventListener('keydown', (e) => {
  const tag = (e.target && e.target.tagName) || '';
  if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT' || e.metaKey || e.ctrlKey || e.altKey) return;
  if (e.key === 'm' || e.key === 'M' || e.key === 'ь') window.toggleSound();
  if (e.key === 't' || e.key === 'T' || e.key === 'е') window.toggleTheme();
});

/* ================= ГЛОБАЛЬНЫЕ УТИЛИТЫ ================= */
window.toggleSound = function() {
  if (!window.sound) return;
  const muted = window.sound.toggleMute();
  document.querySelectorAll('#sound-toggle, .sound-toggle').forEach(btn => {
    btn.textContent = muted ? '🔇' : '🔊';
    btn.classList.toggle('muted', muted);
  });
  if (!muted) window.sound.click();
  return muted;
};

window.adjustVolume = function(step = 0.25) {
  if (!window.sound) return;
  const next = Math.round((window.sound.volume + step) * 100) / 100;
  const clamped = next > 1 ? 0 : next;
  window.sound.setVolume(clamped);
  return clamped;
};

/* ================= СТАРТ ================= */
function boot() {
  injectThemeButton();
  manageFab();
}
if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', boot);
else boot();

console.log('🔊 SoundSystem + 🎨 CBTheme + 📱 FAB загружены. Клавиши: M — звук, T — тема.');
