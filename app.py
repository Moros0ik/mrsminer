import os
import telebot
from telebot import types
from flask import Flask, request, jsonify, render_template_string
import time
import threading

# ==========================================
# 1. НАСТРОЙКИ (ВСТАВЬ ТОКЕН)
# ==========================================
BOT_TOKEN = "9022756943:AAFNyA7sVEQ2_I7vS5gP6qp8a6URbLCwxsY" 
PUBLIC_URL = os.environ.get('RENDER_EXTERNAL_URL', 'http://localhost:10000')

# ==========================================
# 2. БАЗА ДАННЫХ (В ПАМЯТИ)
# ==========================================
db_lock = threading.Lock()
users_db = {}

def get_user(user_id):
    with db_lock:
        if user_id not in users_db:
            users_db[user_id] = {
                'balance': 150.0, 'hashrate': 0.0, 'servers': 0,
                'last_claim': time.time(), 'skin_color': 'default'
            }
        return users_db[user_id]

def calculate_mined(user):
    return (time.time() - user['last_claim']) * (user['hashrate'] / 10000)

# ==========================================
# 3. ВЕБ-СЕРВЕР
# ==========================================
app = Flask(__name__)

HTML_CODE = """
<!DOCTYPE html>
<html lang="ru">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0, user-scalable=no">
    <script src="https://telegram.org/js/telegram-web-app.js"></script>
    <style>
        :root { --fan-color: #9d4edd; --fan-glow: rgba(157, 78, 221, 0.6); --bg-color: #0b0b0b; }
        body { background-color: var(--bg-color); color: white; font-family: sans-serif; margin: 0; padding: 0; padding-bottom: 70px; text-align: center; transition: background-color 0.5s ease; overflow-x: hidden; }
        #snowCanvas { position: fixed; top: 0; left: 0; width: 100vw; height: 100vh; pointer-events: none; z-index: 999; display: none; }
        .winter-mode #snowCanvas { display: block; }
        .content { padding: 20px; display: none; position: relative; z-index: 10; }
        .content.active { display: block; }
        .card { background: #1c1c1e; border-radius: 20px; padding: 20px; margin-bottom: 15px; text-align: left; position: relative; z-index: 10; }
        .balance-text { font-size: 36px; font-weight: 800; margin: 5px 0; text-align: center; }
        .btn { border: none; border-radius: 14px; padding: 16px; font-size: 16px; font-weight: bold; color: white; cursor: pointer; width: 100%; margin-top: 10px; transition: 0.2s; }
        .btn:active { transform: scale(0.98); }
        .btn-claim { background: #2e9aff; font-size: 20px; }
        .btn-buy { background: rgba(46, 154, 255, 0.1); color: #2e9aff; padding: 10px 15px; width: auto; margin: 0; border-radius: 10px; }
        .btn-winter { background: linear-gradient(135deg, #005c4b, #006644); border: 1px solid #00ff88; font-size: 18px; margin-top: 15px; }
        .fan-container { display: flex; justify-content: center; align-items: center; margin: 20px 0; position: relative; min-height: 260px; }
        .fan-svg { width: 220px; height: 220px; filter: drop-shadow(0 0 25px var(--fan-glow)); transition: filter 0.5s; }
        @keyframes spin { 100% { transform: rotate(360deg); } }
        .tree-container { position: absolute; bottom: -10px; right: 10px; font-size: 80px; display: none; animation: float 3s ease-in-out infinite; z-index: 5; }
        .winter-mode .tree-container { display: block; }
        @keyframes float { 0% { transform: translateY(0); } 50% { transform: translateY(-10px); } 100% { transform: translateY(0); } }
        .server-item { display: flex; justify-content: space-between; align-items: center; border-bottom: 1px solid #2a2a2e; padding: 15px 0; }
        .server-item:last-child { border-bottom: none; }
        .server-title { font-size: 16px; font-weight: 600; }
        .server-desc { color: #4cd964; font-size: 13px; margin: 4px 0; }
        .server-sub { color: #888; font-size: 12px; }
        .bottom-nav { position: fixed; bottom: 0; left: 0; width: 100%; background: #121212; display: flex; justify-content: space-around; padding: 10px 0 20px 0; z-index: 1000; }
        .nav-btn { background: none; border: none; color: #666; font-size: 11px; display: flex; flex-direction: column; align-items: center; cursor: pointer; }
        .nav-btn.active { color: #2e9aff; }
        .nav-icon { font-size: 22px; margin-bottom: 4px; }
        .skin-item { display: flex; justify-content: space-between; align-items: center; padding: 12px 0; border-bottom: 1px solid #2a2a2e; }
        .skin-color-circle { width: 30px; height: 30px; border-radius: 50%; margin-right: 15px; }
        .loading-overlay { position: fixed; top: 0; left: 0; width: 100%; height: 100%; background: rgba(0,0,0,0.7); z-index: 2000; display: none; justify-content: center; align-items: center; flex-direction: column; }
        .spinner { border: 4px solid #f3f3f3; border-top: 4px solid #2e9aff; border-radius: 50%; width: 40px; height: 40px; animation: spinLoad 1s linear infinite; }
        @keyframes spinLoad { 0% { transform: rotate(0deg); } 100% { transform: rotate(360deg); } }
    </style>
</head>
<body>
    <div class="loading-overlay" id="loader"><div class="spinner"></div><div style="margin-top: 15px;">Соединение...</div></div>
    <canvas id="snowCanvas"></canvas>
    <div id="tab-mining" class="content active">
        <div class="card" style="padding: 25px 20px;">
            <div style="color: #888; font-size: 13px; text-align: center;">Баланс</div>
            <div class="balance-text" id="total-balance">0.0000 <span style="font-size: 16px; color: #888;">MRS TON</span></div>
            <div style="text-align: center; color: #4cd964; font-size: 18px; font-weight: 600;" id="uncollected">+0.000000</div>
        </div>
        <div class="fan-container">
            <div class="tree-container">🎄</div>
            <svg id="fan" class="fan-svg" viewBox="0 0 100 100" style="animation: none;">
                <defs><linearGradient id="bladeGrad" x1="0%" y1="0%" x2="100%" y2="100%"><stop offset="0%" stop-color="var(--fan-color)" /><stop offset="100%" stop-color="#1c1c1e" /></linearGradient></defs>
                <g fill="url(#bladeGrad)" stroke="var(--fan-color)" stroke-width="0.5">
                    <path d="M50 50 Q 60 15 90 20 Q 70 45 50 50" /><path d="M50 50 Q 60 15 90 20 Q 70 45 50 50" transform="rotate(60 50 50)"/><path d="M50 50 Q 60 15 90 20 Q 70 45 50 50" transform="rotate(120 50 50)"/><path d="M50 50 Q 60 15 90 20 Q 70 45 50 50" transform="rotate(180 50 50)"/><path d="M50 50 Q 60 15 90 20 Q 70 45 50 50" transform="rotate(240 50 50)"/><path d="M50 50 Q 60 15 90 20 Q 70 45 50 50" transform="rotate(300 50 50)"/>
                </g>
                <circle cx="50" cy="50" r="14" fill="#111" stroke="var(--fan-color)" stroke-width="2"/><polygon points="50,43 58,58 42,58" fill="#fff" />
            </svg>
        </div>
        <div style="color: #888; font-size: 14px; margin-bottom: 15px;" id="hashrate-text">Скорость: 0 GH/s | Серверов: 0</div>
        <button class="btn btn-claim" onclick="claim()">Собрать (Claim)</button>
        <button class="btn btn-winter" onclick="toggleWinter()">🎄 Включить зимний вайб</button>
    </div>
    <div id="tab-servers" class="content">
        <h2 style="text-align: left; margin-top: 0;">Серверы</h2>
        <div class="card" style="padding: 10px 20px;">
            <div class="server-item"><div><div class="server-title">1 vCPU / 1 GB RAM</div><div class="server-desc">≈ 0.34 TON/day</div><div class="server-sub">463 GH/s</div></div><button class="btn btn-buy" onclick="buyServer(3, 463)">3 TON</button></div>
            <div class="server-item"><div><div class="server-title">1 vCPU / 2 GB RAM</div><div class="server-desc">≈ 0.49 TON/day</div><div class="server-sub">670 GH/s</div></div><button class="btn btn-buy" onclick="buyServer(5.5, 670)">5.5 TON</button></div>
            <div class="server-item"><div><div class="server-title">2 vCPU / 4 GB RAM</div><div class="server-desc">≈ 0.9 TON/day</div><div class="server-sub">1,286 GH/s</div></div><button class="btn btn-buy" onclick="buyServer(10, 1286)">10 TON</button></div>
            <div class="server-item"><div><div class="server-title">4 vCPU / 6 GB RAM</div><div class="server-desc">≈ 1.7 TON/day</div><div class="server-sub">2,315 GH/s</div></div><button class="btn btn-buy" onclick="buyServer(16, 2315)">16 TON</button></div>
        </div>
    </div>
    <div id="tab-shop" class="content">
        <h2 style="text-align: left; margin-top: 0;">Магазин</h2>
        <div class="card" style="padding: 10px 20px;">
            <div class="skin-item"><div style="display: flex; align-items: center;"><div class="skin-color-circle" style="background: #9d4edd;"></div><div class="server-title">Default</div></div><button class="btn btn-buy" onclick="equipSkin('default')">Надеть</button></div>
            <div class="skin-item"><div style="display: flex; align-items: center;"><div class="skin-color-circle" style="background: #ffd700;"></div><div class="server-title">Gold</div></div><button class="btn btn-buy" onclick="buySkin(2.66, 'gold')">2.66 TON</button></div>
            <div class="skin-item"><div style="display: flex; align-items: center;"><div class="skin-color-circle" style="background: #00ff00;"></div><div class="server-title">Emerald</div></div><button class="btn btn-buy" onclick="buySkin(2.66, 'emerald')">2.66 TON</button></div>
            <div class="skin-item"><div style="display: flex; align-items: center;"><div class="skin-color-circle" style="background: #ff0033;"></div><div class="server-title">Ruby</div></div><button class="btn btn-buy" onclick="buySkin(2.66, 'ruby')">2.66 TON</button></div>
            <div class="skin-item"><div style="display: flex; align-items: center;"><div class="skin-color-circle" style="background: #00d4ff;"></div><div class="server-title">Ice</div></div><button class="btn btn-buy" onclick="buySkin(2.66, 'ice')">2.66 TON</button></div>
        </div>
    </div>
    <div class="bottom-nav">
        <button class="nav-btn active" id="btn-tab-mining" onclick="switchTab('mining')"><span class="nav-icon">⚙️</span> Mining</button>
        <button class="nav-btn" id="btn-tab-servers" onclick="switchTab('servers')"><span class="nav-icon">🖥</span> Servers</button>
        <button class="nav-btn" id="btn-tab-shop" onclick="switchTab('shop')"><span class="nav-icon">🛍</span> Shop</button>
    </div>
    <script>
        const canvas = document.getElementById('snowCanvas'); const ctx = canvas.getContext('2d'); let snowflakes = []; let isWinter = false;
        function resizeCanvas() { canvas.width = window.innerWidth; canvas.height = window.innerHeight; } window.addEventListener('resize', resizeCanvas); resizeCanvas();
        class Snowflake { constructor() { this.x = Math.random() * canvas.width; this.y = Math.random() * canvas.height; this.r = Math.random() * 2.5 + 0.5; this.s = Math.random() * 1.5 + 0.5; this.w = Math.random() * 0.5 - 0.25; this.o = Math.random() * 0.5 + 0.3; } update() { this.y += this.s; this.x += this.w; if (this.y > canvas.height) { this.y = -10; this.x = Math.random() * canvas.width; } } draw() { ctx.beginPath(); ctx.arc(this.x, this.y, this.r, 0, Math.PI * 2); ctx.fillStyle = `rgba(255, 255, 255, ${this.o})`; ctx.fill(); } }
        function initSnow() { snowflakes = []; for (let i = 0; i < 100; i++) snowflakes.push(new Snowflake()); }
        function animateSnow() { if (!isWinter) return; ctx.clearRect(0, 0, canvas.width, canvas.height); snowflakes.forEach(f => { f.update(); f.draw(); }); requestAnimationFrame(animateSnow); }
        function toggleWinter() { isWinter = !isWinter; if (isWinter) { document.body.classList.add('winter-mode'); document.documentElement.style.setProperty('--bg-color', '#0a1128'); if (snowflakes.length === 0) initSnow(); animateSnow(); } else { document.body.classList.remove('winter-mode'); document.documentElement.style.setProperty('--bg-color', '#0b0b0b'); ctx.clearRect(0, 0, canvas.width, canvas.height); } renderFan(); }
        let tg = window.Telegram.WebApp; tg.expand(); let userId = tg.initDataUnsafe?.user?.id || 123456789;
        const skins = { 'default': { c: '#9d4edd', g: 'rgba(157, 78, 221, 0.6)' }, 'gold': { c: '#ffd700', g: 'rgba(255, 215, 0, 0.6)' }, 'emerald': { c: '#00ff00', g: 'rgba(0, 255, 0, 0.6)' }, 'ruby': { c: '#ff0033', g: 'rgba(255, 0, 51, 0.6)' }, 'ice': { c: '#00d4ff', g: 'rgba(0, 212, 255, 0.6)' } };
        let userData = { balance: 0, hashrate: 0, servers: 0, uncollected: 0, skin_color: 'default' }; let lastFetch = Date.now();
        function switchTab(tabName) { document.querySelectorAll('.content').forEach(el => el.classList.remove('active')); document.querySelectorAll('.nav-btn').forEach(el => el.classList.remove('active')); document.getElementById('tab-' + tabName).classList.add('active'); document.getElementById('btn-tab-' + tabName).classList.add('active'); fetchData(); }
        function renderFan() { let fanColor = skins[userData.skin_color] || skins['default']; if (isWinter) { document.documentElement.style.setProperty('--fan-color', '#00d4ff'); document.documentElement.style.setProperty('--fan-glow', 'rgba(0, 212, 255, 0.6)'); } else { document.documentElement.style.setProperty('--fan-color', fanColor.c); document.documentElement.style.setProperty('--fan-glow', fanColor.g); } let fan = document.getElementById('fan'); if (userData.hashrate > 0) { let speed = Math.max(0.5, 3 - (userData.hashrate / 1500)); fan.style.animation = `spin ${speed}s linear infinite`; } else { fan.style.animation = 'none'; } }
        function updateUI() { let timePassed = (Date.now() - lastFetch) / 1000; let currentUncollected = userData.uncollected + (timePassed * (userData.hashrate / 10000)); document.getElementById('total-balance').innerHTML = `${userData.balance.toFixed(4)} <span style="font-size: 16px; color: #888;">MRS TON</span>`; document.getElementById('uncollected').innerText = `+${currentUncollected.toFixed(6)}`; document.getElementById('hashrate-text').innerText = `Скорость: ${userData.hashrate} GH/s | Серверов: ${userData.servers}`; } setInterval(updateUI, 100);
        async function fetchWithRetry(url, options = {}, retries = 3) { const loader = document.getElementById('loader'); if (!options.silent) loader.style.display = 'flex'; for (let i = 0; i < retries; i++) { try { const res = await fetch(url, options); if (!res.ok) throw new Error('Network response was not ok'); if (!options.silent) loader.style.display = 'none'; return await res.json(); } catch (err) { if (i === retries - 1) { if (!options.silent) loader.style.display = 'none'; throw err; } await new Promise(r => setTimeout(r, 1000)); } } }
        async function fetchData() { try { let data = await fetchWithRetry(`/api/user/${userId}`, {silent: true}); userData = data; lastFetch = Date.now(); updateUI(); renderFan(); } catch(e) { console.log("Ошибка обновления"); } }
        async function claim() { try { let data = await fetchWithRetry(`/api/claim/${userId}`, {method: 'POST'}); if(data.error) tg.showAlert("❌ " + data.error); else { tg.showAlert("✅ Собрано!"); fetchData(); } } catch(e) { tg.showAlert("❌ Не удалось собрать."); } }
        async function buyServer(price, hashrate) { try { let data = await fetchWithRetry(`/api/buy/${userId}/${price}/${hashrate}`, {method: 'POST'}); if(data.error) { tg.showAlert("❌ " + data.error); } else { tg.showAlert("✅ Сервер куплен!"); fetchData(); } } catch(e) { tg.showAlert("❌ Ошибка соединения."); } }
        async function buySkin(price, colorName) { try { let data = await fetchWithRetry(`/api/buy_skin/${userId}/${price}/${colorName}`, {method: 'POST'}); if(data.error) { tg.showAlert("❌ " + data.error); } else { tg.showAlert("✅ Скин куплен!"); fetchData(); } } catch(e) { tg.showAlert("❌ Ошибка соединения."); } }
        async function equipSkin(colorName) { try { await fetchWithRetry(`/api/equip_skin/${userId}/${colorName}`, {method: 'POST'}); fetchData(); } catch(e) { tg.showAlert("Ошибка"); } }
        fetchData();
    </script>
</body>
</html>
"""

