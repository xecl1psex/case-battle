import sys
import subprocess
import importlib
import urllib.parse
import random
import os
import time

def install_and_import(package):
    try:
        importlib.import_module(package)
    except ImportError:
        print(f"⚠️ Библиотека {package} не найдена. Скачиваю...")
        subprocess.check_call([sys.executable, "-m", "pip", "install", package])

for lib in ["flask", "psycopg2-binary", "gunicorn", "werkzeug"]:
    install_and_import(lib)

from flask import Flask, render_template, request, jsonify, session, redirect, url_for
import database

app = Flask(__name__)

secret_key = os.environ.get('SECRET_KEY')
if not secret_key and os.environ.get('RENDER', '').lower() == 'true':
    print("❌ CRITICAL: SECRET_KEY не задан на продакшене!", file=sys.stderr)
    sys.exit(1)
app.secret_key = secret_key or 'dev_fallback_key_only_for_local'

def format_thousands(value):
    try:
        return f"{int(value):,}".replace(',', ' ')
    except (ValueError, TypeError):
        return str(value)
app.jinja_env.filters['thousands'] = format_thousands

@app.after_request
def add_no_cache_headers(response):
    response.headers['Cache-Control'] = 'no-cache, no-store, must-revalidate'
    response.headers['Pragma'] = 'no-cache'
    response.headers['Expires'] = '0'
    return response

# ★ ИНИЦИАЛИЗАЦИЯ БД + МИГРАЦИИ ★
database.init_db()
database.init_equipped_table()
database.init_achievements_db()
try:
    conn = database.get_connection()
    c = conn.cursor()
    migrations = [
        "ALTER TABLE users ADD COLUMN IF NOT EXISTS xp INTEGER DEFAULT 0",
        "ALTER TABLE users ADD COLUMN IF NOT EXISTS battle_wins INTEGER DEFAULT 0",
        "ALTER TABLE users ADD COLUMN IF NOT EXISTS battle_losses INTEGER DEFAULT 0",
        "ALTER TABLE users ADD COLUMN IF NOT EXISTS consecutive_battle_wins INTEGER DEFAULT 0",
        "ALTER TABLE users ADD COLUMN IF NOT EXISTS best_battle_streak INTEGER DEFAULT 0",
        "ALTER TABLE users ADD COLUMN IF NOT EXISTS upgrade_wins INTEGER DEFAULT 0",
        "ALTER TABLE users ADD COLUMN IF NOT EXISTS upgrade_losses INTEGER DEFAULT 0",
        "ALTER TABLE users ADD COLUMN IF NOT EXISTS consecutive_upgrade_wins INTEGER DEFAULT 0",
        "ALTER TABLE users ADD COLUMN IF NOT EXISTS contract_wins INTEGER DEFAULT 0",
        "ALTER TABLE users ADD COLUMN IF NOT EXISTS items_sold INTEGER DEFAULT 0",
        "ALTER TABLE users ADD COLUMN IF NOT EXISTS money_earned DOUBLE PRECISION DEFAULT 0",
        "ALTER TABLE users ADD COLUMN IF NOT EXISTS highest_balance DOUBLE PRECISION DEFAULT 0",
        "ALTER TABLE users ADD COLUMN IF NOT EXISTS hardest_upgrade_chance DOUBLE PRECISION DEFAULT 100",
        "ALTER TABLE users ADD COLUMN IF NOT EXISTS days_played INTEGER DEFAULT 0",
        "ALTER TABLE users ADD COLUMN IF NOT EXISTS last_login_date TEXT",
        "ALTER TABLE users ADD COLUMN IF NOT EXISTS best_win_streak INTEGER DEFAULT 0",
        "ALTER TABLE users ADD COLUMN IF NOT EXISTS current_win_streak INTEGER DEFAULT 0",
        "ALTER TABLE battles ADD COLUMN IF NOT EXISTS bots_enabled BOOLEAN DEFAULT TRUE",
        "ALTER TABLE battles ADD COLUMN IF NOT EXISTS is_private BOOLEAN DEFAULT FALSE",
        "ALTER TABLE battles ADD COLUMN IF NOT EXISTS pending_bonus_case TEXT",
        "ALTER TABLE battle_drops ADD COLUMN IF NOT EXISTS dropped_at DOUBLE PRECISION DEFAULT 0",
        "ALTER TABLE battle_drops ADD COLUMN IF NOT EXISTS inventory_id INTEGER",
    ]
    for sql in migrations:
        c.execute(sql)
    c.execute("UPDATE battles SET bots_enabled = TRUE WHERE bots_enabled IS NULL")
    c.execute("UPDATE battles SET is_private = FALSE WHERE is_private IS NULL")
    conn.commit()
    conn.close()
    print("✅ Миграции БД применены")
except Exception as e:
    print("⚠️ migration skipped:", e)

def check_rate_limit(user_id, action, max_requests=30, window_seconds=60):
    key = f"rate_{action}_{user_id}"
    now = time.time()
    if key not in session:
        session[key] = []
    session[key] = [t for t in session[key] if now - t < window_seconds]
    if len(session[key]) >= max_requests:
        return False
    session[key].append(now)
    return True

@app.before_request
def update_online_status():
    if 'user_id' in session:
        database.update_last_seen(session['user_id'])
        today = time.strftime('%Y-%m-%d')
        try:
            conn = database.get_connection()
            c = conn.cursor()
            c.execute("SELECT last_login_date FROM users WHERE id = %s", (session['user_id'],))
            row = c.fetchone()
            if row and row[0] != today:
                c.execute("UPDATE users SET last_login_date = %s WHERE id = %s", (today, session['user_id']))
                conn.commit()
                database.run_achievement_checks(session['user_id'], 'daily_login', {})
            conn.close()
        except Exception:
            pass

