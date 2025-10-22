import telebot
import requests
import json
import time
from telebot import types

# ==== Налаштування та константи ====
# ==== Вставте свій токен ====
TOKEN = "ВАШ_ТОКЕН"

bot = telebot.TeleBot(TOKEN)

MONOBANK_API = "https://api.monobank.ua/bank/currency"
HISTORY_FILE = "storage.json"
CURRENCY_CODES = {"USD": 840, "EUR": 978, "PLN": 985}
UAH_CODE = 980

cached_rates = None
last_update_time = 0
CACHE_LIFETIME_SECONDS = 300  # 5 хвилин


# ==== Допоміжні функції ====
def load_history():
    try:
        with open(HISTORY_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return []


def save_history(history):
    history = history[-10:]
    with open(HISTORY_FILE, "w", encoding="utf-8") as f:
        json.dump(history, f, ensure_ascii=False, indent=2)


def get_currency_rates():
    global cached_rates, last_update_time

    if time.time() - last_update_time < CACHE_LIFETIME_SECONDS:
        return cached_rates

    try:
        response = requests.get(MONOBANK_API)
        response.raise_for_status()
        cached_rates = response.json()
        last_update_time = time.time()
        print("Курси валют успішно оновлено з API.")
        return cached_rates
    except requests.exceptions.RequestException as e:
        print(f"Помилка при отриманні курсів: {e}")
        return None


def convert_currency(amount, from_ccy, to_ccy):
    rates = get_currency_rates()
    if rates is None:
        return None, "⚠️ Не вдалося отримати курси валют. Спробуйте пізніше."

    target_rate = None

    for rate in rates:
        if rate.get("currencyCodeA") == to_ccy and rate.get("currencyCodeB") == UAH_CODE:
            target_rate = rate.get("rateBuy") or rate.get("rateCross")
            break

    if target_rate is None:
        return None, "❌ Не знайдено курс для обраної валюти."

    result = round(amount / target_rate, 2)
    return result, "✅ Успішно"


# ==== Команди бота ====
@bot.message_handler(commands=["start", "help"])
def send_welcome(message):
    bot.reply_to(
        message,
        "Привіт 👋 Я бот-конвертер валют.\n\n"
        "Введи суму у гривнях (UAH), а я допоможу конвертувати її в обрану валюту.\n"
        "Доступні валюти: USD, EUR, PLN.\n"
        "Щоб переглянути історію, натисніть /history."
    )


@bot.message_handler(commands=["history"])
def show_history(message):
    history = load_history()
    if not history:
        bot.send_message(message.chat.id, "Історія пуста 📭")
        return

    text = "📊 **Останні 10 запитів:**\n\n"
    for i, record in enumerate(history, 1):
        try:
            uah_amount = record["UAH"]
            target_ccy, result = list(record.items())[1]
            text += f"{i}. {uah_amount} UAH -> {result} {target_ccy}\n"
        except (KeyError, IndexError):
            continue

    bot.send_message(message.chat.id, text, parse_mode="Markdown")


@bot.message_handler(func=lambda msg: msg.text.isdigit())
def ask_currency(message):
    amount = float(message.text)

    markup = types.ReplyKeyboardMarkup(one_time_keyboard=True, resize_keyboard=True)
    for ccy in CURRENCY_CODES.keys():
        markup.add(ccy)

    msg = bot.send_message(
        message.chat.id,
        f"Ти ввів {amount} UAH 💸\nВибери цільову валюту:",
        reply_markup=markup,
    )
    bot.register_next_step_handler(msg, lambda m: process_conversion(m, amount))


@bot.message_handler(func=lambda msg: True, content_types=['text'])
def handle_invalid_input(message):
    bot.reply_to(message, "Будь ласка, введіть числове значення суми в гривнях.")


def process_conversion(message, amount):
    target_currency = message.text.upper()
    target_code = CURRENCY_CODES.get(target_currency)

    if not target_code:
        bot.send_message(message.chat.id, "❌ Невідома валюта. Спробуй ще раз.")
        return

    result, status = convert_currency(amount, UAH_CODE, target_code)

    if result is not None:
        answer = f"{amount} UAH = {result} {target_currency} ✅"
        bot.send_message(message.chat.id, answer)

        history = load_history()
        history.append({"UAH": amount, target_currency: result})
        save_history(history)
    else:
        bot.send_message(message.chat.id, status)


# ==== Запуск бота ====
if __name__ == "__main__":
    print("Бот запущений...")
    bot.polling(none_stop=True)