@app.route('/')
def index(): return render_template_string(HTML_CODE)

@app.route('/api/user/<int:user_id>')
def api_get_user(user_id):
    user = get_user(user_id)
    return jsonify({'balance': user['balance'], 'hashrate': user['hashrate'], 'servers': user['servers'], 'uncollected': calculate_mined(user), 'skin_color': user['skin_color']})

@app.route('/api/claim/<int:user_id>', methods=['POST'])
def api_claim(user_id):
    user = get_user(user_id)
    mined = calculate_mined(user)
    if mined <= 0: return jsonify({'error': 'Нечего собирать!'})
    with db_lock:
        user['balance'] += mined
        user['last_claim'] = time.time()
    return jsonify({'success': True})

@app.route('/api/buy/<int:user_id>/<float:price>/<float:hashrate>', methods=['POST'])
def api_buy(user_id, price, hashrate):
    user = get_user(user_id)
    if user['balance'] < price: return jsonify({'error': 'Мало монет!'})
    with db_lock:
        user['balance'] -= price
        user['hashrate'] += hashrate
        user['servers'] += 1
    return jsonify({'success': True})

@app.route('/api/buy_skin/<int:user_id>/<float:price>/<string:color>', methods=['POST'])
def api_buy_skin(user_id, price, color):
    user = get_user(user_id)
    if user['balance'] < price: return jsonify({'error': 'Мало монет!'})
    with db_lock:
        user['balance'] -= price
        user['skin_color'] = color
    return jsonify({'success': True})