# ===== ИКОНКИ =====
def get_icon(weapon_type, color_hex, rarity="common"):
    accent = color_hex
    flt = ' filter="url(#g)"' if rarity in ("epic", "legendary", "mythic") else ''

    defs = f'''<defs>
      <linearGradient id="b" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0" stop-color="#4a4a72"/><stop offset=".6" stop-color="#2a2a48"/><stop offset="1" stop-color="#15152a"/>
      </linearGradient>
      <linearGradient id="a" x1="0" y1="0" x2="1" y2="0">
        <stop offset="0" stop-color="{accent}"/><stop offset="1" stop-color="{accent}" stop-opacity=".55"/>
      </linearGradient>
      <filter id="g" x="-60%" y="-60%" width="220%" height="220%">
        <feGaussianBlur stdDeviation="2.2" result="bl"/><feMerge><feMergeNode in="bl"/><feMergeNode in="SourceGraphic"/></feMerge>
      </filter>
    </defs>'''

    spark = ''
    if rarity in ("legendary", "mythic"):
        spark = f'''<path d="M16 12 l2.2 5 5 2.2 -5 2.2 -2.2 5 -2.2 -5 -5 -2.2 5 -2.2z" fill="{accent}" opacity=".9" filter="url(#g)"/>
        <path d="M104 68 l1.8 4 4 1.8 -4 1.8 -1.8 4 -1.8 -4 -4 -1.8 4 -1.8z" fill="#ffffff" opacity=".85" filter="url(#g)"/>'''
    if rarity == "mythic":
        spark += f'<circle cx="60" cy="45" r="36" fill="none" stroke="{accent}" stroke-width="1" opacity=".35" filter="url(#g)"/>'

    B = 'fill="url(#b)" stroke="#0b0b16" stroke-width="1.6" stroke-linejoin="round"'

    if weapon_type == "Пистолет":
        body = f'''<path d="M30 32 h52 q4 0 4 4 v10 q0 4 -4 4 h-30 l-5 20 q-1 4 -5 4 h-10 q-4 0 -3 -4 l5 -20 h-4 q-4 0 -4 -4 v-10 q0 -4 4 -4z" {B}/>
        <rect x="80" y="27" width="5" height="5" rx="1.5" fill="{accent}"/>
        <rect x="34" y="35" width="44" height="4" rx="2" fill="url(#a)" opacity=".9"{flt}/>
        <path d="M56 50 q1 9 -9 9" fill="none" stroke="{accent}" stroke-width="2" opacity=".8"/>'''
    elif weapon_type == "Пистолет-пулемёт":
        body = f'''<rect x="32" y="34" width="46" height="16" rx="4" {B}/>
        <rect x="78" y="38" width="18" height="7" rx="2.5" {B}/>
        <path d="M50 50 h12 l-3 22 h-11z" {B}/><path d="M38 50 h9 l-2 14 h-9z" {B}/>
        <path d="M32 40 h-12 q-4 0 -4 4 v8" fill="none" stroke="#2a2a48" stroke-width="4" stroke-linecap="round"/>
        <rect x="86" y="26" width="4" height="8" rx="1.5" fill="{accent}"{flt}/>
        <rect x="36" y="30" width="30" height="4" rx="2" fill="url(#a)" opacity=".9"{flt}/>'''
    elif weapon_type == "Дробовик":
        body = f'''<rect x="26" y="36" width="68" height="9" rx="3" {B}/>
        <rect x="26" y="47" width="40" height="8" rx="3" {B}/>
        <rect x="60" y="47" width="20" height="9" rx="3" fill="#20203a" stroke="#0b0b16" stroke-width="1.4"/>
        <path d="M64 49 v5 M70 49 v5 M76 49 v5" stroke="#0b0b16" stroke-width="1.4"/>
        <path d="M26 36 l-12 3 v14 l12 3z" {B}/><path d="M40 55 h10 l-3 14 h-9z" {B}/>
        <rect x="30" y="38" width="58" height="2.5" fill="url(#a)" opacity=".9"{flt}/>'''
    elif weapon_type in ("Винтовка", "Штурмовая винтовка"):
        body = f'''<path d="M14 34 h16 v20 h-13 q-3 0 -3 -3z" {B}/>
        <rect x="30" y="32" width="42" height="18" rx="4" {B}/><path d="M46 50 h14 l-4 22 -12 -3z" {B}/>
        <rect x="72" y="34" width="24" height="12" rx="3" {B}/>
        <path d="M76 37 v6 M82 37 v6 M88 37 v6" stroke="#0b0b16" stroke-width="1.5"/>
        <rect x="96" y="37" width="16" height="6" rx="2" {B}/>
        <rect x="40" y="22" width="20" height="9" rx="3" fill="#101024" stroke="#0b0b16" stroke-width="1.4"/>
        <circle cx="59" cy="26.5" r="3" fill="{accent}"{flt}/>
        <rect x="34" y="35" width="34" height="3" fill="url(#a)" opacity=".9"{flt}/>'''
    elif weapon_type == "Снайперская":
        body = f'''<path d="M10 32 h18 v22 h-14 q-4 0 -4 -4z" {B}/>
        <rect x="14" y="25" width="12" height="7" rx="2" {B}/>
        <rect x="28" y="34" width="40" height="16" rx="4" {B}/>
        <rect x="68" y="38" width="42" height="6" rx="2.5" {B}/>
        <rect x="108" y="36" width="7" height="10" rx="2" {B}/>
        <rect x="34" y="20" width="34" height="11" rx="5" fill="#0e1622" stroke="#0b0b16" stroke-width="1.4"/>
        <circle cx="66" cy="25.5" r="4" fill="{accent}"{flt}/>
        <path d="M74 44 l-7 16 M80 44 l7 16" stroke="#2a2a48" stroke-width="3" stroke-linecap="round"/>
        <path d="M40 50 h12 l-2 14 h-10z" {B}/>
        <rect x="32" y="37" width="32" height="2.5" fill="url(#a)" opacity=".9"{flt}/>'''
    elif weapon_type == "Нож":
        body = f'''<path d="M64 14 L76 20 L60 54 L50 48 Z" {B}/>
        <path d="M66 18 L58 50" stroke="#ffffff" stroke-width="1.2" opacity=".7"/>
        <path d="M64 14 L76 20 L60 54" fill="none" stroke="{accent}" stroke-width="1.4"{flt}/>
        <path d="M46 46 l16 8 -3 7 -16 -8z" fill="#20203a" stroke="#0b0b16" stroke-width="1.4"/>
        <path d="M44 54 l14 7 -7 17 -13 -6z" fill="#14142a" stroke="#0b0b16" stroke-width="1.5"/>
        <path d="M46 58 l10 5 M44 63 l10 5" stroke="{accent}" stroke-width="1" opacity=".6"/>
        <circle cx="40" cy="74" r="3" fill="{accent}"{flt}/>'''
    elif weapon_type == "Перчатки":
        body = f'''<path d="M46 26 h26 q7 0 7 7 v24 q0 7 -7 7 h-26 q-7 0 -7 -7 v-24 q0 -7 7 -7z" {B}/>
        <path d="M39 34 q-9 2 -9 11 q0 7 9 7" {B}/>
        <rect x="44" y="64" width="34" height="10" rx="3" fill="#101024" stroke="#0b0b16" stroke-width="1.4"/>
        <circle cx="52" cy="33" r="2.4" fill="{accent}"{flt}/>
        <circle cx="60" cy="31.5" r="2.4" fill="{accent}"{flt}/>
        <circle cx="68" cy="33" r="2.4" fill="{accent}"{flt}/>
        <path d="M50 46 h22 M50 52 h22" stroke="#0b0b16" stroke-width="1.5"/>
        <rect x="46" y="28" width="30" height="3" fill="url(#a)" opacity=".9"{flt}/>'''
    elif weapon_type == "Торс":
        body = f'''<path d="M42 20 l10 -6 h16 l10 6 8 8 -5 40 q-1 6 -8 6 h-26 q-7 0 -8 -6 l-5 -40z" {B}/>
        <path d="M44 22 l8 10 M76 22 l-8 10" stroke="#0b0b16" stroke-width="3"/>
        <path d="M60 16 v58" stroke="{accent}" stroke-width="1.4" opacity=".85"{flt}/>
        <rect x="46" y="34" width="12" height="10" rx="2" fill="#20203a" stroke="#0b0b16" stroke-width="1.3"/>
        <rect x="62" y="34" width="12" height="10" rx="2" fill="#20203a" stroke="#0b0b16" stroke-width="1.3"/>
        <rect x="46" y="50" width="12" height="10" rx="2" fill="#20203a" stroke="#0b0b16" stroke-width="1.3"/>
        <rect x="62" y="50" width="12" height="10" rx="2" fill="#20203a" stroke="#0b0b16" stroke-width="1.3"/>'''
    elif weapon_type == "Ноги":
        body = f'''<rect x="44" y="14" width="32" height="12" rx="3" {B}/>
        <path d="M46 26 h13 l-2 48 h-13z" {B}/><path d="M61 26 h13 l2 48 h-13z" {B}/>
        <rect x="56" y="16" width="8" height="6" rx="1.5" fill="{accent}"{flt}/>
        <rect x="48" y="34" width="8" height="10" rx="2" fill="#20203a" stroke="#0b0b16" stroke-width="1.3"/>
        <rect x="64" y="34" width="8" height="10" rx="2" fill="#20203a" stroke="#0b0b16" stroke-width="1.3"/>
        <path d="M50 58 h8 M63 58 h8" stroke="{accent}" stroke-width="1.2" opacity=".7"/>'''
    elif weapon_type == "Голова":
        body = f'''<path d="M36 46 q0 -28 24 -28 q24 0 24 28 v6 q0 12 -14 12 h-20 q-14 0 -14 -12z" {B}/>
        <path d="M40 42 q20 -7 40 0 v10 q-20 7 -40 0z" fill="#080812" stroke="#0b0b16" stroke-width="1.4"/>
        <path d="M43 44 q17 -5 34 0 v6 q-17 5 -34 0z" fill="url(#a)" opacity=".9"{flt}/>
        <path d="M60 18 v-6" stroke="#20203a" stroke-width="3"/>
        <circle cx="60" cy="10" r="2.5" fill="{accent}"{flt}/>
        <path d="M42 60 h10 M68 60 h10" stroke="{accent}" stroke-width="1.3" opacity=".7"/>'''
    else:
        body = f'<circle cx="60" cy="45" r="22" {B}/><circle cx="60" cy="45" r="10" fill="{accent}"{flt}/>'

    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 90" width="120" height="90">{defs}{body}{spark}</svg>'''
    return f"data:image/svg+xml;charset=utf-8,{urllib.parse.quote(svg)}"

RARITY_NAMES = {
    "common": "Обычный", "uncommon": "Необычный", "rare": "Редкий",
    "epic": "Эпический", "legendary": "Легендарный", "mythic": "Мифический"
}
RARITY_COLORS = {
    "common": "#8a8a8a", "uncommon": "#1a8a1a", "rare": "#3a7aff",
    "epic": "#b03aff", "legendary": "#ff8c00", "mythic": "#ff0000"
}
SLOT_MAP = {
    "Пистолет": "weapon", "Пистолет-пулемёт": "weapon", "Дробовик": "weapon",
    "Винтовка": "weapon", "Штурмовая винтовка": "weapon", "Снайперская": "weapon",
    "Нож": "weapon", "Перчатки": "gloves", "Торс": "torso",
    "Ноги": "legs", "Голова": "headgear"
}

def item_type_from_name(name):
    for t in sorted(SLOT_MAP.keys(), key=len, reverse=True):
        if name.startswith(t):
            return t
    return None

