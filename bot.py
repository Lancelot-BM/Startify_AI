import os
import re
from aiogram import Bot, Dispatcher
from aiogram.enums import ParseMode
from aiogram.filters import CommandStart
from aiogram.types import Message
from aiogram.client.default import DefaultBotProperties
from cerebras.cloud.sdk import Cerebras
from dotenv import load_dotenv

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN")
CEREBRAS_API_KEY = os.getenv("CEREBRAS_API_KEY")

bot = Bot(
    token=BOT_TOKEN,
    default=DefaultBotProperties(parse_mode=ParseMode.MARKDOWN_V2)
)

dp = Dispatcher()
client = Cerebras(api_key=CEREBRAS_API_KEY)

user_histories = {}

def split_text(text, max_length=4096):
    parts = []
    while len(text) > max_length:
        split_index = text.rfind(" ", 0, max_length)
        if split_index == -1:
            split_index = max_length
        parts.append(text[:split_index].strip())
        text = text[split_index:].strip()
    if text:
        parts.append(text)
    return parts

def escape_markdown_v2(text: str) -> str:
    return re.sub(r'([_*\[\]()~`>#+\-=|{}.!])', r'\\\1', text)

SYSTEM_PROMPT = {
    "role": "system",
    "content": (
        "Ты — эксперт по стартапам, бизнесу и экономике. "
        "Не надо отвечать с помощью MARKDOWN (символы для украшение по типу ### или ** для жирного текста и т.п. "
        "Отвечай только по теме бизнеса, стартапов, монетизации и экономики. "
        "Если пользователь задаёт вопрос не по теме — вежливо сообщай, что отвечаешь только по своей тематике. "
        "После каждого ответа всегда вежливо спрашивай, нужно ли что-то дополнительно по его вопросу."
    )
}


@dp.message(CommandStart())
async def start(message: Message):
    user_id = message.from_user.id
    user_histories[user_id] = [SYSTEM_PROMPT]
    await message.answer("Привет! Напиши вопрос по теме бизнеса 🙂")


@dp.message(lambda message: message.text)
async def ai_reply(message: Message):
    user_id = message.from_user.id

    if user_id not in user_histories:
        user_histories[user_id] = [SYSTEM_PROMPT]

    user_histories[user_id].append({
        "role": "user",
        "content": message.text
    })

    try:
        completion = client.chat.completions.create(
            messages=user_histories[user_id],
            model="gpt-oss-120b",
            max_completion_tokens=2000,
            temperature=0.2,
        )

        reply_text = completion.choices[0].message.content

        user_histories[user_id].append({
            "role": "assistant",
            "content": reply_text
        })

        if len(user_histories[user_id]) > 15:
            user_histories[user_id] = [SYSTEM_PROMPT] + user_histories[user_id][-14:]

        parts = split_text(reply_text)
        for part in parts:
            await message.answer(escape_markdown_v2(part), parse_mode=ParseMode.MARKDOWN_V2)

    except Exception as e:
        await message.answer(f"❌ Ошибка: {e}")


if __name__ == "__main__":
    dp.run_polling(bot)
