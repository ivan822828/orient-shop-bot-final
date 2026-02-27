import os
import logging
from flask import Flask, request
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, Bot
from telegram.ext import Updater, CommandHandler, CallbackQueryHandler, MessageHandler, Filters, ConversationHandler

# ========== НАСТРОЙКА ==========
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Токен берется из переменных окружения
BOT_TOKEN = os.environ.get("BOT_TOKEN")
if not BOT_TOKEN:
    logger.error("❌ BOT_TOKEN не найден! Добавь его в переменные окружения на Render")
    exit(1)

# Состояния диалога
SELECTING_PRODUCT, SELECTING_CITY, ENTERING_WEIGHT, PAYMENT_CHOICE = range(4)

# ========== ТВОИ ДАННЫЕ ==========
PRODUCTS = {
    "قهوه عربیکا": 3000,
    "چای سیاه": 1000,
    "بادام": 1200,
    "عسل گل": 2500,
}

CITIES = [
    "تهران", "مشهد", "اصفهان", "کرج", "تبریز",
    "شیراز", "اهواز", "قم", "کرمانشاه", "ارومیه",
]

PAYMENT_DETAILS = {
    "bank_card": "2202 1234 5678 9010\nИван Иванов\nДо 12/26",
    "crypto": "TAbcDEfGhIJkLmNOPqRsTuVwXyZ1234567",
    "yoomoney": "4100 1234 5678 9012"
}

user_data = {}

# ========== FLASK ==========
app = Flask(__name__)

# ========== БОТ ==========
bot = Bot(token=BOT_TOKEN)

# ========== ОБРАБОТЧИКИ ==========

def start(update: Update, context):
    user_id = update.effective_user.id
    user_data[user_id] = {}
    
    keyboard = [[InlineKeyboardButton(p, callback_data=p)] for p in PRODUCTS]
    update.message.reply_text(
        "🔑 به فروشگاه خوش آمدید!\n\n👇 کالا را انتخاب کنید:",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )
    return SELECTING_PRODUCT

def product_selected(update: Update, context):
    query = update.callback_query
    query.answer()
    user_id = query.from_user.id
    user_data[user_id] = {"product": query.data}
    
    keyboard = []
    for city in CITIES:
        keyboard.append([InlineKeyboardButton(city, callback_data=f"city_{city}")])
    
    query.message.reply_text(
        "🏙️ شهر را انتخاب کنید:",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )
    return SELECTING_CITY

def city_selected(update: Update, context):
    query = update.callback_query
    query.answer()
    user_id = query.from_user.id
    user_data[user_id]["city"] = query.data.replace("city_", "")
    
    query.edit_message_text("✍️ وزن را به گرم وارد کنید:")
    return ENTERING_WEIGHT

def weight_received(update: Update, context):
    user_id = update.message.from_user.id
    try:
        weight = float(update.message.text)
        if weight <= 0:
            update.message.reply_text("❌ وزن باید بیشتر از صفر باشد:")
            return ENTERING_WEIGHT
        
        product = user_data[user_id]["product"]
        city = user_data[user_id]["city"]
        total = PRODUCTS[product] * weight
        user_data[user_id].update({"weight": weight, "total": total})
        
        keyboard = [
            [InlineKeyboardButton("💳 پرداخت", callback_data="show_payment")],
            [InlineKeyboardButton("🔄 جدید", callback_data="new_order")],
        ]
        update.message.reply_text(
            f"🛒 سفارش شما:\n"
            f"• کالا: {product}\n"
            f"• شهر: {city}\n"
            f"• وزن: {weight} گرم\n"
            f"💰 مبلغ: {total} روبل",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )
        return PAYMENT_CHOICE
    except ValueError:
        update.message.reply_text("❌ لطفاً عدد وارد کنید:")
        return ENTERING_WEIGHT

def payment_choice(update: Update, context):
    query = update.callback_query
    query.answer()
    
    if query.data == "show_payment":
        data = user_data.get(query.from_user.id, {})
        text = "💳 مشخصات پرداخت:\n\n"
        text += f"💳 کارت:\n{PAYMENT_DETAILS['bank_card']}\n\n"
        text += f"💰 کریپتو:\n{PAYMENT_DETAILS['crypto']}\n\n"
        text += f"💵 ЮMoney:\n{PAYMENT_DETAILS['yoomoney']}\n\n"
        text += f"مبلغ: {data.get('total', 0)} روبل"
        query.edit_message_text(text)
        return ConversationHandler.END
    else:
        user_data.pop(query.from_user.id, None)
        return start(query, context)

def cancel(update: Update, context):
    user_data.pop(update.message.from_user.id, None)
    update.message.reply_text("❌ لغو شد.")
    return ConversationHandler.END

# ========== НАСТРОЙКА ОБРАБОТЧИКОВ ==========
def setup_dispatcher(dp):
    conv_handler = ConversationHandler(
        entry_points=[CommandHandler("start", start)],
        states={
            SELECTING_PRODUCT: [CallbackQueryHandler(product_selected)],
            SELECTING_CITY: [CallbackQueryHandler(city_selected)],
            ENTERING_WEIGHT: [MessageHandler(Filters.text & ~Filters.command, weight_received)],
            PAYMENT_CHOICE: [CallbackQueryHandler(payment_choice)],
        },
        fallbacks=[CommandHandler("cancel", cancel)],
    )
    dp.add_handler(conv_handler)

# ========== FLASK МАРШРУТЫ ==========
@app.route('/', methods=['GET'])
def index():
    return "✅ Bot is running!"

@app.route('/health', methods=['GET'])
def health():
    return "OK", 200

@app.route(f'/webhook/{BOT_TOKEN}', methods=['POST'])
def webhook():
    try:
        update = Update.de_json(request.get_json(), bot)
        dp = updater.dispatcher
        dp.process_update(update)
        return 'ok', 200
    except Exception as e:
        logger.error(f"Webhook error: {e}")
        return 'error', 500

# ========== ЗАПУСК ==========
updater = None

if __name__ == "__main__":
    updater = Updater(token=BOT_TOKEN, use_context=True)
    setup_dispatcher(updater.dispatcher)
    
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)

if __name__ != "__main__":
    updater = Updater(token=BOT_TOKEN, use_context=True)
    setup_dispatcher(updater.dispatcher)
