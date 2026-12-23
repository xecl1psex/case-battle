import sys
import subprocess
import importlib
import urllib.parse
import math
import random
import os
import time
import secrets

def install_and_import(package):
    try:
        importlib.import_module(package)
    except ImportError:
        print(f"⚠️ Библиотека {package} не найдена. Скачиваю...")
        subprocess.check_call([sys.executable, "-m", "pip", "install", package])

required = ["flask", "psycopg2-binary", "gunicorn", "werkzeug"]
for lib in required:
    install_and_import(lib)

from flask import Flask, render_template, request, jsonify, session, redirect, url_for
import database

app = Flask(__name__)

# ★ ПРОВЕРКА SECRET_KEY НА ПРОДАКШЕНЕ ★
secret_key = os.environ.get('SECRET_KEY')
if not secret_key and os.environ.get('RENDER', '').lower() == 'true':
    print("❌ CRITICAL: SECRET_KEY не задан на продакшене!", file=sys.stderr)
    sys.exit(1)
app.secret_key = secret_key or 'dev_fallback_key_only_for_local'

# ★ ФИЛЬТР ФОРМАТИРОВАНИЯ ЧИСЕЛ ★
def format_thousands(value):
    try:
        return f"{int(value):,}".replace(',', ' ')
    except (ValueError, TypeError):
        return str(value)

app.jinja_env.filters['thousands'] = format_thousands

# ★ ЗАПРЕТ КЕШИРОВАНИЯ ★
@app.after_request
def add_no_cache_headers(response):
    response.headers['Cache-Control'] = 'no-cache, no-store, must-revalidate'
    response.headers['Pragma'] = 'no-cache'
    response.headers['Expires'] = '0'
    return response

# ★ ИНИЦИАЛИЗАЦИЯ БД ★
database.init_db()
database.init_equipped_table()
database.init_achievements_db()

# Добавляем недостающее поле для апгрейд-серии (если его нет)
try:
    conn = database.get_connection()
    c = conn.cursor()
    c.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS consecutive_upgrade_wins INTEGER DEFAULT 0")
    conn.commit()
    conn.close()
except Exception:
    pass

# ★ RATE-LIMIT ★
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