# ===== ГЕНЕРАЦИЯ ПРЕДМЕТОВ =====
ALL_ITEMS = []
WEAPON_TYPES = [
    "Пистолет", "Пистолет-пулемёт", "Дробовик", "Винтовка",
    "Штурмовая винтовка", "Снайперская", "Нож", "Перчатки",
    "Торс", "Ноги", "Голова"
]

prices = []
for p in range(1, 10, 1): prices.append(p)
for p in range(10, 100, 5): prices.append(p)
for p in range(100, 1000, 10): prices.append(p)
for p in range(1000, 10000, 50): prices.append(p)
for p in range(10000, 50000, 100): prices.append(p)
for p in range(50000, 200000, 250): prices.append(p)
for p in range(200000, 500000, 500): prices.append(p)
for p in range(500000, 1000000, 1000): prices.append(p)
for p in range(1000000, 10000001, 5000): prices.append(p)

rarity_price_ranges = {
    "common": [p for p in prices if p <= 80],
    "uncommon": [p for p in prices if 90 <= p <= 300],
    "rare": [p for p in prices if 310 <= p <= 800],
    "epic": [p for p in prices if 900 <= p <= 4000],
    "legendary": [p for p in prices if 5000 <= p <= 20000],
    "mythic": [p for p in prices if p >= 25000]
}

ADJECTIVES = [
    "Багровый", "Лазурный", "Изумрудный", "Золотой", "Серебряный", "Алмазный", "Рубиновый", "Сапфировый",
    "Янтарный", "Топазовый", "Аметистовый", "Жемчужный", "Бронзовый", "Платиновый", "Титановый", "Стальной",
    "Гранитный", "Обсидиановый", "Неоновый", "Плазменный", "Космический", "Лунный", "Солнечный", "Звёздный",
    "Теневой", "Молниевой", "Огненный", "Ледяной", "Ветреный", "Земляной", "Водяной", "Древний", "Могучий",
    "Священный", "Проклятый", "Дикий", "Безжалостный", "Смертельный", "Бесконечный", "Вечный", "Глубинный",
    "Раскалённый", "Леденящий", "Бушующий", "Неукротимый", "Призрачный", "Скрытый", "Благородный", "Королевский"
]
NOUNS = [
    "Пламя", "Лёд", "Гром", "Молния", "Шторм", "Вихрь", "Предел", "Бездна", "Хаос", "Порядок",
    "Свет", "Тьма", "Каратель", "Демон", "Ангел", "Торнадо", "Ураган", "Скала", "Гранит", "Смерч",
    "Клык", "Коготь", "Зверь", "Призрак", "Фантом", "Космос", "Искра", "Огонь", "Вода", "Земля",
    "Воздух", "Ночь", "День", "Ярость", "Гнев", "Сокол", "Орёл", "Дракон", "Волк", "Тигр",
    "Лев", "Феникс", "Гидра", "Цербер", "Титан", "Колосс", "Легенда"
]

for t in WEAPON_TYPES:
    for r in RARITY_NAMES.keys():
        if t in ["Нож", "Перчатки"] and r in ["common", "uncommon", "rare"]:
            continue
        if t in ["Торс", "Ноги", "Голова"] and r in ["mythic"]:
            continue
        min_price_override = 200 if t in ["Нож", "Перчатки"] else 0
        available = [p for p in rarity_price_ranges[r] if p >= min_price_override]
        if not available:
            available = [p for p in prices if p >= min_price_override]
        count = 12 if r in ["common", "uncommon"] else 15
        for _ in range(count):
            price = random.choice(available)
            name = f"{t} «{random.choice(ADJECTIVES)} {random.choice(NOUNS)}»"
            ALL_ITEMS.append({
                "name": name, "type": t, "price": price, "rarity": r,
                "image": get_icon(t, RARITY_COLORS[r], r), "slot": SLOT_MAP.get(t)
            })

ALL_ITEMS.sort(key=lambda x: x['price'])

def refresh_inventory_icons():
    lookup = {}
    for it in ALL_ITEMS:
        lookup[(it['name'], float(it['price']), it['rarity'])] = it['image']
    try:
        conn = database.get_connection()
        c = conn.cursor()
        c.execute("SELECT id, name, price, rarity FROM inventory")
        rows = c.fetchall()
        for rid, name, price, rarity in rows:
            img = lookup.get((name.replace(' (Апгрейд)', ''), float(price), rarity))
            if img:
                c.execute("UPDATE inventory SET image = %s WHERE id = %s", (img, rid))
        conn.commit()
        conn.close()
    except Exception as e:
        print("⚠️ icon refresh skipped:", e)

refresh_inventory_icons()

# ===== ДРОП-ЛИСТЫ И КЕЙСЫ =====
def generate_case_drop(case_price, items_count=50):
    if case_price <= 20:
        min_multiplier, abs_min_price, max_multiplier, cheap_threshold, trash_ratio = 0.05, 0.0, 5, 0.8, 0.70
        jackpot_range = (100, 1500)
    elif case_price <= 50:
        min_multiplier, abs_min_price, max_multiplier, cheap_threshold, trash_ratio = 0.05, 2.5, 6, 0.7, 0.60
        jackpot_range = (500, 3000)
    elif case_price <= 100:
        min_multiplier, abs_min_price, max_multiplier, cheap_threshold, trash_ratio = 0.10, 10.0, 8, 0.6, 0.45
        jackpot_range = (2000, 10000)
    elif case_price <= 500:
        min_multiplier, abs_min_price, max_multiplier, cheap_threshold, trash_ratio = 0.15, 0.0, 12, 0.6, 0.30
        jackpot_range = (5000, 50000)
    elif case_price <= 2000:
        min_multiplier, abs_min_price, max_multiplier, cheap_threshold, trash_ratio = 0.30, 0.0, 16, 0.5, 0.15
        jackpot_range = (50000, 200000)
    elif case_price <= 10000:
        min_multiplier, abs_min_price, max_multiplier, cheap_threshold, trash_ratio = 0.30, 0.0, 20, 0.4, 0.10
        jackpot_range = (100000, 1000000)
    else:
        min_multiplier, abs_min_price, max_multiplier, cheap_threshold, trash_ratio = 0.25, 0.0, 30, 0.3, 0.08
        jackpot_range = (500000, 10000000)

    min_price = max(case_price * min_multiplier, abs_min_price)
    max_price = case_price * max_multiplier
    jackpot_candidates = [item for item in ALL_ITEMS if jackpot_range[0] <= item['price'] <= jackpot_range[1]]
    random.shuffle(jackpot_candidates)
    jackpots = jackpot_candidates[:3]
    normal_count = items_count - len(jackpots)
    valid_items = [item for item in ALL_ITEMS if min_price <= item['price'] <= max_price and item not in jackpots]
    if len(valid_items) < normal_count:
        valid_items = [item for item in ALL_ITEMS if min_price <= item['price'] <= case_price * (max_multiplier + 5) and item not in jackpots]
    if len(valid_items) < normal_count:
        valid_items = [item for item in ALL_ITEMS if item not in jackpots]
    cheap_items = [item for item in valid_items if item['price'] <= case_price * cheap_threshold]
    random.shuffle(cheap_items)
    normal_pool = cheap_items[:min(int(normal_count * trash_ratio), len(cheap_items))]
    remaining = normal_count - len(normal_pool)
    if remaining > 0:
        other_items = [item for item in valid_items if item not in normal_pool]
        random.shuffle(other_items)
        normal_pool.extend(other_items[:remaining])
    while len(normal_pool) < normal_count:
        normal_pool.append(random.choice(ALL_ITEMS))
    selected = jackpots + normal_pool
    random.shuffle(selected)
    weights = [1000 / ((item['price'] + 1) ** 0.45) * random.uniform(0.9, 1.1) for item in selected]
    total_weight = sum(weights)
    chances = [round((w / total_weight) * 100, 2) for w in weights]
    diff = 100.0 - sum(chances)
    if diff != 0:
        chances[-1] = round(chances[-1] + diff, 2)
    chances = [float(f"{c:.2f}") for c in chances]
    drop_list = [{
        "name": item["name"], "type": item["type"], "price": item["price"],
        "chance": chances[i], "rarity": item["rarity"], "image": item["image"]
    } for i, item in enumerate(selected)]
    drop_list.sort(key=lambda x: x["chance"], reverse=True)
    return drop_list

