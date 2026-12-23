// ===== ЗВУКОВАЯ СИСТЕМА (Web Audio API) =====
// Все звуки синтезируются кодом — файлы не требуются
// Работает офлайн, нулевая нагрузка на сервер

class SoundSystem {
  constructor() {
    this.ctx = null;
    this.muted = localStorage.getItem('sound_muted') === 'true';
    this.volume = parseFloat(localStorage.getItem('sound_volume') || '0.5');
    this.initialized = false;
  }

  // Инициализация AudioContext по первому взаимодействию
  // (требование браузеров — autoplay policy)
  init() {
    if (this.initialized) return;
    try {
      const AudioContext = window.AudioContext || window.webkitAudioContext;
      if (!AudioContext) {
        console.warn('Web Audio API не поддерживается');
        return;
      }
      this.ctx = new AudioContext();
      this.initialized = true;
    } catch (e) {
      console.warn('Не удалось инициализировать звук:', e);
    }
  }

  // Возобновление контекста (нужно после пользовательского действия)
  resume() {
    if (this.ctx && this.ctx.state === 'suspended') {
      this.ctx.resume();
    }
  }

  setMuted(muted) {
    this.muted = muted;
    localStorage.setItem('sound_muted', muted);
  }

  setVolume(vol) {
    this.volume = Math.max(0, Math.min(1, vol));
    localStorage.setItem('sound_volume', this.volume);
  }

  toggleMute() {
    this.setMuted(!this.muted);
    return this.muted;
  }

  // ===== БАЗОВЫЕ МЕТОДЫ СИНТЕЗА =====

  // Синтез тона с ADSR-огибающей
  playTone(freq, duration, type = 'sine', volume = 1, delay = 0) {
    if (this.muted || !this.initialized) return;
    this.resume();

    const osc = this.ctx.createOscillator();
    const gain = this.ctx.createGain();

    osc.type = type;
    osc.frequency.setValueAtTime(freq, this.ctx.currentTime + delay);

    // ADSR: быстрый attack, плавный decay
    const attack = 0.005;
    const decay = duration;
    gain.gain.setValueAtTime(0, this.ctx.currentTime + delay);
    gain.gain.linearRampToValueAtTime(
      this.volume * volume,
      this.ctx.currentTime + delay + attack
    );
    gain.gain.exponentialRampToValueAtTime(
      0.001,
      this.ctx.currentTime + delay + attack + decay
    );

    osc.connect(gain);
    gain.connect(this.ctx.destination);

    osc.start(this.ctx.currentTime + delay);
    osc.stop(this.ctx.currentTime + delay + attack + decay + 0.01);
  }

  // Синтез шума (для whoosh, взрывов)
  playNoise(duration, volume = 1, filterFreq = 1000, filterType = 'bandpass') {
    if (this.muted || !this.initialized) return;
    this.resume();

    const bufferSize = this.ctx.sampleRate * duration;
    const buffer = this.ctx.createBuffer(1, bufferSize, this.ctx.sampleRate);
    const data = buffer.getChannelData(0);
    for (let i = 0; i < bufferSize; i++) {
      data[i] = Math.random() * 2 - 1;
    }

    const noise = this.ctx.createBufferSource();
    noise.buffer = buffer;

    const filter = this.ctx.createBiquadFilter();
    filter.type = filterType;
    filter.frequency.value = filterFreq;
    filter.Q.value = 1;

    const gain = this.ctx.createGain();
    gain.gain.setValueAtTime(this.volume * volume, this.ctx.currentTime);
    gain.gain.exponentialRampToValueAtTime(0.001, this.ctx.currentTime + duration);

    noise.connect(filter);
    filter.connect(gain);
    gain.connect(this.ctx.destination);

    noise.start();
    noise.stop(this.ctx.currentTime + duration);
  }

  // ===== КОНКРЕТНЫЕ ЗВУКИ =====

   // Тик рулетки: дроссель от «пулемёта» на старте спина
  tick(minGap = 55) {
    const now = (typeof performance !== 'undefined') ? performance.now() : Date.now();
    if (this._lastTick !== undefined && now - this._lastTick < minGap) return;
    this._lastTick = now;
    this.playTone(1400, 0.025, 'square', 0.16);
  }

  // Открытие кейса (whoosh + низкий тон)
  open() {
    this.playNoise(0.25, 0.4, 900);
    this.playTone(300, 0.25, 'sine', 0.25);
    this.playTone(600, 0.15, 'sine', 0.15, 0.1);
  }

