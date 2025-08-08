
# --- Глобальные переменные для рассылки заказа ---
orders_data = {}  # order_id: {"client_id": int, "messages": {chat_id: message_id}, "taken_by": int or None}

# --- Рассылка заказа всем активным водителям с сохранением id сообщения ---
import hashlib
async def send_order_to_all_drivers(order_text, client_id=None, address=None):
    global orders_data
    # order_id уникальный для каждой заявки
    order_id = f"{client_id}_{hashlib.md5(str(address).encode()).hexdigest()}"
    orders_data[order_id] = {"client_id": client_id, "messages": {}, "taken_by": None}
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT chat_id FROM drivers WHERE paid = 1")
    chat_ids = [row[0] for row in c.fetchall()]
    conn.close()
    from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
    keyboard = InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text="Принять заказ", callback_data=f"accept_order:{order_id}")]]
    )
    for chat_id in chat_ids:
        msg = await bot.send_message(chat_id, order_text, reply_markup=keyboard)
        orders_data[order_id]["messages"][chat_id] = msg.message_id
    return order_id
# Основной файл Telegram-бота для таксиста на aiogram3
from aiogram import Bot, Dispatcher, types
from aiogram.filters import Command
import asyncio

TOKEN = "8425691670:AAGIKMrJ97YHT4aXxESTISzYQFbST0nImDQ"

bot = Bot(token=TOKEN)
dp = Dispatcher()




import sqlite3
DB_PATH = r"C:\Users\Владелец\Новая папка (2)\BD\drivers.db"

# Универсальная функция: отправлять сообщения только активным водителям
async def send_if_paid(chat_id, text, **kwargs):
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT paid FROM drivers WHERE chat_id = ?", (chat_id,))
    row = c.fetchone()
    conn.close()
    if row and row[0] == 1:
        await bot.send_message(chat_id, text, **kwargs)

# --- Регистрация водителя ---
@dp.message(Command("register"))
async def register_driver(message: types.Message):
    chat_id = message.from_user.id
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("CREATE TABLE IF NOT EXISTS drivers (chat_id INTEGER PRIMARY KEY, name TEXT, surname TEXT, phone TEXT, paid INTEGER DEFAULT 0, subscription_until TEXT)")
    c.execute("SELECT 1 FROM drivers WHERE chat_id = ?", (chat_id,))
    if c.fetchone():
        await message.answer("Вы уже зарегистрированы как водитель.")
        conn.close()
        return
    c.execute("INSERT INTO drivers (chat_id, paid) VALUES (?, 0)", (chat_id,))
    conn.commit()
    conn.close()
    await message.answer("Вы успешно зарегистрированы как водитель! Ожидайте активации подписки от администратора.")
    await message.answer(
        "Если вы хотите пользоваться ботом, скиньте 50 USDT через Binance на этот адрес: TLp9ywDJgvvbnUNTAytGBYdrZQe1BYZCox и не забудьте оставить ваш чат айди (Telegram ID) в комментарии к переводу."
    )



@dp.message(Command("start"))
async def cmd_start(message: types.Message):
    from aiogram.types import KeyboardButton, ReplyKeyboardMarkup
    chat_id = message.from_user.id
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT paid FROM drivers WHERE chat_id = ?", (chat_id,))
    row = c.fetchone()
    conn.close()
    if not row:
        await message.answer("❌ Вы не зарегистрированы как водитель. Напишите /register для регистрации.")
        return
    elif row[0] != 1:
        await message.answer("❌ Ваша подписка не активна. Оплатите подписку, чтобы принимать заказы.")
    else:
        await message.answer("✅ Ваша подписка активна. Вы можете принимать заказы.")
    keyboard = ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="Открыть карту")]],
        resize_keyboard=True
    )
    await message.answer("Для работы используйте кнопку ниже:", reply_markup=keyboard)

@dp.callback_query(lambda c: c.data and c.data.startswith("accept_order:"))
async def accept_order_callback(callback: types.CallbackQuery):
    chat_id = callback.from_user.id
    data = callback.data.split(":", 1)
    if len(data) != 2:
        await callback.answer("Ошибка данных заказа.", show_alert=True)
        return
    order_id = data[1]
    global orders_data
    order = orders_data.get(order_id)
    if not order:
        await callback.answer("Заказ уже был принят или не найден.", show_alert=True)
        return
    # Проверка подписки
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT paid FROM drivers WHERE chat_id = ?", (chat_id,))
    row = c.fetchone()
    conn.close()
    if not row or row[0] != 1:
        await callback.answer("Сначала оплатите подписку!", show_alert=True)
        return
    # Если заказ уже взят
    if order["taken_by"] is not None:
        await callback.answer("Заказ уже был взят другим водителем.", show_alert=True)
        # Удаляем сообщение у этого водителя
        msg_id = order["messages"].get(chat_id)
        if msg_id:
            try:
                await bot.delete_message(chat_id, msg_id)
            except Exception:
                pass
        return
    order["taken_by"] = chat_id
    for other_id, msg_id in list(order["messages"].items()):
        try:
            await bot.delete_message(other_id, msg_id)
        except Exception:
            pass
        if other_id != chat_id:
            try:
                await bot.send_message(other_id, "Заказ уже был взят другим водителем.")
            except Exception:
                pass
    client_id = order.get("client_id")
    if client_id:
        try:
            await bot.send_message(client_id, "Ваша заявка была принята, ждите.")
        except Exception:
            pass
    orders_data.pop(order_id, None)
    await callback.answer("Вы приняли заказ!", show_alert=True)

async def main():
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