@app.route('/api/equip_skin/<int:user_id>/<string:color>', methods=['POST'])
def api_equip_skin(user_id, color):
    user = get_user(user_id)
    with db_lock: user['skin_color'] = color
    return jsonify({'success': True})

# ==========================================
# 4. БОТ (ВЕБХУКИ)
# ==========================================
bot = telebot.TeleBot(BOT_TOKEN)

@bot.message_handler(commands=['start'])
def start(message):
    get_user(message.from_user.id)
    markup = types.InlineKeyboardMarkup()
    web_app_info = types.WebAppInfo(url=PUBLIC_URL) 
    markup.add(types.InlineKeyboardButton("🚀 Открыть Майнер", web_app=web_app_info))
    bot.send_message(message.chat.id, "Жми кнопку ниже:", reply_markup=markup)

@app.route('/' + BOT_TOKEN, methods=['POST'])
def getMessage():
    json_string = request.get_data().decode('utf-8')
    update = telebot.types.Update.de_json(json_string)
    bot.process_new_updates([update])
    return "!", 200

@app.route('/set_webhook')
def set_webhook():
    bot.remove_webhook()
    success = bot.set_webhook(url=PUBLIC_URL + '/' + BOT_TOKEN)
    if success: return "Webhook установлен! Бот работает."
    else: return "Ошибка установки вебхука."

if __name__ == "__main__":
    port = int(os.environ.get('PORT', 10000))
    app.run(host="0.0.0.0", port=port)