  // Победа — мажорный аккорд, усиливается с редкостью
  win(rarity = 'common') {
    const multipliers = {
      common: 1,
      uncommon: 1.1,
      rare: 1.3,
      epic: 1.6,
      legendary: 2.0,
      mythic: 2.5
    };
    const mult = multipliers[rarity] || 1;
    const baseVol = 0.35 * mult;

    // Мажорный аккорд C-E-G
    this.playTone(523.25, 0.4, 'sine', baseVol, 0);      // C5
    this.playTone(659.25, 0.4, 'sine', baseVol, 0.08);    // E5
    this.playTone(783.99, 0.5, 'sine', baseVol, 0.16);    // G5

    // Для редких предметов добавляем октаву выше
    if (rarity === 'legendary' || rarity === 'mythic') {
      this.playTone(1046.50, 0.7, 'sine', baseVol * 0.6, 0.24); // C6
      this.playNoise(0.3, 0.2, 2000, 'highpass'); // блеск
    }

    // Для мифического — ещё один аккорд
    if (rarity === 'mythic') {
      this.playTone(1318.51, 0.8, 'triangle', baseVol * 0.5, 0.4); // E6
    }
  }

  // Продажа предмета (звук монет)
  sell() {
    this.playTone(988, 0.08, 'sine', 0.4, 0);
    this.playTone(1319, 0.1, 'sine', 0.4, 0.08);
    this.playTone(1568, 0.12, 'sine', 0.3, 0.16);
  }

  // Экипировка предмета (короткий двойной клик)
  equip() {
    this.playTone(1500, 0.04, 'square', 0.3, 0);
    this.playTone(2000, 0.04, 'square', 0.3, 0.05);
  }

  // Снятие экипировки
  unequip() {
    this.playTone(800, 0.08, 'triangle', 0.25);
    this.playTone(600, 0.08, 'triangle', 0.2, 0.06);
  }

  // Старт баттла (rising tone — нарастающий)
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
    osc.connect(gain);
    gain.connect(this.ctx.destination);
    osc.start();
    osc.stop(this.ctx.currentTime + 0.6);
  }

  // Победа в баттле (фанфара G-C-E-G)
  battleWin() {
    const notes = [392, 523.25, 659.25, 783.99];
    notes.forEach((freq, i) => {
      this.playTone(freq, 0.35, 'triangle', 0.45, i * 0.12);
    });
    // Финальный аккорд
    this.playTone(1046.50, 0.5, 'sine', 0.4, 0.5);
  }

  // Проигрыш в баттле (нисходящий тон)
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
    osc.connect(gain);
    gain.connect(this.ctx.destination);
    osc.start();
    osc.stop(this.ctx.currentTime + 0.5);
  }

  // Клик по кнопке (короткий)
  click() {
    this.playTone(1000, 0.03, 'square', 0.2);
  }

  // Ошибка / отказ (низкий buzz)
  error() {
    this.playTone(200, 0.12, 'sawtooth', 0.3);
    this.playTone(150, 0.12, 'sawtooth', 0.25, 0.1);
  }

  // Получение ачивки (торжественный звук)
  achievement() {
    // Фанфара C-E-G-C
    const notes = [523.25, 659.25, 783.99, 1046.50];
    notes.forEach((freq, i) => {
      this.playTone(freq, 0.3, 'triangle', 0.4, i * 0.1);
    });
    this.playNoise(0.2, 0.15, 3000, 'highpass');
  }

  // Пополнение баланса (приятный "динь")
  deposit() {
    this.playTone(880, 0.1, 'sine', 0.35, 0);
    this.playTone(1108.73, 0.15, 'sine', 0.35, 0.08);
  }

  // Ежедневный логин
  dailyReward() {
    this.playTone(659.25, 0.15, 'sine', 0.3, 0);
    this.playTone(783.99, 0.15, 'sine', 0.3, 0.1);
    this.playTone(987.77, 0.2, 'sine', 0.35, 0.2);
  }
}

// ===== ГЛОБАЛЬНЫЙ ЭКЗЕМПЛЯР =====
window.sound = new SoundSystem();

// ===== АВТОИНИЦИАЛИЗАЦИЯ =====
// Браузеры блокируют звук до первого пользовательского действия
// Инициализируем по первому клику или нажатию клавиши

const initSound = () => {
  window.sound.init();
  document.removeEventListener('click', initSound);
  document.removeEventListener('keydown', initSound);
  document.removeEventListener('touchstart', initSound);
};

document.addEventListener('click', initSound);
document.addEventListener('keydown', initSound);
document.addEventListener('touchstart', initSound);

// ===== УТИЛИТЫ =====

// Глобальная функция для быстрого переключения mute (используется в шаблонах)
window.toggleSound = function() {
  if (!window.sound) return;
  const muted = window.sound.toggleMute();
  
  // Обновляем все кнопки звука на странице
  document.querySelectorAll('#sound-toggle, .sound-toggle').forEach(btn => {
    btn.textContent = muted ? '🔇' : '🔊';
    btn.classList.toggle('muted', muted);
  });
  
  if (!muted) window.sound.click();
  return muted;
};

// Глобальная функция для регулировки громкости
window.adjustVolume = function(step = 0.25) {
  if (!window.sound) return;
  const current = window.sound.volume;
  const next = Math.round((current + step) * 100) / 100;
  const clamped = next > 1 ? 0 : next; // циклически: 0 → 0.25 → 0.5 → 0.75 → 1 → 0
  window.sound.setVolume(clamped);
  return clamped;
};

console.log('🔊 SoundSystem загружен. Звуки активируются после первого клика.');
