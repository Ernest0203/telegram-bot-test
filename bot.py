import asyncio
import random
from datetime import datetime, timedelta
from aiogram import Bot, Dispatcher, types, Router, F
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import StatesGroup, State
from aiogram.fsm.storage.memory import MemoryStorage
from sqlalchemy import select, update
from sqlalchemy.orm.attributes import flag_modified
# from admin_panel import admin_panel_func

from config import BOT_TOKEN
from db import AsyncSessionLocal, init_db
from models import User
import os


ADMINS = [int(x) for x in os.getenv("ADMINS", "").split(",") if x]

# --------------------------
# Контент уроків
# --------------------------
LESSONS = [
    {
        "id": 1,
        "title": "Вступ до продажів",
        "content": "📘 *Вступ до продажів*\n\nПродажі — це мистецтво та наука одночасно. "
                   "Сьогодні розглянемо базові принципи: підготовка, слухання клієнта, робота з запереченнями.",
        "quiz": {
            "question": "Що є головним у продажах?",
            "options": ["Вміння слухати", "Вміння кричати", "Багато реклами", "Випадковість"],
            "answer": 0
        }
    },
    {
        "id": 2,
        "title": "Комунікація з клієнтом",
        "content": "📘 *Комунікація з клієнтом*\n\nНавчимося ставити відкриті питання, "
                   "відпрацьовувати заперечення і фіксувати потреби клієнта.",
        "quiz": {
            "question": "Що допомагає краще зрозуміти клієнта?",
            "options": ["Активне слухання", "Ігнорування", "Тиск", "Повторення слів без уваги"],
            "answer": 0
        }
    }
]

# --------------------------
# Ініціалізація бота
# --------------------------
bot = Bot(token=BOT_TOKEN)
storage = MemoryStorage()
dp = Dispatcher(storage=storage)

# --------------------------
# Стани FSM
# --------------------------
class Onboarding(StatesGroup):
    waiting_for_first_name = State()
    waiting_for_last_name = State()
    waiting_for_age = State()
    waiting_for_city = State()
    waiting_for_source = State()


class LessonStates(StatesGroup):
    waiting_for_quiz_start = State()
    waiting_for_quiz = State()


# --------------------------
# Утиліти
# --------------------------
async def update_user_activity(user_id: int):
    async with AsyncSessionLocal() as session:
        await session.execute(
            update(User).where(User.tg_id == user_id).values(last_active=datetime.utcnow())
        )
        await session.commit()


def build_main_menu_kb(user_id: int = None):
    keyboard = [
        [types.KeyboardButton(text="🎯 Почати навчання")],
        [types.KeyboardButton(text="📚 Уроки курсу"), types.KeyboardButton(text="📊 Мій прогрес")],
        [types.KeyboardButton(text="💬 Підтримка")]
    ]
    if user_id in ADMINS:
        keyboard.append([types.KeyboardButton(text="⚙️ Адмін-панель")])

    return types.ReplyKeyboardMarkup(
        keyboard=keyboard,
        resize_keyboard=True
    )


async def get_user_by_tg_id(tg_id: int):
    async with AsyncSessionLocal() as session:
        result = await session.execute(select(User).where(User.tg_id == tg_id))
        return result.scalars().first()


async def get_next_lesson(user: User):
    progress = user.progress or {}
    return next((l for l in LESSONS if str(l["id"]) not in progress), None)

# --------------------------
# Нагадування неактивним
# --------------------------
async def remind_inactive_users():
    phrases = [
        "Твій результат залежить від твоїх дій 💪",
        "Повернись до навчання — час іде ⏳",
        "Маленькі кроки щодня ведуть до великих результатів 🚀",
    ]
    while True:
        async with AsyncSessionLocal() as session:
            result = await session.execute(select(User))
            users = result.scalars().all()
            for user in users:
                if user.last_active and datetime.utcnow() - user.last_active > timedelta(hours=48):
                    phrase = random.choice(phrases)
                    try:
                        await bot.send_message(user.tg_id, phrase)
                    except Exception:
                        pass
        await asyncio.sleep(10)