# ★ ОБНОВЛЕНИЕ ОНЛАЙН-СТАТУСА + DAILY LOGIN ★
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
def get_icon(weapon_type, color_hex):
    bg_color = "#1e1e2e"
    outline_color = "#222" if color_hex == "#000000" else color_hex

    if weapon_type in ["Пистолет", "Пистолет-пулемёт"]:
        svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 80" width="100%" height="100%">
            <rect width="100%" height="100%" fill="{bg_color}" rx="10"/>
            <g stroke="{outline_color}" stroke-width="4.5" fill="none" stroke-linejoin="round" stroke-linecap="round">
                <rect x="25" y="40" width="45" height="12" rx="2"/>
                <rect x="70" y="44" width="4" height="4" rx="1"/>
                <rect x="35" y="36" width="10" height="20" rx="2"/>
                <path d="M 30 52 L 25 68 L 45 68 L 50 52 Z"/>
            </g>
        </svg>'''
    elif weapon_type == "Дробовик":
        svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 130 80" width="100%" height="100%">
            <rect width="100%" height="100%" fill="{bg_color}" rx="10"/>
            <g stroke="{outline_color}" stroke-width="4.5" fill="none" stroke-linejoin="round">
                <rect x="20" y="40" width="80" height="12" rx="2"/>
                <rect x="25" y="40" width="15" height="12" rx="2"/>
                <rect x="75" y="52" width="12" height="16" rx="2"/>
                <path d="M 90 40 L 110 40 L 110 52 L 90 52 Z"/>
            </g>
        </svg>'''
    elif weapon_type in ["Винтовка", "Штурмовая винтовка"]:
        svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 140 80" width="100%" height="100%">
            <rect width="100%" height="100%" fill="{bg_color}" rx="10"/>
            <g stroke="{outline_color}" stroke-width="4.5" fill="none" stroke-linejoin="round">
                <rect x="20" y="40" width="85" height="12" rx="2"/>
                <rect x="45" y="52" width="12" height="16" rx="2"/>
                <rect x="80" y="52" width="12" height="16" rx="2"/>
                <rect x="65" y="35" width="8" height="8" rx="2"/>
                <path d="M 95 40 L 115 40 L 115 52 L 95 52 Z"/>
            </g>
        </svg>'''
    elif weapon_type == "Снайперская":
        svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 180 80" width="100%" height="100%">
            <rect width="100%" height="100%" fill="{bg_color}" rx="10"/>
            <g stroke="{outline_color}" stroke-width="4.5" fill="none" stroke-linejoin="round">
                <rect x="20" y="40" width="125" height="12" rx="2"/>
                <rect x="50" y="52" width="12" height="16" rx="2"/>
                <rect x="105" y="52" width="12" height="16" rx="2"/>
                <rect x="115" y="28" width="25" height="14" rx="2"/>
                <path d="M 135 40 L 155 40 L 155 52 L 135 52 Z"/>
            </g>
        </svg>'''
    elif weapon_type == "Нож":
        svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 80 80" width="100%" height="100%">
            <rect width="100%" height="100%" fill="{bg_color}" rx="10"/>
            <g stroke="{outline_color}" stroke-width="4.5" fill="none" stroke-linejoin="round" stroke-linecap="round">
                <polygon points="40,5 52,45 28,45"/>
                <rect x="30" y="43" width="20" height="4" rx="1"/>
                <rect x="35" y="45" width="10" height="25" rx="2"/>
            </g>
        </svg>'''
    elif weapon_type == "Перчатки":
        svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 80 80" width="100%" height="100%">
            <rect width="100%" height="100%" fill="{bg_color}" rx="10"/>
            <g stroke="{outline_color}" stroke-width="4.5" fill="none" stroke-linejoin="round" stroke-linecap="round">
                <path d="M 20 35 L 60 35 L 65 35 Q 70 35 70 45 Q 70 65 65 65 L 20 65 Q 15 65 15 45 Q 15 35 20 35 Z"/>
                <path d="M 20 35 Q 10 35 10 45 Q 10 55 20 55"/>
            </g>
        </svg>'''
    elif weapon_type == "Торс":
        svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 80 80" width="100%" height="100%">
            <rect width="100%" height="100%" fill="{bg_color}" rx="10"/>
            <rect x="20" y="20" width="40" height="45" rx="6" stroke="{outline_color}" stroke-width="3" fill="none"/>
            <line x1="40" y1="20" x2="40" y2="65" stroke="{outline_color}" stroke-width="2"/>
        </svg>'''
    elif weapon_type == "Ноги":
        svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 80 80" width="100%" height="100%">
            <rect width="100%" height="100%" fill="{bg_color}" rx="10"/>
            <rect x="25" y="20" width="12" height="45" rx="3" stroke="{outline_color}" stroke-width="3" fill="none"/>
            <rect x="43" y="20" width="12" height="45" rx="3" stroke="{outline_color}" stroke-width="3" fill="none"/>
        </svg>'''
    elif weapon_type == "Голова":
        svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 80 80" width="100%" height="100%">
            <rect width="100%" height="100%" fill="{bg_color}" rx="10"/>
            <circle cx="40" cy="40" r="22" stroke="{outline_color}" stroke-width="3" fill="none"/>
            <path d="M 25 35 Q 40 25 55 35" stroke="{outline_color}" stroke-width="2" fill="none"/>
        </svg>'''
    else:
        svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 80 80"><rect width="100%" height="100%" fill="{bg_color}" rx="10"/><circle cx="40" cy="40" r="20" stroke="{outline_color}" stroke-width="4" fill="none"/></svg>'

    encoded_svg = urllib.parse.quote(svg)
    return f"data:image/svg+xml;charset=utf-8,{encoded_svg}"

# ===== ЦВЕТА И НАЗВАНИЯ =====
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

ITEM_SVG_MAP = {
    "Торс": ["/static/character/torso_tactical.svg", "/static/character/torso_armor.svg"],
    "Ноги": ["/static/character/legs_pants.svg", "/static/character/legs_shorts.svg"],
    "Голова": ["/static/character/head_helmet.svg", "/static/character/head_cap.svg", "/static/character/head_mask.svg"],
    "Дробовик": ["/static/character/weapon_shotgun.svg"],
    "Пистолет-пулемёт": ["/static/character/weapon_smg.svg"]
}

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
            adj = random.choice(ADJECTIVES)
            noun = random.choice(NOUNS)
            name = f"{t} «{adj} {noun}»"
            color = RARITY_COLORS[r]
            
            if t in ITEM_SVG_MAP:
                image = random.choice(ITEM_SVG_MAP[t])
            else:
                image = get_icon(t, color)
            
            ALL_ITEMS.append({
                "name": name, "type": t, "price": price, "rarity": r,
                "image": image, "slot": SLOT_MAP.get(t)
            })

ALL_ITEMS.sort(key=lambda x: x['price'])

# ===== ГЕНЕРАЦИЯ ДРОП-ЛИСТА КЕЙСА =====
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
    
    normal_pool = []
    cheap_count = int(normal_count * trash_ratio)
    for i in range(min(cheap_count, len(cheap_items))):
        normal_pool.append(cheap_items[i])
    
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
    raw_chances = [(w / total_weight) * 100 for w in weights]
    chances = [round(c, 2) for c in raw_chances]
    
    diff = 100.0 - sum(chances)
    if diff != 0:
        chances[-1] = round(chances[-1] + diff, 2)
    chances = [float(f"{c:.2f}") for c in chances]
    
    drop_list = []
    for i, item in enumerate(selected):
        drop_list.append({
            "name": item["name"], "type": item["type"], "price": item["price"],
            "chance": chances[i], "rarity": item["rarity"], "image": item["image"]
        })
    drop_list.sort(key=lambda x: x["chance"], reverse=True)
    return drop_list

# ===== КЕЙСЫ =====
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

# ===== BATTLE MODE =====
AUTO_OPEN_AFTER = 45
BATTLE_CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"

def roll_case_drop(case_type):
    case = CASES[case_type]
    roll = random.uniform(0, 100)
    cum = 0
    for it in case['drop_list']:
        cum += it['chance']
        if roll <= cum:
            return it
    return case['drop_list'][-1]

# ===== СТРАНИЦЫ =====
@app.route('/')
def index():
    if 'user_id' not in session:
        return redirect(url_for('login_page'))
    user_data = database.get_user_data(session['user_id'])
    if not user_data:
        return redirect(url_for('login_page'))
    feed = database.get_drop_feed(15)
    online_users = database.get_online_users()
    return render_template('index.html', balance=user_data['balance'], feed=feed, now=time.time(), online_users=online_users, page='home')

@app.route('/login', methods=['GET', 'POST'])
def login_page():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        result = database.login_user(username, password)
        if result['success']:
            session['user_id'] = result['user_id']
            return redirect(url_for('index'))
        return render_template('login.html', error=result['message'])
    return render_template('login.html', error=None, page='login')

@app.route('/register', methods=['POST'])
def register_page():
    username = request.form.get('username')
    password = request.form.get('password')
    display_name = request.form.get('display_name')
    if not display_name:
        return render_template('login.html', error="Введите отображаемый ник!")
    result = database.register_user(username, password, display_name)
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
    feed = database.get_drop_feed(15)
    online_users = database.get_online_users()
    return render_template('cases.html', cases=CASES, balance=user_data['balance'], feed=feed, now=time.time(), online_users=online_users, page='cases')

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
    feed = database.get_drop_feed(15)
    online_users = database.get_online_users()
    return render_template('case_page.html', case=case, case_type=case_type, balance=user_data['balance'],
                          RARITY_COLORS=RARITY_COLORS, RARITY_NAMES=RARITY_NAMES, feed=feed, now=time.time(), online_users=online_users, page='cases')

@app.route('/upgrade')
def upgrade():
    if 'user_id' not in session:
        return redirect(url_for('login_page'))
    user_data = database.get_user_data(session['user_id'])
    if not user_data:
        return redirect(url_for('login_page'))
    feed = database.get_drop_feed(15)
    online_users = database.get_online_users()
    return render_template('upgrade.html', inventory=database.get_inventory(session['user_id']), all_skins=ALL_ITEMS, balance=user_data['balance'],
                          RARITY_COLORS=RARITY_COLORS, RARITY_NAMES=RARITY_NAMES, feed=feed, now=time.time(), online_users=online_users, page='upgrade')

@app.route('/contracts')
def contracts():
    if 'user_id' not in session:
        return redirect(url_for('login_page'))
    user_data = database.get_user_data(session['user_id'])
    if not user_data:
        return redirect(url_for('login_page'))
    feed = database.get_drop_feed(15)
    online_users = database.get_online_users()
    return render_template('contracts.html', inventory=database.get_inventory(session['user_id']), all_skins=ALL_ITEMS, balance=user_data['balance'],
                          RARITY_COLORS=RARITY_COLORS, RARITY_NAMES=RARITY_NAMES, feed=feed, now=time.time(), online_users=online_users, page='contracts')

@app.route('/profile')
def profile():
    if 'user_id' not in session:
        return redirect(url_for('login_page'))
    user_data = database.get_user_data(session['user_id'])
    if not user_data:
        return redirect(url_for('login_page'))
    inventory = database.get_inventory(session['user_id'])
    feed = database.get_drop_feed(20)
    online_users = database.get_online_users()
    return render_template('profile.html', stats=user_data, inventory=inventory, balance=user_data['balance'], feed=feed,
                          RARITY_COLORS=RARITY_COLORS, RARITY_NAMES=RARITY_NAMES, now=time.time(), online_users=online_users, page='profile',
                          display_name=user_data['display_name'])

@app.route('/battle')
def battle_lobby():
    if 'user_id' not in session:
        return redirect(url_for('login_page'))
    user_data = database.get_user_data(session['user_id'])
    if not user_data:
        return redirect(url_for('login_page'))
    return render_template('battle.html', cases=CASES, balance=user_data['balance'],
                           display_name=user_data['display_name'],
                           feed=database.get_drop_feed(15), now=time.time(),
                           online_users=database.get_online_users(), page='battle')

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
        cat = a['category']
        if cat not in categories:
            categories[cat] = []
        categories[cat].append(a)
    category_names = {
        'cases': '📦 Кейсы', 'rarity': '✨ Редкость', 'money': '💰 Деньги',
        'upgrade': '⬆️ Апгрейды', 'contract': '📜 Контракты',
        'battle': '⚔️ Баттлы', 'other': '🎯 Прочее'
    }
    return render_template('achievements.html', categories=categories, category_names=category_names,
                          summary=summary, balance=user_data['balance'],
                          display_name=user_data['display_name'],
                          feed=database.get_drop_feed(15), now=time.time(),
                          online_users=database.get_online_users(), page='achievements')

@app.route('/leaderboard')
def leaderboard_page():
    if 'user_id' not in session:
        return redirect(url_for('login_page'))
    user_data = database.get_user_data(session['user_id'])
    category = request.args.get('cat', 'balance')
    valid_cats = ['balance', 'total_won', 'cases_opened', 'battle_wins']
    if category not in valid_cats:
        category = 'balance'
    column_map = {
        'balance': 'balance', 'total_won': 'total_won',
        'cases_opened': 'cases_opened', 'battle_wins': 'battle_wins'
    }
    column = column_map[category]
    cat_names = {
        'balance': '💰 По балансу', 'total_won': '🏆 По выиграно',
        'cases_opened': '📦 По кейсам', 'battle_wins': '⚔️ По победам'
    }
    conn = database.get_connection()
    c = conn.cursor()
    c.execute(f"SELECT id, display_name, {column} FROM users ORDER BY {column} DESC LIMIT 50")
    top = [{"id": r[0], "name": r[1], "value": r[2]} for r in c.fetchall()]
    c.execute(f"SELECT COUNT(*) + 1 FROM users WHERE {column} > (SELECT {column} FROM users WHERE id = %s)", (session['user_id'],))
    my_rank = c.fetchone()[0]
    conn.close()
    return render_template('leaderboard.html', top=top, my_rank=my_rank, category=category,
                          cat_name=cat_names[category], cat_names=cat_names,
                          balance=user_data['balance'], display_name=user_data['display_name'],
                          feed=database.get_drop_feed(15), now=time.time(),
                          online_users=database.get_online_users(), page='leaderboard')

# ===== API: КЕЙСЫ (с рулеткой) =====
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
        if i == 45:
            reel_items.append(won_item)
        else:
            reel_items.append(random.choice(case['drop_list']))
    
    new_item_id = database.add_item(user_id, won_item['name'], won_item['price'], won_item['rarity'], won_item.get('image', ''))
    database.update_stats(user_id, spent=case['price'], won=won_item['price'], cases=1, spent_cases=case['price'], won_cases=won_item['price'])
    database.add_transaction(user_id, 'case_win', won_item['price'], new_balance, f"Выбит скин: {won_item['name']}")
    database.add_drop_feed(user_id, user_data['display_name'], won_item['name'], won_item['price'], won_item.get('image', ''), case['name'])
    
    # Ачивки
    database.run_achievement_checks(user_id, 'case_opened', {
        'rarity': won_item['rarity'], 'item_price': won_item['price'], 'case_price': case['price']
    })
    inv_count = len(database.get_inventory(user_id))
    database.run_achievement_checks(user_id, 'inventory_check', {'count': inv_count})
    
    return jsonify({
        "success": True, "item": won_item, "item_id": new_item_id,
        "balance": database.get_user_data(user_id)['balance'], "reel": reel_items
    })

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
    
    raw_chance = (current_price / target_price) * 100
    chance = round(min(raw_chance, 95), 2)
    if chance <= 0:
        return jsonify({"success": False, "message": "Шанс 0.00%!"})
    
    final_roll = random.uniform(0, 100)
    success = final_roll <= chance
    
    user_data = database.get_user_data(user_id)
    balance_after = user_data['balance']
    
    if success:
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
        message = f"💥 Апгрейд провалился!"
        database.add_transaction(user_id, 'upgrade_fail', -current_price, balance_after, "Апгрейд провален")
        database.update_stats(user_id, spent=current_price, won=0, upgrades=1, spent_upgrades=current_price, won_upgrades=0)
    
    database.run_achievement_checks(user_id, 'upgrade_done', {'success': success, 'chance': chance})
    
    return jsonify({
        "success": True, "chance": chance, "final_roll": final_roll,
        "is_win": success, "message": message,
        "balance": database.get_user_data(user_id)['balance'],
        "inventory": database.get_inventory(user_id)
    })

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
    
    return jsonify({"success": True, "price": price, "balance": database.get_user_data(user_id)['balance']})

@app.route('/api/sell_all', methods=['POST'])
def sell_all():
    if 'user_id' not in session:
        return jsonify({"success": False, "message": "Не авторизован"})
    user_id = session['user_id']
    inventory = database.get_inventory(user_id)
    total = 0
    for item in inventory:
        total += database.sell_item(user_id, item['id'])
    return jsonify({"success": True, "total": total, "balance": database.get_user_data(user_id)['balance']})

# ===== API: ПОПОЛНЕНИЕ =====
@app.route('/api/deposit', methods=['POST'])
def deposit():
    if 'user_id' not in session:
        return jsonify({"success": False, "message": "Не авторизован"})
    user_id = session['user_id']
    data = request.json
    amount = int(data.get('amount', 0))
    if amount <= 0:
        return jsonify({"success": False, "message": "Сумма должна быть больше 0"})
    if amount > 1000000:
        return jsonify({"success": False, "message": "Слишком большая сумма"})
    
    user_data = database.get_user_data(user_id)
    database.update_balance(user_id, amount)
    database.add_transaction(user_id, 'deposit', amount, user_data['balance'] + amount, "Пополнение баланса")
    return jsonify({"success": True, "balance": database.get_user_data(user_id)['balance']})

# ===== API: БАЛАНС =====
@app.route('/api/balance', methods=['GET'])
def get_balance_api():
    if 'user_id' not in session:
        return jsonify({"balance": 0})
    user_data = database.get_user_data(session['user_id'])
    if not user_data:
        return jsonify({"balance": 0})
    return jsonify({"balance": user_data['balance']})

# ===== API: КОНТРАКТЫ =====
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
    risk_levels = {
        'easy': {'multiplier': 1.2, 'success_chance': 80},
        'medium': {'multiplier': 1.5, 'success_chance': 50},
        'hard': {'multiplier': 5.0, 'success_chance': 20}
    }
    level = risk_levels[difficulty]
    is_success = random.randint(1, 100) <= level['success_chance']
    
    if is_success:
        final_value = total_value * level['multiplier'] * random.uniform(0.85, 1.0)
    else:
        final_value = total_value * random.uniform(0.1, 0.6)
    final_value = max(10, round(final_value, 0))
    
    user_data = database.get_user_data(user_id)
    balance_after = user_data['balance']
    for item_id in item_ids:
        database.remove_item(user_id, item_id)
    
    closest_item = min(ALL_ITEMS, key=lambda x: abs(x['price'] - final_value))
    database.add_item(user_id, closest_item['name'], closest_item['price'], closest_item['rarity'], closest_item.get('image', ''))
    message = f"🎉 Ты получил {closest_item['name']} ({closest_item['price']} монет)!"
    if closest_item['price'] < total_value:
        message = f"😔 Ты получил {closest_item['name']} ({closest_item['price']} монет) (не окупилось)"
    
    database.add_transaction(user_id, 'contract', closest_item['price'], balance_after, f"Контракт: {closest_item['name']}")
    database.update_stats(user_id, spent=total_value, won=closest_item['price'], contracts=1, spent_contracts=total_value, won_contracts=closest_item['price'])
    database.add_drop_feed(user_id, user_data['display_name'], closest_item['name'], closest_item['price'], closest_item.get('image', ''), "Контракт")
    
    database.run_achievement_checks(user_id, 'contract_done', {'success': is_success, 'difficulty': difficulty})
    
    return jsonify({
        "success": True, "message": message, "old_value": total_value,
        "new_value": closest_item['price'], "item": closest_item,
        "balance": database.get_user_data(user_id)['balance'],
        "inventory": database.get_inventory(user_id)
    })

# ===== API: ТРАНЗАКЦИИ =====
@app.route('/api/transactions', methods=['GET'])
def get_transactions():
    if 'user_id' not in session:
        return jsonify({"success": False, "message": "Не авторизован"})
    history = database.get_transactions(session['user_id'], limit=30)
    return jsonify({"success": True, "transactions": history})

# ===== API: СБРОС АККАУНТА =====
@app.route('/api/reset_account', methods=['POST'])
def reset_account():
    if 'user_id' not in session:
        return jsonify({"success": False, "message": "Не авторизован"})
    user_id = session['user_id']
    inventory = database.get_inventory(user_id)
    for item in inventory:
        database.remove_item(user_id, item['id'])
    user_data = database.get_user_data(user_id)
    current_balance = user_data['balance']
    database.update_balance(user_id, -current_balance)
    database.update_balance(user_id, 1000)
    database.reset_user_stats(user_id)
    return jsonify({"success": True, "message": "Аккаунт сброшен. Выдано 1000 монет!", "balance": 1000})

# ===== API: ДРОП-ЛЕНТА =====
@app.route('/api/drop_feed_json', methods=['GET'])
def drop_feed_json():
    feed = database.get_drop_feed(15)
    bg_colors = ['#2a1a2a', '#1a2a3a', '#3a1a1a', '#1a3a2a', '#2a3a1a', '#3a2a1a']
    html = ''
    if feed:
        for idx, event in enumerate(feed):
            bg = bg_colors[idx % len(bg_colors)]
            html += f'''<div class="feed-item" style="background: {bg};">
                <img src="{event['image'] if event['image'] else 'data:image/svg+xml;charset=utf-8,%3Csvg xmlns%3D%22http%3A%2F%2Fwww.w3.org%2F2000%2Fsvg%22 viewBox%3D%220 0 100 100%22%3E%3Crect width%3D%22100%22 height%3D%22100%22 fill%3D%22%23333%22%2F%3E%3Ctext x%3D%2250%22 y%3D%2250%22 fill%3D%22%23fff%22 font-size%3D%2230%22 text-anchor%3D%22middle%22 dominant-baseline%3D%22middle%22%3E%3F%3C%2Ftext%3E%3C%2Fsvg%3E'}" class="item-icon">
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
    
    result = database.equip_item(uid, item_id, item['type'])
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
    uid = session['user_id']
    slot = request.json.get('slot')
    if not slot:
        return jsonify({"success": False, "message": "slot не указан"})
    return jsonify(database.unequip_item(uid, slot))