CASES = {
    "entry": {"name": "Входной билет", "price": 10, "image": get_icon("Пистолет", "#8a8a8a"), "drop_list": generate_case_drop(10, 50)},
    "starter": {"name": "Новичок", "price": 15, "image": get_icon("Пистолет", "#8a8a8a"), "drop_list": generate_case_drop(15, 50)},
    "common": {"name": "Базовый кейс", "price": 25, "image": get_icon("Пистолет", "#8a8a8a"), "drop_list": generate_case_drop(25, 50)},
    "classic": {"name": "Классический кейс", "price": 50, "image": get_icon("Пистолет", "#8a8a8a"), "drop_list": generate_case_drop(50, 50)},
    "cyberpunk": {"name": "Киберпанк 2077", "price": 100, "image": get_icon("Пистолет-пулемёт", "#3a7aff"), "drop_list": generate_case_drop(100, 50)},
    "space": {"name": "Космическая бездна", "price": 250, "image": get_icon("Винтовка", "#b03aff"), "drop_list": generate_case_drop(250, 50)},
    "firestorm": {"name": "Огненный шторм", "price": 500, "image": get_icon("Дробовик", "#ff8c00"), "drop_list": generate_case_drop(500, 50)},
    "frostbite": {"name": "Ледяная стужа", "price": 800, "image": get_icon("Снайперская", "#3a7aff"), "drop_list": generate_case_drop(800, 50)},
    "melee": {"name": "Клинки и перчатки", "price": 1200, "image": get_icon("Нож", "#b03aff"), "drop_list": generate_case_drop(1200, 50)},
    "lightning": {"name": "Гром и молния", "price": 1000, "image": get_icon("Перчатки", "#b03aff"), "drop_list": generate_case_drop(1000, 50)},
    "pyro": {"name": "Пиромант", "price": 1800, "image": get_icon("Дробовик", "#ff8c00"), "drop_list": generate_case_drop(1800, 50)},
    "cryo": {"name": "Криомант", "price": 3200, "image": get_icon("Винтовка", "#3a7aff"), "drop_list": generate_case_drop(3200, 50)},
    "ash": {"name": "Пепел", "price": 2500, "image": get_icon("Снайперская", "#3a7aff"), "drop_list": generate_case_drop(2500, 50)},
    "void": {"name": "Пустота", "price": 4500, "image": get_icon("Нож", "#ff0000"), "drop_list": generate_case_drop(4500, 50)},
    "legend": {"name": "Легендарный арсенал", "price": 2000, "image": get_icon("Штурмовая винтовка", "#ff8c00"), "drop_list": generate_case_drop(2000, 50)},
    "mythic": {"name": "Мифический предел", "price": 3500, "image": get_icon("Нож", "#ff0000"), "drop_list": generate_case_drop(3500, 50)},
    "golden": {"name": "Золотая лихорадка", "price": 5000, "image": get_icon("Пистолет", "#ff8c00"), "drop_list": generate_case_drop(5000, 50)},
    "titan": {"name": "Титан", "price": 7500, "image": get_icon("Перчатки", "#ff0000"), "drop_list": generate_case_drop(7500, 50)},
    "shadow": {"name": "Теневой охотник", "price": 10000, "image": get_icon("Снайперская", "#b03aff"), "drop_list": generate_case_drop(10000, 50)},
    "eternal": {"name": "Вечность", "price": 15000, "image": get_icon("Штурмовая винтовка", "#ff8c00"), "drop_list": generate_case_drop(15000, 50)},
    "abyss": {"name": "Бездна", "price": 25000, "image": get_icon("Нож", "#ff0000"), "drop_list": generate_case_drop(25000, 50)},
    "dragon": {"name": "Драконья сокровищница", "price": 50000, "image": get_icon("Дробовик", "#ff8c00"), "drop_list": generate_case_drop(50000, 50)},
    "immortal": {"name": "Бессмертный арсенал", "price": 100000, "image": get_icon("Винтовка", "#b03aff"), "drop_list": generate_case_drop(100000, 50)},
    "godlike": {"name": "Божественный предел", "price": 500000, "image": get_icon("Нож", "#ff0000"), "drop_list": generate_case_drop(500000, 50)},
    "omega": {"name": "Омега-кейс", "price": 1000000, "image": get_icon("Штурмовая винтовка", "#ff0000"), "drop_list": generate_case_drop(1000000, 50)}
}

AUTO_OPEN_AFTER = 45
SPIN_GRACE = 6.0

def roll_case_drop(case_type):
    case = CASES[case_type]
    roll = random.uniform(0, 100)
    cum = 0
    for it in case['drop_list']:
        cum += it['chance']
        if roll <= cum:
            return it
    return case['drop_list'][-1]

# ===== БОТЫ =====
def bot_tick(battle_id):
    try:
        meta = database.get_battle_meta(battle_id)
    except Exception:
        return
    if not meta or meta['status'] != 'active':
        return
    rnd = meta['current_round']
    now = time.time()
    for bid, bname in database.get_bots_without_drop(battle_id, rnd):
        offset = 2 + (abs(bid) % 5) * 1.2
        if now - (meta['round_started_at'] or 0) < offset:
            continue
        item = roll_case_drop(meta['case_type'])
        if database.record_battle_drop(battle_id, rnd, bid, item):
            database.add_drop_feed(bid, bname, item['name'], item['price'],
                                   item.get('image', ''), CASES[meta['case_type']]['name'])

# ===== СТРАНИЦЫ =====
@app.route('/')
def index():
    if 'user_id' not in session:
        return redirect(url_for('login_page'))
    user_data = database.get_user_data(session['user_id'])
    if not user_data:
        return redirect(url_for('login_page'))
    return render_template('index.html', balance=user_data['balance'], feed=database.get_drop_feed(15),
                           now=time.time(), online_users=database.get_online_users(),
                           display_name=user_data['display_name'], page='home',
                           lvl=database.level_info(user_data['xp']))

@app.route('/login', methods=['GET', 'POST'])
def login_page():
    if request.method == 'POST':
        result = database.login_user(request.form.get('username'), request.form.get('password'))
        if result['success']:
            session['user_id'] = result['user_id']
            return redirect(url_for('index'))
        return render_template('login.html', error=result['message'])
    return render_template('login.html', error=None, page='login')

@app.route('/register', methods=['POST'])
def register_page():
    result = database.register_user(request.form.get('username'), request.form.get('password'), request.form.get('display_name'))
    if result['success']:
        session['user_id'] = result['user_id']
        return redirect(url_for('index'))
    return render_template('login.html', error=result['message'], page='login')

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login_page'))

@app.route('/cases')
def cases():
    if 'user_id' not in session:
        return redirect(url_for('login_page'))
    user_data = database.get_user_data(session['user_id'])
    if not user_data:
        return redirect(url_for('login_page'))
    return render_template('cases.html', cases=CASES, balance=user_data['balance'], feed=database.get_drop_feed(15),
                           now=time.time(), online_users=database.get_online_users(), page='cases')

@app.route('/case/<case_type>')
def case_page(case_type):
    if 'user_id' not in session:
        return redirect(url_for('login_page'))
    case = CASES.get(case_type)
    if not case:
        return "Кейс не найден", 404
    user_data = database.get_user_data(session['user_id'])
    if not user_data:
        return redirect(url_for('login_page'))
    return render_template('case_page.html', case=case, case_type=case_type, balance=user_data['balance'],
                           RARITY_COLORS=RARITY_COLORS, RARITY_NAMES=RARITY_NAMES, feed=database.get_drop_feed(15),
                           now=time.time(), online_users=database.get_online_users(), page='cases')

@app.route('/upgrade')
def upgrade():
    if 'user_id' not in session:
        return redirect(url_for('login_page'))
    user_data = database.get_user_data(session['user_id'])
    if not user_data:
        return redirect(url_for('login_page'))
    return render_template('upgrade.html', inventory=database.get_inventory(session['user_id']), all_skins=ALL_ITEMS,
                           balance=user_data['balance'], RARITY_COLORS=RARITY_COLORS, RARITY_NAMES=RARITY_NAMES,
                           feed=database.get_drop_feed(15), now=time.time(), online_users=database.get_online_users(), page='upgrade')

@app.route('/contracts')
def contracts():
    if 'user_id' not in session:
        return redirect(url_for('login_page'))
    user_data = database.get_user_data(session['user_id'])
    if not user_data:
        return redirect(url_for('login_page'))
    return render_template('contracts.html', inventory=database.get_inventory(session['user_id']), all_skins=ALL_ITEMS,
                           balance=user_data['balance'], RARITY_COLORS=RARITY_COLORS, RARITY_NAMES=RARITY_NAMES,
                           feed=database.get_drop_feed(15), now=time.time(), online_users=database.get_online_users(), page='contracts')

@app.route('/profile')
def profile():
    if 'user_id' not in session:
        return redirect(url_for('login_page'))
    user_data = database.get_user_data(session['user_id'])
    if not user_data:
        return redirect(url_for('login_page'))
    return render_template('profile.html', stats=user_data, inventory=database.get_inventory(session['user_id']),
                           balance=user_data['balance'], feed=database.get_drop_feed(20),
                           RARITY_COLORS=RARITY_COLORS, RARITY_NAMES=RARITY_NAMES, now=time.time(),
                           online_users=database.get_online_users(), page='profile',
                           display_name=user_data['display_name'],
                           lvl=database.level_info(user_data['xp']))

