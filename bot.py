import telebot
from telebot import types
import requests
import time
import threading
from flask import Flask
import os
import logging

# লগিং
logging.basicConfig(level=logging.INFO)

# ==========================================
# 🌐 WEB SERVER (Render Port Fix)
# ==========================================
app = Flask(__name__)

@app.route('/')
def home():
    return "✅ Wingo Bot is Running on Render!"

def run_web():
    # Render এর জন্য ডাইনামিক পোর্ট জরুরি
    port = int(os.environ.get("PORT", 10000))
    app.run(host='0.0.0.0', port=port)

# ==========================================
# 🔧 CONFIGURATION
# ==========================================
API_TOKEN = "7709568330:AAFbHO6qxYYofEpvtVlFpXgXZP9qtr-dFlw"   # <--- টোকেন বসান
CHANNEL_USERNAME = "@SH_tricks"
API_URL = "https://draw.ar-lottery01.com/WinGo/WinGo_30S/GetHistoryIssuePage.json"

WIN_STICKER_ID = "CAACAgIAAxkBAAELxall0z5q5q5q5q5q5q5q5q5q5q5q5" 
LOSS_STICKER_ID = "CAACAgIAAxkBAAELxatl0z5q5q5q5q5q5q5q5q5q5q5q5"

bot = telebot.TeleBot(API_TOKEN)
active_users = {}
last_predictions = {}

# ==========================================
# 🧠 LOGIC
# ==========================================
def analyze_prediction(history_list):
    try:
        sizes = []
        for game in history_list[:5]:
            num = int(game['number'])
            if num <= 4: sizes.append("Small")
            else: sizes.append("Big")
        
        latest = sizes[0]
        prev1 = sizes[1]
        prev2 = sizes[2]
        
        if latest == prev1 == prev2: return latest, f"Dragon Trend ({latest})"
        if latest == prev2 and latest != prev1: return prev1, "ZigZag Pattern"
        
        # Math Logic
        last_num = int(history_list[0]['number'])
        prev_num = int(history_list[1]['number'])
        total = last_num + prev_num
        
        if total % 2 != 0: return "Big", f"Math: Odd ({total})"
        else: return "Small", f"Math: Even ({total})"
    except:
        return "Big", "Trend Analysis"

def fetch_data():
    try:
        timestamp = int(time.time() * 1000)
        url = f"{API_URL}?ts={timestamp}&page=1&size=10"
        headers = {"User-Agent": "Mozilla/5.0 (Linux; Android 10; Mobile)"}
        
        response = requests.get(url, headers=headers, timeout=10)
        data = response.json()
        
        if 'data' in data and 'list' in data['data']:
            latest_game = data['data']['list'][0]
            issue = latest_game['issueNumber']
            number = int(latest_game['number'])
            
            actual_raw = "Big" if number >= 5 else "Small"
            actual_show = "BIG 🐘" if number >= 5 else "SMALL 🐜"
            pred_raw, reason = analyze_prediction(data['data']['list'])
            pred_show = "BIG 🐘" if pred_raw == "Big" else "SMALL 🐜"
            
            return issue, number, actual_raw, actual_show, pred_raw, pred_show, reason
        return None, None, None, None, None, None, None
    except Exception as e:
        print(f"API Error: {e}")
        return None, None, None, None, None, None, None

# ==========================================
# 🔄 AUTO LOOP (Duplicate Msg Fix)
# ==========================================
def run_auto_prediction(chat_id):
    last_processed_issue = None
    
    # ইউজার যদি স্টপ করে দেয়, তবে লুপ চলবে না
    if not active_users.get(chat_id, False):
        return

    bot.send_message(chat_id, "🚀 **Auto Loop Started!** Monitoring...")
    
    while active_users.get(chat_id, False):
        try:
            issue, number, actual_raw, actual_show, pred_raw, pred_show, reason = fetch_data()
            
            if issue and issue != last_processed_issue:
                # Win/Loss Check
                if chat_id in last_predictions:
                    saved_pred = last_predictions[chat_id]
                    if saved_pred == actual_raw:
                        try: bot.send_sticker(chat_id, WIN_STICKER_ID)
                        except: bot.send_message(chat_id, "🏆 WIN!")
                    else:
                        try: bot.send_sticker(chat_id, LOSS_STICKER_ID)
                        except: bot.send_message(chat_id, "💔 LOSS!")
                
                next_issue = int(issue) + 1
                
                # Safe Text Mode
                msg_text = f"━━━━━━━━━━━━━━━━━━\n🆔 Issue: {issue}\n🎲 Result: {actual_show}\n\n🔮 NEXT: {next_issue}\n🔥 {pred_show} 🔥\n💡 Logic: {reason}\n━━━━━━━━━━━━━━━━━━"
                
                markup = types.InlineKeyboardMarkup()
                markup.add(types.InlineKeyboardButton("🛑 STOP", callback_data="stop_auto"))
                
                bot.send_message(chat_id, msg_text, reply_markup=markup)
                
                last_processed_issue = issue
                last_predictions[chat_id] = pred_raw
            
            time.sleep(5)
        except: time.sleep(5)

# ==========================================
# 🤖 HANDLERS
# ==========================================
@bot.message_handler(commands=['start'])
def start(m):
    # স্ট্যাটাস ক্লিয়ার করা (যাতে ডুপ্লিকেট না হয়)
    active_users[m.chat.id] = False
    
    key = types.InlineKeyboardMarkup()
    key.add(types.InlineKeyboardButton("🚀 START AUTO", callback_data="start_auto"))
    bot.send_message(m.chat.id, "👋 Wingo Bot Online (Render)!", reply_markup=key)

@bot.callback_query_handler(func=lambda call: True)
def query(call):
    chat_id = call.message.chat.id
    
    if call.data == "start_auto":
        # ডাবল ক্লিক আটকানো
        if active_users.get(chat_id, False):
            bot.answer_callback_query(call.id, "⚠️ Already Running!")
            return

        active_users[chat_id] = True
        threading.Thread(target=run_auto_prediction, args=(chat_id,)).start()
        bot.answer_callback_query(call.id, "Started!")
        
    elif call.data == "stop_auto":
        active_users[chat_id] = False
        bot.send_message(chat_id, "🛑 Stopped.")

# ==========================================
# 🔥 MAIN RUNNER (Fix for Loop Issue)
# ==========================================
if __name__ == "__main__":
    # 1. Web Server Start
    threading.Thread(target=run_web).start()
    
    print("✅ Bot Starting on Render...")
    
    # 2. পেন্ডিং মেসেজ ডিলিট করা (সবচেয়ে জরুরি লাইন)
    try:
        bot.delete_webhook(drop_pending_updates=True)
        print("♻️ Pending updates cleared!")
    except: pass
    
    # 3. Bot Start
    bot.infinity_polling(skip_pending=True)