# --------------------------
# Реєстрація /start
# --------------------------
@dp.message(Command(commands=["start"]))
async def cmd_start(message: types.Message, state: FSMContext):
    user = await get_user_by_tg_id(message.from_user.id)
    if user:
        await message.answer("👋 Ви вже зареєстровані! Щоб відкрити меню — натисніть /menu")
        return

    await message.answer(
        "Ласкаво просимо до *SalesAcademy Bot!* 🎓\n\nМи проведемо коротку реєстрацію.\nНапишіть своє ім'я:",
        parse_mode="Markdown"
    )
    await state.set_state(Onboarding.waiting_for_first_name)
    await update_user_activity(message.from_user.id)


@dp.message(Onboarding.waiting_for_first_name)
async def first_name_handler(message: types.Message, state: FSMContext):
    await state.update_data(first_name=message.text.strip())
    await message.answer("Тепер введіть прізвище:")
    await state.set_state(Onboarding.waiting_for_last_name)


@dp.message(Onboarding.waiting_for_last_name)
async def last_name_handler(message: types.Message, state: FSMContext):
    await state.update_data(last_name=message.text.strip())
    await message.answer("Скільки вам років? (цифрами)")
    await state.set_state(Onboarding.waiting_for_age)


@dp.message(Onboarding.waiting_for_age)
async def age_handler(message: types.Message, state: FSMContext):
    if not message.text.isdigit():
        await message.answer("Будь ласка, введіть вік цифрами.")
        return
    await state.update_data(age=int(message.text.strip()))
    await message.answer("З якого ви міста?")
    await state.set_state(Onboarding.waiting_for_city)


@dp.message(Onboarding.waiting_for_city)
async def city_handler(message: types.Message, state: FSMContext):
    await state.update_data(city=message.text.strip())
    kb = types.ReplyKeyboardMarkup(
        keyboard=[
            [types.KeyboardButton(text="Рекомендація"), types.KeyboardButton(text="Привів друга")],
            [types.KeyboardButton(text="Реклама/оголошення")]
        ],
        resize_keyboard=True,
        one_time_keyboard=True
    )
    await message.answer("Як ви дізналися про SalesAcademy?", reply_markup=kb)
    await state.set_state(Onboarding.waiting_for_source)


@dp.message(Onboarding.waiting_for_source)
async def source_handler(message: types.Message, state: FSMContext):
    data = await state.get_data()
    text = message.text.strip()

    if text == "Привів друга":
        await state.update_data(source="Привів друга", referrer_pending=True)
        await message.answer("Введіть ім'я та прізвище друга, який вас запросив:")
        return

    if data.get("referrer_pending"):
        await state.update_data(referrer_name=text)
        await state.update_data(source="Привів друга")
        await state.update_data(referrer_pending=None)
    else:
        await state.update_data(source=text)

    data = await state.get_data()
    async with AsyncSessionLocal() as session:
        user = User(
            tg_id=message.from_user.id,
            first_name=data.get("first_name"),
            last_name=data.get("last_name"),
            age=data.get("age"),
            city=data.get("city"),
            source=data.get("source"),
            progress={}
        )
        session.add(user)
        await session.commit()

    await message.answer("✅ Реєстрацію завершено! Щоб відкрити меню — /menu", reply_markup=types.ReplyKeyboardRemove())
    await state.clear()
    await update_user_activity(message.from_user.id)


# --------------------------
# Меню
# --------------------------
@dp.message(Command(commands=["menu"]))
async def menu_handler(message: types.Message, state: FSMContext):
    user = await get_user_by_tg_id(message.from_user.id)
    if not user:
        await message.answer("⚠️ Щоб користуватися меню — спочатку пройдіть реєстрацію: /start")
        return
    await state.clear()  # Сбрасываем текущее состояние
    await message.answer("📋 Головне меню:", reply_markup=build_main_menu_kb(message.from_user.id))
    await update_user_activity(message.from_user.id)