@app.route('/battle')
def battle_lobby():
    if 'user_id' not in session:
        return redirect(url_for('login_page'))
    user_data = database.get_user_data(session['user_id'])
    if not user_data:
        return redirect(url_for('login_page'))
    return render_template('battle.html', cases=CASES, balance=user_data['balance'],
                           display_name=user_data['display_name'], feed=database.get_drop_feed(15),
                           now=time.time(), online_users=database.get_online_users(), page='battle')

@app.route('/achievements')
def achievements_page():
    if 'user_id' not in session:
        return redirect(url_for('login_page'))
    user_data = database.get_user_data(session['user_id'])
    if not user_data:
        return redirect(url_for('login_page'))
    achievements = database.get_user_achievements(session['user_id'])
    summary = database.get_achievements_summary(session['user_id'])
    categories = {}
    for a in achievements:
        categories.setdefault(a['category'], []).append(a)
    category_names = {
        'cases': '📦 Кейсы', 'rarity': '✨ Редкость', 'money': '💰 Деньги',
        'upgrade': '⬆️ Апгрейды', 'contract': '📜 Контракты',
        'battle': '⚔️ Баттлы', 'other': '🎯 Прочее'
    }
    return render_template('achievements.html', categories=categories, category_names=category_names,
                           summary=summary, balance=user_data['balance'], display_name=user_data['display_name'],
                           feed=database.get_drop_feed(15), now=time.time(),
                           online_users=database.get_online_users(), page='achievements')

@app.route('/leaderboard')
def leaderboard_page():
    if 'user_id' not in session:
        return redirect(url_for('login_page'))
    user_data = database.get_user_data(session['user_id'])
    category = request.args.get('cat', 'balance')
    if category not in ['balance', 'total_won', 'cases_opened', 'battle_wins']:
        category = 'balance'
    column_map = {'balance': 'balance', 'total_won': 'total_won', 'cases_opened': 'cases_opened', 'battle_wins': 'battle_wins'}
    column = column_map[category]
    cat_names = {'balance': '💰 По балансу', 'total_won': '🏆 По выиграно', 'cases_opened': '📦 По кейсам', 'battle_wins': '⚔️ По победам'}
    conn = database.get_connection()
    c = conn.cursor()
    c.execute(f"SELECT id, display_name, {column} FROM users ORDER BY {column} DESC LIMIT 50")
    top = [{"id": r[0], "name": r[1], "value": r[2]} for r in c.fetchall()]
    c.execute(f"SELECT COUNT(*) + 1 FROM users WHERE {column} > (SELECT {column} FROM users WHERE id = %s)", (session['user_id'],))
    my_rank = c.fetchone()[0]
    conn.close()
    return render_template('leaderboard.html', top=top, my_rank=my_rank, category=category,
                           cat_name=cat_names[category], cat_names=cat_names, balance=user_data['balance'],
                           display_name=user_data['display_name'], feed=database.get_drop_feed(15),
                           now=time.time(), online_users=database.get_online_users(), page='leaderboard')

# ===== API: КЕЙСЫ =====
@app.route('/api/open_case', methods=['POST'])
def open_case():
    if 'user_id' not in session:
        return jsonify({"success": False, "message": "Не авторизован"})
    user_id = session['user_id']
    if not check_rate_limit(user_id, 'open_case', max_requests=30, window_seconds=60):
        return jsonify({"success": False, "message": "Слишком много запросов. Подождите минуту."})
    case_type = request.json.get('case_type')
    case = CASES.get(case_type)
    if not case:
        return jsonify({"success": False, "message": "Кейс не найден"})
    user_data = database.get_user_data(user_id)
    if not user_data:
        return jsonify({"success": False, "message": "Пользователь не найден"})
    if user_data['balance'] < case['price']:
        return jsonify({"success": False, "message": "Недостаточно средств"})

    new_balance = user_data['balance'] - case['price']
    database.update_balance(user_id, -case['price'])
    database.add_transaction(user_id, 'case_spend', -case['price'], new_balance, f"Открытие кейса: {case['name']}")

    roll = random.uniform(0, 100)
    cum = 0
    won_item = None
    for item in case['drop_list']:
        cum += item['chance']
        if roll <= cum:
            won_item = item
            break

    reel_items = []
    for i in range(60):
        reel_items.append(won_item if i == 45 else random.choice(case['drop_list']))

    new_item_id = database.add_item(user_id, won_item['name'], won_item['price'], won_item['rarity'], won_item.get('image', ''))
    database.update_stats(user_id, spent=case['price'], won=won_item['price'], cases=1, spent_cases=case['price'], won_cases=won_item['price'])
    database.add_transaction(user_id, 'case_win', won_item['price'], new_balance, f"Выбит скин: {won_item['name']}")
    database.add_drop_feed(user_id, user_data['display_name'], won_item['name'], won_item['price'], won_item.get('image', ''), case['name'])
    database.add_xp(user_id, 10)
    database.run_achievement_checks(user_id, 'case_opened', {'rarity': won_item['rarity'], 'item_price': won_item['price'], 'case_price': case['price']})
    database.run_achievement_checks(user_id, 'inventory_check', {'count': len(database.get_inventory(user_id))})

    return jsonify({"success": True, "item": won_item, "item_id": new_item_id,
                    "balance": database.get_user_data(user_id)['balance'], "reel": reel_items,
                    "lvl": database.level_info(database.get_user_data(user_id)['xp'])})

@app.route('/api/open_case_multi', methods=['POST'])
def open_case_multi():
    if 'user_id' not in session:
        return jsonify({"success": False, "message": "Не авторизован"})
    user_id = session['user_id']
    if not check_rate_limit(user_id, 'open_case', max_requests=30, window_seconds=60):
        return jsonify({"success": False, "message": "Слишком много запросов. Подождите минуту."})
    data = request.json
    case_type = data.get('case_type')
    count = int(data.get('count', 1))
    if count < 1 or count > 10:
        return jsonify({"success": False, "message": "От 1 до 10 кейсов за раз"})
    case = CASES.get(case_type)
    if not case:
        return jsonify({"success": False, "message": "Кейс не найден"})
    total_cost = case['price'] * count
    user_data = database.get_user_data(user_id)
    if not user_data:
        return jsonify({"success": False, "message": "Пользователь не найден"})
    if user_data['balance'] < total_cost:
        return jsonify({"success": False, "message": "Недостаточно средств"})

    new_balance = user_data['balance'] - total_cost
    database.update_balance(user_id, -total_cost)
    database.add_transaction(user_id, 'case_spend', -total_cost, new_balance, f"Открытие ×{count}: {case['name']}")

    results = []
    total_won = 0
    for i in range(count):
        roll = random.uniform(0, 100)
        cum = 0
        won_item = None
        for item in case['drop_list']:
            cum += item['chance']
            if roll <= cum:
                won_item = item
                break
        item_id = database.add_item(user_id, won_item['name'], won_item['price'], won_item['rarity'], won_item.get('image', ''))
        database.update_stats(user_id, spent=case['price'], won=won_item['price'], cases=1, spent_cases=case['price'], won_cases=won_item['price'])
        database.add_drop_feed(user_id, user_data['display_name'], won_item['name'], won_item['price'], won_item.get('image', ''), case['name'])
        database.add_xp(user_id, 10)
        database.run_achievement_checks(user_id, 'case_opened', {'rarity': won_item['rarity'], 'item_price': won_item['price'], 'case_price': case['price']})
        results.append({"id": item_id, "name": won_item['name'], "price": won_item['price'],
                        "rarity": won_item['rarity'], "image": won_item['image']})
        total_won += won_item['price']

    database.add_transaction(user_id, 'case_win', total_won, new_balance, f"Дроп ×{count}: {total_won}")
    database.run_achievement_checks(user_id, 'inventory_check', {'count': len(database.get_inventory(user_id))})
    return jsonify({"success": True, "items": results, "total_won": total_won,
                    "total_cost": total_cost, "balance": database.get_user_data(user_id)['balance']})

