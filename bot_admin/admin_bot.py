import asyncio
import os
import sqlite3
from aiogram import Bot, types, Router, Dispatcher
from aiogram.filters import Command

# Конфиг
DB_PATH = r"C:\Users\Владелец\Новая папка (2)\BD\drivers.db"
TOKEN = "8419810933:AAFM00EcrdRPIGnKQuB9EMa8eNZ0MWxmWac"  
ADMIN_IDS = [1587515201] 

bot = Bot(token=TOKEN)
router = Router()

# --- Клавиатура ---
def admin_keyboard():
    from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="Список водителей", callback_data="list")],
            [InlineKeyboardButton(text="Добавить подписку", callback_data="add_id")],
            [InlineKeyboardButton(text="Забанить", callback_data="ban")],
            [InlineKeyboardButton(text="Разбанить", callback_data="unban")],
        ]
    )
    
@router.message(Command("clients"))
async def list_clients(message: types.Message):
    DB_CLIENTS = r"C:\Users\Владелец\Новая папка (2)\bot_passenger\src\clients.db"
    if not os.path.exists(DB_CLIENTS):
        conn = sqlite3.connect(DB_CLIENTS)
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
        await message.answer("База клиентов была создана, но пока нет клиентов.")
        return
    conn = sqlite3.connect(DB_CLIENTS)
    c = conn.cursor()
    c.execute("SELECT user_id, name, surname, phone FROM clients")
    rows = c.fetchall()
    conn.close()
    if not rows:
        await message.answer("Нет зарегистрированных клиентов.")
        return
    text = "Список клиентов:\n"
    for row in rows:
        text += f"ID: {row[0]}, {row[1]} {row[2]}, Тел: {row[3]}\n"
    await message.answer(text)

# --- Проверка доступа ---
async def admin_only(msg_or_callback):
    user = getattr(msg_or_callback, 'from_user', None)
    if user is None:
        user = getattr(getattr(msg_or_callback, 'message', None), 'from_user', None)
    if user is None or user.id not in ADMIN_IDS:
        if hasattr(msg_or_callback, 'answer'):
            await msg_or_callback.answer("Нет доступа.")
        elif hasattr(msg_or_callback, 'message') and hasattr(msg_or_callback.message, 'answer'):
            await msg_or_callback.message.answer("Нет доступа.")
        return False
    return True

# --- FSM состояния ---
add_id_state = {}
ban_state = {}
unban_state = {}

# --- Обработчики ---
@router.message(Command("start"))
async def cmd_start(message: types.Message):
    if not await admin_only(message):
        return
    await message.answer("Админ-панель. Выберите действие:", reply_markup=admin_keyboard())

@router.callback_query(lambda c: c.data == "list")
async def list_drivers_callback(callback: types.CallbackQuery):
    if not await admin_only(callback):
        await callback.answer()
        return
    if not os.path.exists(DB_PATH):
        await callback.message.answer("Файл базы данных не найден.", reply_markup=admin_keyboard())
        await callback.answer()
        return
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT chat_id, name, surname, phone, paid, subscription_until FROM drivers")
    rows = c.fetchall()
    conn.close()
    if not rows:
        await callback.message.answer("Водителей нет.", reply_markup=admin_keyboard())
        await callback.answer()
        return
    text = "Список водителей:\n"
    for row in rows:
        text += f"ID: {row[0]}, {row[1]} {row[2]}, Тел: {row[3]}, Оплачен: {row[4]}, До: {row[5]}\n"
    await callback.message.answer(text, reply_markup=admin_keyboard())
    await callback.answer()
    return

@router.callback_query(lambda c: c.data == "add_id")
async def add_id_callback(callback: types.CallbackQuery):
    if not await admin_only(callback):
        await callback.answer()
        return
    add_id_state[callback.from_user.id] = True
    ban_state.pop(callback.from_user.id, None)
    unban_state.pop(callback.from_user.id, None)
    await callback.message.answer("Введи chat_id водителя для подписки на 1 месяц:")
    await callback.answer()
    return

@router.callback_query(lambda c: c.data == "ban")
async def ban_driver_callback(callback: types.CallbackQuery):
    if not await admin_only(callback):
        await callback.answer()
        return
    ban_state[callback.from_user.id] = True
    add_id_state.pop(callback.from_user.id, None)
    unban_state.pop(callback.from_user.id, None)
    await callback.message.answer("Введи chat_id водителя для бана:")
    await callback.answer()
    return