# --------------------------
# Почати навчання
# --------------------------
@dp.message(lambda m: m.text == "🎯 Почати навчання")
async def start_lesson(message: types.Message, state: FSMContext):
    user = await get_user_by_tg_id(message.from_user.id)
    if not user:
        await message.answer("⚠️ Спочатку реєстрація: /start")
        return

    next_lesson = await get_next_lesson(user)
    if not next_lesson:
        await message.answer("🎉 Ви пройшли всі уроки! Вітаю.")
        return

    await state.update_data(current_lesson_id=next_lesson["id"])
    await state.set_state(LessonStates.waiting_for_quiz_start)
    await message.answer(next_lesson["content"], parse_mode="Markdown")

    kb = types.ReplyKeyboardMarkup(
        keyboard=[[types.KeyboardButton(text="Пройти тест")],
                  [types.KeyboardButton(text="🏠 Меню")]],
        resize_keyboard=True,
        one_time_keyboard=True
    )
    await message.answer("Натисніть кнопку нижче, щоб пройти тест:", reply_markup=kb)
    await update_user_activity(message.from_user.id)


# --------------------------
# Пройти тест
# --------------------------
@dp.message(LessonStates.waiting_for_quiz_start)
async def start_quiz(message: types.Message, state: FSMContext):
    if message.text == "🏠 Меню":
        await menu_handler(message, state)
        return

    if message.text != "Пройти тест":
        return

    data = await state.get_data()
    lesson_id = data.get("current_lesson_id")
    lesson = next((l for l in LESSONS if l["id"] == lesson_id), None)
    if not lesson:
        await message.answer("Сталася помилка. Спробуйте ще раз.")
        await state.clear()
        return

    kb = types.ReplyKeyboardMarkup(
        keyboard=[[types.KeyboardButton(text=opt)] for opt in lesson["quiz"]["options"]] +
                 [[types.KeyboardButton(text="🏠 Меню")]],
        resize_keyboard=True,
        one_time_keyboard=True
    )
    await state.set_state(LessonStates.waiting_for_quiz)
    await message.answer(lesson["quiz"]["question"], reply_markup=kb)
    await update_user_activity(message.from_user.id)


@dp.message(LessonStates.waiting_for_quiz)
async def handle_quiz(message: types.Message, state: FSMContext):
    if message.text == "🏠 Меню":
        await state.clear()  # Сбрасываем состояние урока
        await menu_handler(message, state)
        return

    data = await state.get_data()
    lesson_id = data.get("current_lesson_id")
    lesson = next((l for l in LESSONS if l["id"] == lesson_id), None)
    if not lesson:
        await message.answer("Сталася помилка. Спробуйте ще раз.")
        await state.clear()
        return

    if message.text not in lesson["quiz"]["options"]:
        await message.answer("Будь ласка, оберіть один із варіантів нижче.")
        return

    selected = lesson["quiz"]["options"].index(message.text)
    correct = lesson["quiz"]["answer"]

    await update_user_activity(message.from_user.id)

    async with AsyncSessionLocal() as session:
        user = (await session.execute(select(User).where(User.tg_id == message.from_user.id))).scalars().first()
        progress = user.progress or {}

        if selected == correct:
            # Сохраняем прогресс только при правильном ответе
            progress[str(lesson_id)] = {"completed": True, "score": 1}
            user.progress = progress
            flag_modified(user, "progress")
            session.add(user)
            await session.commit()  # сохраняем прогресс

            if len(progress) == len(LESSONS):
                # Последний урок пройден, прогресс УЖЕ сохранен
                await state.clear()
                await message.answer("🎉 Ви пройшли всі уроки! Вітаємо!", reply_markup=build_main_menu_kb(message.from_user.id))
                return # <-- Завершаем функцию здесь!

            next_lesson = await get_next_lesson(user)

            if next_lesson:
                await state.update_data(current_lesson_id=next_lesson["id"])
                await state.set_state(LessonStates.waiting_for_quiz_start)
                await message.answer(
                    f"✅ Правильно!\n\n📘 *Наступний урок:* *{next_lesson['title']}*\n\n"
                    f"{next_lesson['content']}",
                    parse_mode="Markdown",
                    reply_markup=types.ReplyKeyboardRemove()
                )
                kb = types.ReplyKeyboardMarkup(
                    keyboard=[[types.KeyboardButton(text="Пройти тест")],
                              [types.KeyboardButton(text="🏠 Меню")]],
                    resize_keyboard=True,
                    one_time_keyboard=True
                )
                await message.answer("Натисніть кнопку нижче, щоб пройти тест:", reply_markup=kb)
            else:
                # Последний урок пройден, прогресс уже сохранен, выводим меню
                await state.clear()
                await message.answer("🎉 Ви пройшли всі уроки! Вітаємо!", reply_markup=build_main_menu_kb(message.from_user.id))
        else:
            # Неправильный ответ, оставляем текущий урок
            await state.set_state(LessonStates.waiting_for_quiz_start)
            await message.answer(
                "❌ Неправильно. Перегляньте матеріал ще раз і натисніть 'Пройти тест' знову.",
                reply_markup=types.ReplyKeyboardRemove()
            )
            kb = types.ReplyKeyboardMarkup(
                keyboard=[[types.KeyboardButton(text="Пройти тест")],
                          [types.KeyboardButton(text="🏠 Меню")]],
                resize_keyboard=True,
                one_time_keyboard=True
            )
            await message.answer("Натисніть кнопку нижче, щоб пройти тест:", reply_markup=kb)