# ===== API: АПГРЕЙД =====
@app.route('/api/upgrade', methods=['POST'])
def upgrade_item():
    if 'user_id' not in session:
        return jsonify({"success": False, "message": "Не авторизован"})
    user_id = session['user_id']
    data = request.json
    source_item_ids = data.get('source_item_ids', [])
    target_item_name = data.get('target_item_name')
    target_item_price = data.get('target_item_price')
    if len(source_item_ids) < 1 or len(source_item_ids) > 6:
        return jsonify({"success": False, "message": "Выберите от 1 до 6 скинов"})
    inventory = database.get_inventory(user_id)
    source_items = [i for i in inventory if i['id'] in source_item_ids]
    if len(source_items) != len(source_item_ids):
        return jsonify({"success": False, "message": "Некоторые скины не найдены"})
    target_item = next((s for s in ALL_ITEMS if s['name'] == target_item_name and s['price'] == target_item_price), None)
    if not target_item:
        return jsonify({"success": False, "message": "Целевой скин не найден"})
    current_price = sum(int(i['price']) for i in source_items)
    target_price = int(target_item['price'])
    if target_price <= current_price:
        return jsonify({"success": False, "message": "Целевой скин должен быть дороже суммы выбранных"})
    chance = round(min((current_price / target_price) * 100, 95), 2)
    if chance <= 0:
        return jsonify({"success": False, "message": "Шанс 0.00%!"})
    final_roll = random.uniform(0, 100)
    success = final_roll <= chance
    user_data = database.get_user_data(user_id)
    balance_after = user_data['balance']
    database.add_xp(user_id, 15)
    if success:
        database.add_xp(user_id, 25)
        for item in source_items:
            database.remove_item(user_id, item['id'])
        database.add_item(user_id, f"{target_item['name']} (Апгрейд)", target_price, target_item['rarity'], target_item.get('image', ''))
        message = f"✅ Успех! Ты получил {target_item['name']}!"
        database.add_transaction(user_id, 'upgrade_win', target_price, balance_after, f"Апгрейд: {target_item['name']}")
        database.update_stats(user_id, spent=current_price, won=target_price, upgrades=1, spent_upgrades=current_price, won_upgrades=target_price)
        database.add_drop_feed(user_id, user_data['display_name'], target_item['name'], target_price, target_item.get('image', ''), "Апгрейд")
    else:
        for item in source_items:
            database.remove_item(user_id, item['id'])
        message = "💥 Апгрейд провалился! Все выбранные скины сгорели."
        database.add_transaction(user_id, 'upgrade_fail', -current_price, balance_after, "Апгрейд провален")
        database.update_stats(user_id, spent=current_price, won=0, upgrades=1, spent_upgrades=current_price, won_upgrades=0)
    database.run_achievement_checks(user_id, 'upgrade_done', {'success': success, 'chance': chance})
    return jsonify({"success": True, "chance": chance, "final_roll": final_roll, "is_win": success,
                    "message": message, "balance": database.get_user_data(user_id)['balance'],
                    "inventory": database.get_inventory(user_id)})

# ===== API: ПРОДАЖА =====
@app.route('/api/sell_item', methods=['POST'])
def sell_item():
    if 'user_id' not in session:
        return jsonify({"success": False, "message": "Не авторизован"})
    user_id = session['user_id']
    item_id = request.json.get('item_id')
    inventory = database.get_inventory(user_id)
    item = next((i for i in inventory if i['id'] == item_id), None)
    if not item:
        return jsonify({"success": False, "message": "Предмет не найден"})
    price = item['price']
    database.remove_item(user_id, item_id)
    database.update_balance(user_id, price)
    user_data = database.get_user_data(user_id)
    database.add_transaction(user_id, 'sell', price, user_data['balance'], f"Продажа: {item['name']}")
    database.run_achievement_checks(user_id, 'item_sold', {'price': price})
    return jsonify({"success": True, "price": price, "balance": user_data['balance']})

@app.route('/api/sell_items', methods=['POST'])
def sell_items():
    if 'user_id' not in session:
        return jsonify({"success": False, "message": "Не авторизован"})
    user_id = session['user_id']
    ids = request.json.get('item_ids', [])
    total = 0
    for iid in ids:
        price = database.sell_item(user_id, iid)
        if price:
            total += price
            database.run_achievement_checks(user_id, 'item_sold', {'price': price})
    return jsonify({"success": True, "total": total, "sold": len(ids),
                    "balance": database.get_user_data(user_id)['balance']})

@app.route('/api/sell_all', methods=['POST'])
def sell_all():
    if 'user_id' not in session:
        return jsonify({"success": False, "message": "Не авторизован"})
    user_id = session['user_id']
    total = 0
    for item in database.get_inventory(user_id):
        total += database.sell_item(user_id, item['id'])
    return jsonify({"success": True, "total": total, "balance": database.get_user_data(user_id)['balance']})

# ===== API: БАЛАНС / КОНТРАКТЫ / ПРОЧЕЕ =====
@app.route('/api/deposit', methods=['POST'])
def deposit():
    if 'user_id' not in session:
        return jsonify({"success": False, "message": "Не авторизован"})
    user_id = session['user_id']
    amount = int(request.json.get('amount', 0))
    if amount <= 0:
        return jsonify({"success": False, "message": "Сумма должна быть больше 0"})
    if amount > 1000000:
        return jsonify({"success": False, "message": "Слишком большая сумма"})
    user_data = database.get_user_data(user_id)
    database.update_balance(user_id, amount)
    database.add_transaction(user_id, 'deposit', amount, user_data['balance'] + amount, "Пополнение баланса")
    return jsonify({"success": True, "balance": database.get_user_data(user_id)['balance']})

@app.route('/api/balance', methods=['GET'])
def get_balance_api():
    if 'user_id' not in session:
        return jsonify({"balance": 0})
    user_data = database.get_user_data(session['user_id'])
    return jsonify({"balance": user_data['balance'] if user_data else 0})

@app.route('/api/contract', methods=['POST'])
def contract():
    if 'user_id' not in session:
        return jsonify({"success": False, "message": "Не авторизован"})
    user_id = session['user_id']
    data = request.json
    item_ids = data.get('item_ids', [])
    difficulty = data.get('difficulty', 'medium')
    if len(item_ids) < 3 or len(item_ids) > 10:
        return jsonify({"success": False, "message": "От 3 до 10 предметов"})
    inventory = database.get_inventory(user_id)
    selected_items = [i for i in inventory if i['id'] in item_ids]
    if len(selected_items) != len(item_ids):
        return jsonify({"success": False, "message": "Некоторые предметы не найдены"})
    total_value = sum(i['price'] for i in selected_items)
    risk_levels = {'easy': {'multiplier': 1.2, 'success_chance': 80}, 'medium': {'multiplier': 1.5, 'success_chance': 50}, 'hard': {'multiplier': 5.0, 'success_chance': 20}}
    level = risk_levels[difficulty]
    is_success = random.randint(1, 100) <= level['success_chance']
    if is_success:
        final_value = total_value * level['multiplier'] * random.uniform(0.85, 1.0)
    else:
        final_value = total_value * random.uniform(0.1, 0.6)
    final_value = max(10, round(final_value, 0))
    user_data = database.get_user_data(user_id)
    for item_id in item_ids:
        database.remove_item(user_id, item_id)
    closest_item = min(ALL_ITEMS, key=lambda x: abs(x['price'] - final_value))
    database.add_item(user_id, closest_item['name'], closest_item['price'], closest_item['rarity'], closest_item.get('image', ''))
    message = f"🎉 Ты получил {closest_item['name']} ({closest_item['price']} монет)!"
    if closest_item['price'] < total_value:
        message = f"😔 Ты получил {closest_item['name']} ({closest_item['price']} монет) (не окупилось)"
    database.add_transaction(user_id, 'contract', closest_item['price'], user_data['balance'], f"Контракт: {closest_item['name']}")
    database.update_stats(user_id, spent=total_value, won=closest_item['price'], contracts=1, spent_contracts=total_value, won_contracts=closest_item['price'])
    database.add_drop_feed(user_id, user_data['display_name'], closest_item['name'], closest_item['price'], closest_item.get('image', ''), "Контракт")
    database.add_xp(user_id, 15)
    database.run_achievement_checks(user_id, 'contract_done', {'success': is_success, 'difficulty': difficulty})
    return jsonify({"success": True, "message": message, "old_value": total_value, "new_value": closest_item['price'],
                    "item": closest_item, "balance": database.get_user_data(user_id)['balance'],
                    "inventory": database.get_inventory(user_id)})