@app.route('/api/get_equipped', methods=['GET'])
def api_get_equipped():
    if 'user_id' not in session:
        return jsonify({"equipped": {}})
    equipped = database.get_equipped_items_full(session['user_id'])
    return jsonify({"equipped": equipped})

# ===== API: БАТТЛЫ =====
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
    res = database.create_battle(uid, ud['display_name'], case_type, rounds, max_players)
    return jsonify({"success": True, "code": res['code']})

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
            ud = database.get_user_data(uid)
            database.add_transaction(uid, 'battle_entry', -entry, ud['balance'], f"Вход в баттл #{b['code']}")
    return jsonify(res)

@app.route('/api/battle/open', methods=['POST'])
def battle_open():
    if 'user_id' not in session:
        return jsonify({"success": False})
    uid = session['user_id']
    b = database.get_battle_by_code((request.json.get('code') or '').upper())
    if not b or b['status'] != 'active':
        return jsonify({"success": False, "message": "Баттл не идёт"})
    rnd = b['current_round']
    item = roll_case_drop(b['case_type'])
    if not database.record_battle_drop(b['id'], rnd, uid, item):
        return jsonify({"success": False, "message": "Ты уже открыл в этом раунде"})
    ud = database.get_user_data(uid)
    database.add_drop_feed(uid, ud['display_name'], item['name'], item['price'], item.get('image', ''), f"Баттл #{b['code']}")
    return jsonify({"success": True, "item": {"name": item['name'], "price": item['price'], "rarity": item['rarity'], "image": item['image']}})

@app.route('/api/battle/state/<code>')
def battle_state(code):
    b = database.get_battle_by_code(code.upper())
    if not b:
        return jsonify({"success": False, "message": "Не найдено"}), 404
    if b['status'] == 'active':
        rnd = b['current_round']
        missing = database.get_players_without_drop(b['id'], rnd)
        if not missing:
            database.resolve_and_advance(b['id'], rnd, b['rounds'])
        elif time.time() - (b['round_started_at'] or 0) > AUTO_OPEN_AFTER:
            for p_uid in missing:
                database.record_battle_drop(b['id'], rnd, p_uid, roll_case_drop(b['case_type']))
            database.resolve_and_advance(b['id'], rnd, b['rounds'])
    st = database.get_battle_state(b['id'])
    c = CASES[b['case_type']]
    st['case'] = {"name": c['name'], "price": c['price']}
    st['entry_fee'] = c['price'] * b['rounds']
    st['success'] = True
    return jsonify(st)

if __name__ == '__main__':
    app.run(debug=True)
