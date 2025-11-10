from aiogram import types, Dispatcher
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import StatesGroup, State
from sqlalchemy.future import select
from aiogram.fsm.storage.memory import MemoryStorage
from datetime import datetime
from models import User
from lesson_model import Lesson
from lessons_database import AsyncSessionLocal as UserSession
import os
from dotenv import load_dotenv
load_dotenv()
from bot import dp  # импорт твоего Dispatcher из main-файла
# storage = MemoryStorage()
# dp = Dispatcher(storage=storage)

# --- Настройки ---
ADMINS = [int(x) for x in os.getenv("ADMINS", "").split(",") if x]

def is_admin(user_id: int) -> bool:
    return user_id in ADMINS


# --- FSM состояния ---
class LessonStates(StatesGroup):
    waiting_for_title = State()
    waiting_for_content = State()
    waiting_for_quiz_question = State()
    waiting_for_quiz_options = State()
    waiting_for_quiz_answer = State()
    waiting_for_edit_id = State()
    waiting_for_delete_id = State()
    waiting_for_broadcast_text = State()


# --- Вход в админ-панель ---
# @dp.message(lambda m: m.text == "⚙️ Адмін-панель")
async def admin_panel_func(message: types.Message):
    if not is_admin(message.from_user.id):
        await message.answer("⛔ У вас немає доступу до цієї функції.")
        return

    kb = types.ReplyKeyboardMarkup(
        keyboard=[
            [types.KeyboardButton(text="👥 Користувачі"), types.KeyboardButton(text="📚 Уроки")],
            [types.KeyboardButton(text="📨 Розсилка"), types.KeyboardButton(text="🏠 Меню")],
        ],
        resize_keyboard=True,
    )
    await message.answer("🔧 Адмін-панель. Оберіть розділ:", reply_markup=kb)


# --- Перегляд користувачів ---
@dp.message(lambda m: m.text == "👥 Користувачі")
async def show_users(message: types.Message):
    if not is_admin(message.from_user.id):
        await message.answer("⛔ Доступ заборонений.")
        return

    async with UserSession() as session:
        users = (await session.execute(select(User))).scalars().all()

    if not users:
        await message.answer("Немає користувачів у базі.")
        return

    report = []
    for u in users:
        progress_count = len(u.progress or {})
        report.append(
            f"👤 {u.first_name or ''} (@{u.username or '—'})\n"
            f"🆔 {u.tg_id}\n"
            f"📘 Пройдено уроків: {progress_count}\n"
            f"Остання активність: {u.last_active.strftime('%Y-%m-%d %H:%M') if u.last_active else '—'}"
        )

    await message.answer("\n\n".join(report)[:4000])


# --- Меню уроків ---
@dp.message(lambda m: m.text == "📚 Уроки")
async def lessons_menu(message: types.Message):
    if not is_admin(message.from_user.id):
        await message.answer("⛔ Доступ заборонений.")
        return

    kb = types.ReplyKeyboardMarkup(
        keyboard=[
            [types.KeyboardButton(text="📋 Переглянути уроки")],
            [types.KeyboardButton(text="➕ Додати урок"), types.KeyboardButton(text="✏️ Редагувати урок")],
            [types.KeyboardButton(text="❌ Видалити урок")],
            [types.KeyboardButton(text="🏠 Меню")],
        ],
        resize_keyboard=True,
    )
    await message.answer("📘 Керування уроками:", reply_markup=kb)


# --- Перегляд уроків ---
@dp.message(lambda m: m.text == "📋 Переглянути уроки")
async def view_lessons(message: types.Message):
    if not is_admin(message.from_user.id):
        await message.answer("⛔ Доступ заборонений.")
        return

    async with AsyncSessionLocal() as session:
        lessons = (await session.execute(select(Lesson))).scalars().all()

    if not lessons:
        await message.answer("❌ У базі немає уроків.")
        return

    text = "\n\n".join([f"📘 ID: {l.id}\n{l.title}" for l in lessons])
    await message.answer(text[:4000])


# --- Додавання уроку ---
@dp.message(lambda m: m.text == "➕ Додати урок")
async def add_lesson_start(message: types.Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        await message.answer("⛔ Доступ заборонений.")
        return

    await state.set_state(LessonStates.waiting_for_title)
    await message.answer("Введіть назву уроку:")


# --- FSM: отримання назви уроку ---
@dp.message(LessonStates.waiting_for_title)
async def add_lesson_title(message: types.Message, state: FSMContext):
    title = message.text.strip()
    await state.update_data(title=title)
    await state.set_state(LessonStates.waiting_for_content)
    await message.answer("Введіть контент уроку:")


# --- FSM: отримання контенту ---
@dp.message(LessonStates.waiting_for_content)
async def add_lesson_content(message: types.Message, state: FSMContext):
    content = message.text.strip()
    data = await state.get_data()

    async with AsyncSessionLocal() as session:
        lesson = Lesson(title=data["title"], content=content, created_at=datetime.now())
        session.add(lesson)
        await session.commit()

    await state.clear()
    await message.answer("✅ Урок успішно додано!")


# --- Повернення в меню ---
@dp.message(lambda m: m.text == "🏠 Меню")
async def back_to_main_menu(message: types.Message):
    from main import build_main_menu_kb  # импорт функции для меню

    kb = build_main_menu_kb()

    # добавляем админ кнопку, если нужно
    if is_admin(message.from_user.id):
        kb.keyboard.append([types.KeyboardButton(text="⚙️ Адмін-панель")])

    await message.answer("🏠 Повернення в головне меню:", reply_markup=kb)