# ===== API: ТРАНЗАКЦИИ =====
@app.route('/api/transactions', methods=['GET'])
def get_transactions():
    if 'user_id' not in session:
        return jsonify({"success": False, "message": "Не авторизован"})
    uid = session['user_id']
    try:
        offset = max(0, int(request.args.get('offset', 0)))
        limit = min(200, max(1, int(request.args.get('limit', 30))))
    except (TypeError, ValueError):
        offset, limit = 0, 30
    ttype = (request.args.get('type') or '').strip()
    conn = database.get_connection()
    c = conn.cursor()
    if ttype:
        c.execute("SELECT COUNT(*) FROM transactions WHERE user_id=%s AND type=%s", (uid, ttype))
        total = c.fetchone()[0]
        c.execute("""SELECT type, amount, balance_after, description, timestamp FROM transactions
                     WHERE user_id=%s AND type=%s ORDER BY timestamp DESC LIMIT %s OFFSET %s""",
                  (uid, ttype, limit, offset))
    else:
        c.execute("SELECT COUNT(*) FROM transactions WHERE user_id=%s", (uid,))
        total = c.fetchone()[0]
        c.execute("""SELECT type, amount, balance_after, description, timestamp FROM transactions
                     WHERE user_id=%s ORDER BY timestamp DESC LIMIT %s OFFSET %s""",
                  (uid, limit, offset))
    rows = c.fetchall()
    conn.close()
    tx = [{"type": r[0], "amount": r[1], "balance_after": r[2], "description": r[3], "time": r[4]} for r in rows]
    return jsonify({"success": True, "transactions": tx, "total": total, "offset": offset, "limit": limit})

# ===== API: СТАТИСТИКА ПРОФИЛЯ =====
@app.route('/api/profile_stats')
def profile_stats():
    if 'user_id' not in session:
        return jsonify({"success": False, "message": "Не авторизован"}), 401
    uid = session['user_id']
    ud = database.get_user_data(uid)
    if not ud:
        return jsonify({"success": False, "message": "Пользователь не найден"}), 404

    inv = database.get_inventory(uid)
    conn = database.get_connection()
    c = conn.cursor()

    day = 86400.0
    now = time.time()
    start = now - 13 * day
    c.execute("SELECT balance_after FROM transactions WHERE user_id=%s AND timestamp < %s ORDER BY timestamp DESC LIMIT 1", (uid, start))
    base_row = c.fetchone()
    c.execute("SELECT timestamp, balance_after FROM transactions WHERE user_id=%s AND timestamp >= %s ORDER BY timestamp ASC", (uid, start))
    rows = c.fetchall()
    buckets = {}
    for ts, bal in rows:
        buckets[time.strftime('%Y-%m-%d', time.localtime(ts))] = bal
    cur = base_row[0] if base_row else (rows[0][1] if rows else ud['balance'])
    series = []
    for i in range(14):
        ts = start + i * day
        key = time.strftime('%Y-%m-%d', time.localtime(ts))
        if key in buckets:
            cur = buckets[key]
        series.append({"day": time.strftime('%d.%m', time.localtime(ts)), "value": round(float(cur), 2)})
    series[-1]["value"] = round(float(ud['balance']), 2)

    rarity = {}
    inv_value = 0.0
    for it in inv:
        rarity[it['rarity']] = rarity.get(it['rarity'], 0) + 1
        inv_value += float(it['price'])

    c.execute("""SELECT COALESCE(upgrade_wins,0), COALESCE(upgrade_losses,0),
                        COALESCE(battle_wins,0), COALESCE(battle_losses,0),
                        COALESCE(items_sold,0), COALESCE(money_earned,0), COALESCE(days_played,0)
                 FROM users WHERE id=%s""", (uid,))
    ur = c.fetchone()
    up_w, up_l, bt_w, bt_l, sold, earned, days = ur

    c.execute("SELECT COALESCE(SUM(ABS(amount)),0) FROM transactions WHERE user_id=%s AND type='battle_entry'", (uid,))
    battle_volume = c.fetchone()[0]

    c.execute("""SELECT description, amount FROM transactions
                 WHERE user_id=%s AND type IN ('case_win','upgrade_win','contract')
                 ORDER BY amount DESC LIMIT 1""", (uid,))
    tr = c.fetchone()
    top_drop = {"name": tr[0], "price": float(tr[1])} if tr else None
    conn.close()

    total_up = up_w + up_l
    total_bt = bt_w + bt_l
    spent = float(ud['spent'] or 0)
    won = float(ud['won'] or 0)

    activity = [
        {"key": "cases",    "label": "Кейсы",     "count": int(ud['opened'] or 0), "volume": float(ud['spent_cases'] or 0)},
        {"key": "upgrades", "label": "Апгрейды",  "count": total_up,               "volume": float(ud['spent_upgrades'] or 0)},
        {"key": "contracts","label": "Контракты", "count": int(ud['contracts'] or 0), "volume": float(ud['spent_contracts'] or 0)},
        {"key": "battles",  "label": "Баттлы",    "count": total_bt,               "volume": float(battle_volume or 0)},
        {"key": "sells",    "label": "Продажи",   "count": int(sold or 0),         "volume": float(earned or 0)},
    ]

    return jsonify({
        "success": True,
        "kpi": {
            "opened": int(ud['opened'] or 0),
            "spent": spent,
            "won": won,
            "profit": won - spent,
            "upgrade_winrate": round(up_w / total_up * 100, 1) if total_up else 0,
            "battle_winrate": round(bt_w / total_bt * 100, 1) if total_bt else 0,
            "battle_wins": bt_w, "battle_losses": bt_l,
            "items_sold": int(sold or 0),
            "money_earned": float(earned or 0),
            "days_played": int(days or 0),
            "inv_count": len(inv),
            "inv_value": round(inv_value, 2),
            "case_return": round(float(ud['won_cases'] or 0) / float(ud['spent_cases'] or 1) * 100, 1),
        },
        "series": series,
        "rarity": rarity,
        "activity": activity,
        "top_drop": top_drop,
    })

@app.route('/api/reset_account', methods=['POST'])
def reset_account():
    if 'user_id' not in session:
        return jsonify({"success": False, "message": "Не авторизован"})
    user_id = session['user_id']
    for item in database.get_inventory(user_id):
        database.remove_item(user_id, item['id'])
    user_data = database.get_user_data(user_id)
    database.update_balance(user_id, -user_data['balance'])
    database.update_balance(user_id, 1000)
    database.reset_user_stats(user_id)
    return jsonify({"success": True, "message": "Аккаунт сброшен. Выдано 1000 монет!", "balance": 1000})

@app.route('/api/drop_feed_json', methods=['GET'])
def drop_feed_json():
    feed = database.get_drop_feed(15)
    bg_colors = ['#2a1a2a', '#1a2a3a', '#3a1a1a', '#1a3a2a', '#2a3a1a', '#3a2a1a']
    html = ''
    if feed:
        for idx, event in enumerate(feed):
            bg = bg_colors[idx % len(bg_colors)]
            html += f'''<div class="feed-item" style="background: {bg};">
                <img src="{event['image'] if event['image'] else ''}" class="item-icon">
                <div class="item-info"><span class="name">{event['item']}</span><span class="case-name">из {event['case']}</span></div>
            </div>'''
    else:
        html = '<div style="padding: 20px; text-align: center; color: #8899aa; font-size: 13px;">Пока нет дропов...</div>'
    return jsonify({"success": True, "html": html})

# ===== API: ЭКИПИРОВКА =====
@app.route('/api/equip', methods=['POST'])
def api_equip():
    if 'user_id' not in session:
        return jsonify({"success": False, "message": "Не авторизован"})
    uid = session['user_id']
    item_id = request.json.get('item_id')
    if not item_id:
        return jsonify({"success": False, "message": "item_id не указан"})
    inv = database.get_inventory(uid)
    item = next((i for i in inv if i['id'] == item_id), None)
    if not item:
        return jsonify({"success": False, "message": "Предмет не найден"})
    item_type = item_type_from_name(item['name'])
    if not item_type:
        return jsonify({"success": False, "message": "Этот предмет нельзя надеть"})
    result = database.equip_item(uid, item_id, item_type)
    if result['success']:
        equipped = database.get_equipped(uid)
        filled = sum(1 for v in equipped.values() if v is not None)
        if filled >= 5:
            database.run_achievement_checks(uid, 'equipped_full', {'slots_filled': filled})
    return jsonify(result)

@app.route('/api/unequip', methods=['POST'])
def api_unequip():
    if 'user_id' not in session:
        return jsonify({"success": False, "message": "Не авторизован"})
    slot = request.json.get('slot')
    if not slot:
        return jsonify({"success": False, "message": "slot не указан"})
    return jsonify(database.unequip_item(session['user_id'], slot))

@app.route('/api/get_equipped', methods=['GET'])
def api_get_equipped():
    if 'user_id' not in session:
        return jsonify({"equipped": {}})
    return jsonify({"equipped": database.get_equipped_items_full(session['user_id'])})

# ===== API: БАТТЛЫ + ЛОББИ =====

@app.route('/api/battle/list', methods=['GET'])
def battle_list():
    """Публичные живые комнаты; перед выдачей чистим призраков."""
    if 'user_id' not in session:
        return jsonify({"success": False, "message": "Не авторизован"})
    database.cleanup_stale_battles()
    rooms = database.get_public_battles(limit=30)
    for room in rooms:
        case = CASES.get(room['case_type'])
        if case:
            room['case_name'] = case['name']
            room['case_price'] = case['price']
            room['entry_fee'] = case['price'] * room['rounds']
    return jsonify({"success": True, "rooms": rooms})