@router.callback_query(lambda c: c.data == "unban")
async def unban_driver_callback(callback: types.CallbackQuery):
    if not await admin_only(callback):
        await callback.answer()
        return
    unban_state[callback.from_user.id] = True
    add_id_state.pop(callback.from_user.id, None)
    ban_state.pop(callback.from_user.id, None)
    await callback.message.answer("Введи chat_id водителя для разбана:")
    await callback.answer()
    return

@router.message()
async def universal_fsm_handler(message: types.Message):
    user_id = message.from_user.id
    print(f"universal_fsm_handler: user_id={user_id}, add_id={add_id_state.get(user_id)}, ban={ban_state.get(user_id)}, unban={unban_state.get(user_id)}")
    if add_id_state.get(user_id):
        print("FSM: add_id_state active")
        await handle_add_id(message, user_id)
        return
    if ban_state.get(user_id):
        print("FSM: ban_state active")
        await handle_ban(message, user_id)
        return
    if unban_state.get(user_id):
        print("FSM: unban_state active")
        await handle_unban(message, user_id)
        return
    print("FSM: no state active")
    return

# --- FSM Handlers ---
async def handle_add_id(message, user_id):
    if not message.text.isdigit():
        await message.answer("chat_id должен быть числом. Попробуй ещё раз:")
        return
    chat_id = int(message.text)
    if not os.path.exists(DB_PATH):
        await message.answer("Файл базы данных не найден. Проверь путь к базе!", reply_markup=admin_keyboard())
        add_id_state[user_id] = False
        return
    import datetime
    until = (datetime.datetime.utcnow() + datetime.timedelta(days=30)).strftime("%Y-%m-%d")
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT paid FROM drivers WHERE chat_id = ?", (chat_id,))
    row = c.fetchone()
    if not row:
        await message.answer(f"Водитель с chat_id {chat_id} не найден в базе. Сначала водитель должен зарегистрироваться!", reply_markup=admin_keyboard())
        conn.close()
        add_id_state[user_id] = False
        return
    c.execute("UPDATE drivers SET paid = 1, subscription_until = ? WHERE chat_id = ?", (until, chat_id))
    conn.commit()
    conn.close()
    await message.answer(f"Подписка активирована для chat_id {chat_id} до {until}", reply_markup=admin_keyboard())
    try:
        if row[0] == 0:
            await bot.send_message(chat_id, f"Ваша подписка активирована администратором до {until}. Теперь вы получаете заказы.")
    except Exception:
        pass
    add_id_state[user_id] = False

async def handle_ban(message, user_id):
    if not message.text.isdigit():
        await message.answer("chat_id должен быть числом. Попробуй ещё раз:")
        return
    chat_id = int(message.text)
    if not os.path.exists(DB_PATH):
        await message.answer("Файл базы данных не найден. Проверь путь к базе!", reply_markup=admin_keyboard())
        ban_state[user_id] = False
        return
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT paid FROM drivers WHERE chat_id = ?", (chat_id,))
    row = c.fetchone()
    if not row:
        await message.answer(f"Водитель с chat_id {chat_id} не найден в базе.", reply_markup=admin_keyboard())
        conn.close()
        ban_state[user_id] = False
        return
    c.execute("UPDATE drivers SET paid = 0 WHERE chat_id = ?", (chat_id,))
    conn.commit()
    conn.close()
    await message.answer(f"Водитель {chat_id} заблокирован (подписка отключена)", reply_markup=admin_keyboard())
    ban_state[user_id] = False

async def handle_unban(message, user_id):
    if not message.text.isdigit():
        await message.answer("chat_id должен быть числом. Попробуй ещё раз:")
        return
    chat_id = int(message.text)
    if not os.path.exists(DB_PATH):
        await message.answer("Файл базы данных не найден. Проверь путь к базе!", reply_markup=admin_keyboard())
        unban_state[user_id] = False
        return
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("SELECT 1 FROM drivers WHERE chat_id = ?", (chat_id,))
    if not c.fetchone():
        await message.answer(f"Водитель с chat_id {chat_id} не найден в базе.", reply_markup=admin_keyboard())
        conn.close()
        unban_state[user_id] = False
        return
    c.execute("UPDATE drivers SET paid = 1 WHERE chat_id = ?", (chat_id,))
    conn.commit()
    conn.close()
    await message.answer(f"Водитель {chat_id} разблокирован (подписка включена)", reply_markup=admin_keyboard())
    unban_state[user_id] = False

# --- Main ---
async def main():
    dp = Dispatcher()
    dp.include_router(router)
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