# --------------------------
# Інші кнопки
# --------------------------

@dp.message()
async def main_menu_router(message: types.Message, state: FSMContext):
    user = await get_user_by_tg_id(message.from_user.id)
    if not user:
        await message.answer("⚠️ Ви не зареєстровані. Пройдіть реєстрацію: /start")
        return

    text = message.text
    await update_user_activity(message.from_user.id)

    # Главное меню
    if text == "🏠 Меню":
        # Формируем клавиатуру с учётом админа
        keyboard = [
            [types.KeyboardButton(text="📚 Уроки курсу")],
            [types.KeyboardButton(text="📊 Мій прогрес")],
            [types.KeyboardButton(text="💬 Підтримка")],
            [types.KeyboardButton(text="🎯 Почати навчання")]
        ]
        if message.from_user.id in ADMINS:
            keyboard.append([types.KeyboardButton(text="⚙️ Адмін-панель")])
        kb = types.ReplyKeyboardMarkup(keyboard=keyboard, resize_keyboard=True)
        await message.answer("Головне меню:", reply_markup=kb)
        return

    if text == "🏠 Меню":
        await message.answer("📋 Головне меню:", reply_markup=build_main_menu_kb(message.from_user.id))
        return

    # Обработка пользовательских команд
    if text == "📚 Уроки курсу":
        progress = user.progress or {}
        lines = []
        for lesson in LESSONS:
            status = "✅" if str(lesson["id"]) in progress else "🔒"
            lines.append(f"{status} {lesson['id']}. {lesson['title']}")
        await message.answer("Список уроків:\n\n" + "\n".join(lines))
    elif text == "📊 Мій прогрес":
        progress = user.progress or {}
        completed = [lid for lid in progress.keys()]
        await message.answer(f"Ви пройшли уроків: {len(completed)}")
    elif text == "💬 Підтримка":
        await message.answer("Напишіть у підтримку: @sales_support")
    elif text == "🎯 Почати навчання":
        await start_lesson(message, state)
    elif text == "⚙️ Адмін-панель":
        # await admin_panel_func(message)
        await message.answer("Админка")
        return
    else:
        # Всё остальное, включая админку, передаем зарегистрированным роутерам
        pass


# --------------------------
# Запуск
# --------------------------
async def main():
    await init_db()
    print("✅ SalesAcademy Bot запущено...")

    # створюємо фонову задачу
    asyncio.create_task(remind_inactive_users())

    # запускаємо бот
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())