@app.route('/api/battle/create', methods=['POST'])
def battle_create():
    if 'user_id' not in session:
        return jsonify({"success": False, "message": "Не авторизован"})
    uid = session['user_id']
    data = request.json
    case_type = data.get('case_type')
    rounds = int(data.get('rounds', 3))
    max_players = int(data.get('max_players', 5))
    if case_type not in CASES or not (1 <= rounds <= 10) or not (2 <= max_players <= 5):
        return jsonify({"success": False, "message": "Некорректные настройки"})
    ud = database.get_user_data(uid)
    bots = bool(data.get('bots', True))
    is_private = bool(data.get('is_private', False))
    try:
        res = database.create_battle(uid, ud['display_name'], case_type, rounds, max_players, bots, is_private)
    except TypeError:
        res = database.create_battle(uid, ud['display_name'], case_type, rounds, max_players)
    if bots:
        for _ in range(max_players - 1):
            database.add_bot(res['id'])
    return jsonify({"success": True, "code": res['code'], "is_private": is_private})

@app.route('/api/battle/add_bot', methods=['POST'])
def battle_add_bot():
    if 'user_id' not in session:
        return jsonify({"success": False, "message": "Не авторизован"})
    b = database.get_battle_by_code((request.json.get('code') or '').upper())
    if not b:
        return jsonify({"success": False, "message": "Комната не найдена"})
    if b['creator_id'] != session['user_id']:
        return jsonify({"success": False, "message": "Добавлять ботов может только создатель"})
    bot = database.add_bot(b['id'])
    if not bot:
        return jsonify({"success": False, "message": "Нет свободных слотов или баттл уже начат"})
    return jsonify({"success": True, "bot": bot})

@app.route('/api/battle/join', methods=['POST'])
def battle_join():
    if 'user_id' not in session:
        return jsonify({"success": False, "message": "Не авторизован"})
    uid = session['user_id']
    code = (request.json.get('code') or '').strip().upper()
    b = database.get_battle_by_code(code)
    if not b:
        return jsonify({"success": False, "message": "Комната не найдена"})
    ud = database.get_user_data(uid)
    return jsonify(database.join_battle(b['id'], uid, ud['display_name']))

@app.route('/api/battle/leave', methods=['POST'])
def battle_leave():
    if 'user_id' not in session:
        return jsonify({"success": False})
    b = database.get_battle_by_code((request.json.get('code') or '').upper())
    if not b:
        return jsonify({"success": False, "message": "Комната не найдена"})
    if b['status'] != 'waiting':
        return jsonify({"success": False, "message": "В активном баттле выход запрещён"})
    database.leave_battle(b['id'], session['user_id'])
    return jsonify({"success": True})

@app.route('/api/battle/ready', methods=['POST'])
def battle_ready():
    if 'user_id' not in session:
        return jsonify({"success": False})
    b = database.get_battle_by_code((request.json.get('code') or '').upper())
    if not b or b['status'] != 'waiting':
        return jsonify({"success": False})
    database.set_ready(b['id'], session['user_id'], bool(request.json.get('ready')))
    return jsonify({"success": True})

@app.route('/api/battle/start', methods=['POST'])
def battle_start():
    if 'user_id' not in session:
        return jsonify({"success": False})
    b = database.get_battle_by_code((request.json.get('code') or '').upper())
    if not b:
        return jsonify({"success": False, "message": "Комната не найдена"})
    if b['creator_id'] != session['user_id']:
        return jsonify({"success": False, "message": "Запускать может только создатель"})
    st = database.get_battle_state(b['id'])
    if len(st['players']) < 2:
        return jsonify({"success": False, "message": "Нужен хотя бы 1 соперник"})
    if not all(p['ready'] for p in st['players']):
        return jsonify({"success": False, "message": "Не все готовы"})
    entry = CASES[b['case_type']]['price'] * b['rounds']
    res = database.start_battle(b['id'], entry)
    if res['success']:
        for uid in res['players']:
            if uid < 0:
                continue
            ud = database.get_user_data(uid)
            database.add_transaction(uid, 'battle_entry', -entry, ud['balance'], f"Вход в баттл #{b['code']}")
            database.add_xp(uid, 20)
    return jsonify(res)

@app.route('/api/battle/open', methods=['POST'])
def battle_open():
    """Одновременно генерирует дропы и ленты для ВСЕХ участников раунда."""
    if 'user_id' not in session:
        return jsonify({"success": False, "message": "Не авторизован"})
    uid = session['user_id']
    b = database.get_battle_by_code((request.json.get('code') or '').upper())
    if not b or b['status'] != 'active':
        return jsonify({"success": False, "message": "Баттл не идёт"})
    rnd = b['current_round']
    case = CASES[b['case_type']]

    st = database.get_battle_state(b['id'])
    players = st['players']

    reels = {}
    items = {}

    for p in players:
        existing = next((d for d in st['drops'] if d['round'] == rnd and d['user_id'] == p['user_id']), None)
        if existing:
            win_idx = 0
            for i, it in enumerate(case['drop_list']):
                if it['name'] == existing['name'] and it['price'] == existing['price']:
                    win_idx = i
                    break
            reel = [random.randrange(len(case['drop_list'])) for _ in range(60)]
            reel[45] = win_idx
            reels[str(p['user_id'])] = reel
            items[str(p['user_id'])] = {
                "name": existing['name'], "price": existing['price'],
                "rarity": existing['rarity'], "image": existing['image']
            }
        else:
            roll = random.uniform(0, 100)
            cum = 0
            won_item = None
            win_idx = len(case['drop_list']) - 1
            for i, it in enumerate(case['drop_list']):
                cum += it['chance']
                if roll <= cum:
                    won_item = it
                    win_idx = i
                    break
            if won_item is None:
                won_item = case['drop_list'][-1]
            reel = [random.randrange(len(case['drop_list'])) for _ in range(60)]
            reel[45] = win_idx
            database.record_battle_drop(b['id'], rnd, p['user_id'], won_item)
            if p['user_id'] > 0:
                new_inv_id = database.add_item(p['user_id'], won_item['name'], won_item['price'],
                                               won_item['rarity'], won_item.get('image', ''))
                database.set_drop_inventory(b['id'], rnd, p['user_id'], new_inv_id)
                ud = database.get_user_data(p['user_id'])
                database.add_drop_feed(p['user_id'], ud['display_name'], won_item['name'],
                                       won_item['price'], won_item.get('image', ''), f"Баттл #{b['code']}")
            reels[str(p['user_id'])] = reel
            items[str(p['user_id'])] = {
                "name": won_item['name'], "price": won_item['price'],
                "rarity": won_item['rarity'], "image": won_item.get('image', '')
            }

    return jsonify({"success": True, "case_type": b['case_type'], "reels": reels, "items": items})

@app.route('/api/case_items/<case_type>')
def case_items(case_type):
    case = CASES.get(case_type)
    if not case:
        return jsonify({"items": []})
    return jsonify({"items": case['drop_list']})

@app.route('/api/battle/state/<code>')
def battle_state(code):
    b = database.get_battle_by_code(code.upper())
    if not b:
        return jsonify({"success": False, "message": "Не найдено"}), 404
    bot_tick(b['id'])
    if b['status'] == 'active':
        rnd = b['current_round']
        missing = database.get_players_without_drop(b['id'], rnd)
        if not missing:
            last = database.get_last_drop_time(b['id'], rnd) or 0
            if time.time() - last > SPIN_GRACE:
                database.resolve_and_advance(b['id'], rnd, b['rounds'])
        elif time.time() - (b['round_started_at'] or 0) > AUTO_OPEN_AFTER:
            for p_uid in missing:
                item = roll_case_drop(b['case_type'])
                if database.record_battle_drop(b['id'], rnd, p_uid, item):
                    if p_uid > 0:
                        auto_inv_id = database.add_item(p_uid, item['name'], item['price'], item['rarity'], item.get('image', ''))
                        database.set_drop_inventory(b['id'], rnd, p_uid, auto_inv_id)
                        ud = database.get_user_data(p_uid)
                        database.add_drop_feed(p_uid, ud['display_name'], item['name'], item['price'],
                                               item.get('image', ''), f"Баттл #{b['code']} (авто)")
    st = database.get_battle_state(b['id'])
    c = CASES[b['case_type']]
    st['case'] = {"name": c['name'], "price": c['price']}
    st['entry_fee'] = c['price'] * b['rounds']
    st['success'] = True
    return jsonify(st)

if __name__ == '__main__':
    app.run(debug=True)
