from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
import asyncio
import aiohttp

import json

TOKEN = "8495647540:AAE6DnQdWFjG8cuug0-J9_8lfSojIVkSSho"
DRIVER_WEBHOOK_URL = "http://localhost:8081/new_order"

bot = Bot(token=TOKEN)
dp = Dispatcher()


import sqlite3
import logging
DB_PATH = "clients.db"

def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS clients (
            user_id INTEGER PRIMARY KEY,
            name TEXT,
            surname TEXT,
            phone TEXT
        )
    """)
    conn.commit()
    conn.close()

def add_client(user_id: int, name: str, surname: str, phone: str):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("INSERT OR IGNORE INTO clients (user_id, name, surname, phone) VALUES (?, ?, ?, ?)", (user_id, name, surname, phone))
    conn.commit()
    conn.close()


def is_client_registered_sync(user_id: int):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT 1 FROM clients WHERE user_id = ?", (user_id,))
    result = c.fetchone()
    conn.close()
    return result is not None

async def is_client_registered(user_id: int):
    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(None, is_client_registered_sync, user_id)

# ---


order_states = {}






@dp.message(Command("start"))
async def cmd_start(message: types.Message):
    from aiogram.types import KeyboardButton, ReplyKeyboardMarkup
    from aiogram.types import KeyboardButton, ReplyKeyboardMarkup, WebAppInfo
    webapp_url = "https://maps.googleapis.com/maps/api/staticmap?center=Dubai&zoom=15&size=600x400&key=AIzaSyBmT20Yaajiizm6dgOMGJ2eiWeaEbFtnpQ"
    keyboard = ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="Заказать такси")],
            [KeyboardButton(text="Открыть карту", web_app=WebAppInfo(url=webapp_url))]
        ],
        resize_keyboard=True
    )
    await message.answer("Для заказа такси используйте кнопки ниже:", reply_markup=keyboard)


@dp.message(F.text == "Заказать такси")
async def quick_order(message: types.Message):
    user_id = message.from_user.id
    order_states[user_id] = {"step": "name"}
    await message.answer("Введите ваше имя:")






# Шаг: получить имя
@dp.message(F.text, lambda msg: order_states.get(msg.from_user.id, {}).get("step") == "name")
async def reg_get_name(message: types.Message):
    user_id = message.from_user.id
    order_states[user_id]["name"] = message.text
    order_states[user_id]["step"] = "phone"
    await message.answer("Введите ваш номер телефона:")

# Шаг: получить телефон
@dp.message(F.text, lambda msg: order_states.get(msg.from_user.id, {}).get("step") == "phone")
async def reg_get_phone(message: types.Message):
    user_id = message.from_user.id
    order_states[user_id]["phone"] = message.text
    order_states[user_id]["step"] = "address"
    await message.answer("Где вы находитесь? Введите адрес:")


# Шаг: получить адрес
@dp.message(F.text, lambda msg: order_states.get(msg.from_user.id, {}).get("step") == "address")
async def reg_get_address(message: types.Message):
    user_id = message.from_user.id
    address = message.text
    state = order_states.get(user_id, {})
    name = state.get("name", "")
    phone = state.get("phone", "")
    add_client(user_id, name, "", phone)
    data = {
        "name": name,
        "surname": "",
        "phone": phone,
        "address": address,
        "user_id": user_id
    }
    await message.answer("Спасибо! Ваша заявка отправляется таксисту...")
    try:
        async with aiohttp.ClientSession() as session:
            await session.post(DRIVER_WEBHOOK_URL, json=data)
        await message.answer("Заявка отправлена! Ожидайте ответа от таксиста.")
    except Exception as e:
        await message.answer("Ошибка при отправке заявки таксисту. Попробуйте позже.")
    order_states[user_id] = {}

# --- Команда для администратора: список клиентов ---
@dp.message(Command("clients"))
async def list_clients(message: types.Message):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT name, surname, phone FROM clients")
    rows = c.fetchall()
    conn.close()
    if not rows:
        await message.answer("Нет зарегистрированных клиентов.")
        return
    text = "Список клиентов:\n"
    for row in rows:
        text += f"{row[0]} {row[1]}, {row[2]}\n"




@dp.message(F.web_app_data)
async def handle_webapp_data(message: types.Message):
    try:
        data = json.loads(message.web_app_data.data)
        data["user_id"] = message.from_user.id
        phone = getattr(message.from_user, 'phone_number', None) or data.get("phone", "")
        data["phone"] = phone
        if not await is_client_registered(message.from_user.id):
            name = data.get("name", "")
            surname = data.get("surname", "")
            add_client(message.from_user.id, name, surname, phone)
        await message.answer("Спасибо! Ваша заявка отправляется таксисту...")
        async with aiohttp.ClientSession() as session:
            await session.post(DRIVER_WEBHOOK_URL, json=data)
        await message.answer("Заявка отправлена! Ожидайте ответа от таксиста.")
    except Exception as e:
        await message.answer("Ошибка при отправке заявки таксисту. Попробуйте позже.")

async def main():
    init_db()
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
