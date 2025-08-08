# Сервер для приёма заявок от пассажиров и отправки их водителю в Telegram
from fastapi import FastAPI, Request
import uvicorn
import asyncio

from aiogram import Bot, types, Router
from aiogram.filters import Command
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
import sqlite3
import os
import sqlite3
TOKEN = "8425691670:AAGIKMrJ97YHT4aXxESTISzYQFbST0nImDQ"  # токен бота водителя
DB_PATH = r"C:\Users\Владелец\Новая папка (2)\BD\drivers.db"

bot = Bot(token=TOKEN)
router = Router()
app = FastAPI()

# --- Работа с БД ---
def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS drivers (
            chat_id INTEGER PRIMARY KEY,
            name TEXT,
            surname TEXT,
            phone TEXT,
            paid INTEGER DEFAULT 0,
            subscription_until TEXT
        )
    """)
    # Миграция: если поле subscription_until отсутствует, добавить его
    try:
        c.execute("ALTER TABLE drivers ADD COLUMN subscription_until TEXT")
    except Exception:
        pass
    conn.commit()
    conn.close()

def add_driver(chat_id: int, name: str, surname: str, phone: str):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("INSERT OR IGNORE INTO drivers (chat_id, name, surname, phone, paid) VALUES (?, ?, ?, ?, 0)", (chat_id, name, surname, phone))
    conn.commit()
    conn.close()

def driver_exists(chat_id: int):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT 1 FROM drivers WHERE chat_id = ?", (chat_id,))
    result = c.fetchone()
    conn.close()
    return result is not None

def set_driver_paid(chat_id: int):
    import datetime
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    # Подписка на 30 дней с текущего момента
    until = (datetime.datetime.utcnow() + datetime.timedelta(days=30)).strftime("%Y-%m-%d")
    c.execute("UPDATE drivers SET paid = 1, subscription_until = ? WHERE chat_id = ?", (until, chat_id))
    conn.commit()
    conn.close()

def is_driver_paid(chat_id: int):
    import datetime
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT paid, subscription_until FROM drivers WHERE chat_id = ?", (chat_id,))
    result = c.fetchone()
    conn.close()
    if result is None:
        return False
    paid, until = result
    if not paid:
        return False
    if until is None:
        return False
    try:
        until_date = datetime.datetime.strptime(until, "%Y-%m-%d")
        if until_date < datetime.datetime.utcnow():
            # Автоотключение подписки
            conn = sqlite3.connect(DB_PATH)
            c = conn.cursor()
            c.execute("UPDATE drivers SET paid = 0 WHERE chat_id = ?", (chat_id,))
            conn.commit()
            conn.close()
            return False
        return True
    except Exception:
        return False


# Получить всех водителей
def get_all_driver_ids():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT chat_id FROM drivers")
    ids = [row[0] for row in c.fetchall()]
    conn.close()
    return ids

# Получить только водителей с активной подпиской
def get_paid_driver_ids():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT chat_id FROM drivers WHERE paid = 1")
    ids = [row[0] for row in c.fetchall()]
    conn.close()
    return ids

# Получить только водителей, которые зарегистрированы, но не оплатили
def get_unpaid_driver_ids():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT chat_id FROM drivers WHERE paid = 0")
    ids = [row[0] for row in c.fetchall()]
    conn.close()
    return ids

# ---

# Храним сообщения с заявками: order_id -> list of (chat_id, message_id)
orders_messages = {}

def build_accept_keyboard(order_id):
    return InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text="Принять заказ", callback_data=f"accept_{order_id}")]]
    )


# Состояния регистрации водителя
driver_states = {}

@router.message(Command("register"))
async def register_driver(message: types.Message):
    if driver_exists(message.from_user.id):
        if is_driver_paid(message.from_user.id):
            await message.answer("Вы уже зарегистрированы и подписка активна. Вы получаете заказы.")
        else:
            await message.answer("Вы уже зарегистрированы. Для получения заказов оплатите подписку через /paid.")
        return
    driver_states[message.from_user.id] = {"step": "name"}
    await message.answer("Введите ваше имя:")


# Блокируем обработку любых регистрационных шагов, если водитель уже зарегистрирован
@router.message(lambda msg: driver_states.get(msg.from_user.id, {}).get("step") == "name")
async def get_driver_name(message: types.Message):
    if driver_exists(message.from_user.id):
        await message.answer("Вы уже зарегистрированы. Для получения заказов оплатите подписку через /paid.")
        return
    driver_states[message.from_user.id]["name"] = message.text
    driver_states[message.from_user.id]["step"] = "phone"
    await message.answer("Введите ваш номер телефона:")


@router.message(lambda msg: driver_states.get(msg.from_user.id, {}).get("step") == "phone")
async def get_driver_phone(message: types.Message):
    if driver_exists(message.from_user.id):
        await message.answer("Вы уже зарегистрированы. Для получения заказов оплатите подписку по ссылке ниже.")
        return
    driver_states[message.from_user.id]["phone"] = message.text
    name = driver_states[message.from_user.id]["name"]
    phone = driver_states[message.from_user.id]["phone"]
    add_driver(message.from_user.id, name, "", phone)
    driver_states[message.from_user.id]["step"] = None

    binance_pay_url = "https://pay.binance.com/qr/TLp9ywDJgvvbnUNTAytGBYdrZQe1BYZCox"
    from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
    pay_keyboard = InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="Оплатить 50 USDT через Binance Pay")]
        ]
    )
    await message.answer(
        "Для активации подписки оплатите 50 USDT через Binance Pay по кнопке ниже.\n\n"
        "❗️ В комментарии к переводу обязательно укажите свой chat_id: <b>" + str(message.from_user.id) + "</b>",
        reply_markup=pay_keyboard,
        parse_mode="HTML"
    )


async def notify_expiring_subscriptions():
    import datetime
    while True:
        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        tomorrow = (datetime.datetime.utcnow() + datetime.timedelta(days=1)).strftime("%Y-%m-%d")
        c.execute("SELECT chat_id, subscription_until FROM drivers WHERE paid = 1 AND subscription_until = ?", (tomorrow,))
        for chat_id, until in c.fetchall():
            try:
                await bot.send_message(chat_id, f"Ваша подписка истекает {until}. Для продления оплатите 50 USDT и нажмите /paid.")
            except Exception:
                pass
        conn.close()
        await asyncio.sleep(60 * 60 * 12)  


@router.message(Command("start"))
async def start_driver(message: types.Message):
    from aiogram.types import KeyboardButton, ReplyKeyboardMarkup, WebAppInfo
    if not driver_exists(message.from_user.id):
        await register_driver(message)
        return
    keyboard = ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="Открыть карту (Google Maps)", web_app=WebAppInfo(url="https://maps.googleapis.com/maps/api/staticmap?center=Dubai&zoom=15&size=600x400&key=AIzaSyBmT20Yaajiizm6dgOMGJ2eiWeaEbFtnpQ"))],
            [KeyboardButton(text="Мои заказы")]
        ],
        resize_keyboard=True
    )
    await message.answer("Добро пожаловать! Выберите действие:", reply_markup=keyboard)

@router.message(lambda msg: msg.text == "Открыть карту (Google Maps)")
async def open_map_driver(message: types.Message):
    maps_url = "https://maps.google.com"
    await message.answer(f"Открыть карту: {maps_url}")

@router.message(lambda msg: msg.text == "Мои заказы")
async def my_orders_button(message: types.Message):
    await message.answer("У вас пока нет активных заказов.")

@app.post("/new_order")
async def new_order(request: Request):
    data = await request.json()
    order_id = str(data.get("user_id")) + "_" + str(hash(data.get("address")))
    # Формируем текст заявки для водителя
    text = (
        f"Новая заявка!\n"
        f"Телефон: {data.get('phone')}\n"
        f"Откуда: {data.get('from', data.get('address', ''))}\n"
        f"Куда: {data.get('to', '')}"
    )
    
    orders_messages[order_id] = []
   
    orders_messages[order_id + "_client"] = {
        "name": data.get("name"),
        "surname": data.get("surname"),
        "phone": data.get("phone"),
        "address": data.get("address"),
        "user_id": data.get("user_id")
    }
    paid_driver_ids = set(get_paid_driver_ids())
    for chat_id in paid_driver_ids:
        # Только реально оплатившие получают заявку
        if is_driver_paid(chat_id):
            try:
                msg = await bot.send_message(chat_id, text, reply_markup=build_accept_keyboard(order_id))
                orders_messages[order_id].append((chat_id, msg.message_id))
            except Exception:
                pass
    return {"status": "ok"}

@router.callback_query(lambda c: c.data and c.data.startswith("accept_"))
async def accept_order(callback: types.CallbackQuery):
    order_id = callback.data.replace("accept_", "")
    accepted_driver_id = callback.from_user.id
    # Проверяем, что заказ ещё существует (не был взят ранее)
    if order_id not in orders_messages:
        # Проверяем, был ли водитель среди получателей заявки
        # (ищем order_id среди всех orders_messages, если нет — значит не получал)
        found = False
        for msgs in orders_messages.values():
            if isinstance(msgs, list) and any(cid == accepted_driver_id for cid, _ in msgs):
                found = True
                break
        if found:
            await callback.answer("Заказ уже был принят другим водителем.", show_alert=True)
        else:
            await callback.answer("Вы не получили этот заказ.", show_alert=True)
        return
    driver_msg_ids = [cid for cid, _ in orders_messages.get(order_id, [])]
    if not is_driver_paid(accepted_driver_id):
        await callback.answer("Вы не оплатили подписку и не можете принимать заказы.", show_alert=True)
        return
    if accepted_driver_id not in driver_msg_ids:
        await callback.answer("Вы не получили этот заказ.", show_alert=True)
        return

    client_data = orders_messages.get(order_id + "_client")
    for chat_id, msg_id in orders_messages.get(order_id, []):
        try:
            await bot.delete_message(chat_id, msg_id)
        except Exception:
            pass
        if chat_id == accepted_driver_id:
            await bot.send_message(chat_id, "Вы взяли заказ!")
        else:
            await bot.send_message(chat_id, "Вы не успели взять заказ.")
    orders_messages.pop(order_id, None)
    orders_messages.pop(order_id + "_client", None)
    # Уведомляем клиента, что заказ принят
    if client_data:
        try:
            await bot.send_message(client_data['user_id'], "Вашу заявку взяли. Ожидайте!")
        except Exception as e:
            print(f"[ERROR] Не удалось отправить клиенту уведомление: {e}")
    await callback.answer("Вы взяли заказ!", show_alert=True)

async def main():
    from aiogram import Dispatcher
    dp = Dispatcher()
    dp.include_router(router)
    await dp.start_polling(bot)

def run_aiogram():
    print("[INFO] Запуск Telegram-бота...")
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    loop.run_until_complete(main())

def run_all():
    import threading
    import time
    init_db()
    t = threading.Thread(target=run_aiogram, daemon=True)
    t.start()
    # Запуск фоновой задачи для напоминаний
    loop = asyncio.get_event_loop()
    loop.create_task(notify_expiring_subscriptions())
    print("[INFO] Запуск FastAPI-сервера на порту 8081...")
    uvicorn.run("webhook_server:app", host="0.0.0.0", port=8081)

if __name__ == "__main__":
    run_all()
