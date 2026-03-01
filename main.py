import os
import logging
from datetime import datetime
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes
import aiohttp
from apscheduler.schedulers.asyncio import AsyncIOScheduler
import pytz

# Настройка логирования
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# Константы
TELEGRAM_TOKEN = os.getenv('TELEGRAM_TOKEN')
CHAT_ID = int(os.getenv('CHAT_ID', '0'))
YANDEX_WEATHER_URL = "https://api.weather.yandex.ru/v2/forecast"
YANDEX_API_KEY = os.getenv('YANDEX_API_KEY')

# Координаты Краснодара
KRASNODAR_LAT = 45.0355
KRASNODAR_LON = 38.9746

class WeatherAgent:
    """ИИ агент для получения прогноза погоды из Яндекса"""
    
    def __init__(self):
        self.session = None
    
    async def get_weather(self):
        """Получить прогноз погоды из Яндекс.Погоды"""
        try:
            headers = {
                'X-Yandex-Weather-Key': YANDEX_API_KEY
            }
            
            params = {
                'lat': KRASNODAR_LAT,
                'lon': KRASNODAR_LON,
                'hours': 'false',
                'extra': 'true'
            }
            
            async with aiohttp.ClientSession() as session:
                async with session.get(
                    YANDEX_WEATHER_URL,
                    headers=headers,
                    params=params
                ) as response:
                    if response.status == 200:
                        return await response.json()
                    else:
                        logger.error(f"Ошибка API Яндекса: {response.status}")
                        return None
        except Exception as e:
            logger.error(f"Ошибка при получении погоды: {e}")
            return None
    
    def format_weather_message(self, data):
        """Форматировать данные погоды в красивое сообщение"""
        if not data or 'forecasts' not in data:
            return "❌ Не удалось получить прогноз погоды"
        
        try:
            current = data['fact']
            forecast = data['forecasts'][0]
            
            message = f"""
🌤️ <b>Прогноз погоды для Краснодара</b>
📅 {datetime.now().strftime('%d.%m.%Y %H:%M')}

<b>Текущие условия:</b>
🌡️ Температура: {current['temp']}°C
💨 Ветер: {current['wind_speed']} м/с
💧 Влажность: {current['humidity']}%
🔽 Давление: {current['pressure_mm']} мм рт. ст.
☁️ Облачность: {current['cloudness']}%

<b>Прогноз на сегодня:</b>
🌡️ Макс: {forecast['parts']['day']['temp_max']}°C | Мин: {forecast['parts']['night']['temp_min']}°C
💨 Ветер (день): {forecast['parts']['day']['wind_speed']} м/с
💨 Ветер (ночь): {forecast['parts']['night']['wind_speed']} м/с
💧 Влажность (день): {forecast['parts']['day']['humidity']}%
💧 Влажность (ночь): {forecast['parts']['night']['humidity']}%
☀️ УФ индекс: {forecast['parts']['day']['uv_index']}

Условия: {current['condition']}
            """
            return message
        except KeyError as e:
            logger.error(f"Ошибка парсинга данных: {e}")
            return "❌ Ошибка при обработке данных погоды"
    
    async def send_weather(self, application):
        """Отправить прогноз погоды в чат"""
        weather_data = await self.get_weather()
        message = self.format_weather_message(weather_data)
        
        try:
            await application.bot.send_message(
                chat_id=CHAT_ID,
                text=message,
                parse_mode='HTML'
            )
            logger.info("Прогноз отправлен успешно")
        except Exception as e:
            logger.error(f"Ошибка при отправке сообщения: {e}")

# Глобальный экземпляр агента
weather_agent = WeatherAgent()

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Команда /start"""
    await update.message.reply_text(
        "👋 Привет! Я бот с прогнозом погоды для Краснодара.\n\n"
        "Доступные команды:\n"
        "/weather - получить текущий прогноз\n"
        "/help - справка"
    )

async def weather_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Команда /weather"""
    await update.message.reply_text("⏳ Загружаю прогноз...")
    weather_data = await weather_agent.get_weather()
    message = weather_agent.format_weather_message(weather_data)
    await update.message.reply_text(message, parse_mode='HTML')

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Команда /help"""
    help_text = """
🤖 <b>Помощь</b>

Я отправляю актуальный прогноз погоды для Краснодара.

<b>Команды:</b>
/start - начало
/weather - получить прогноз
/help - эта справка

<b>Автоматические сообщения:</b>
Прогноз отправляется автоматически каждый день в 8:00 (МСК)

<b>Данные включают:</b>
• Текущую температуру и условия
• Прогноз на день и ночь
• Скорость ветра
• Влажность воздуха
• Давление
• УФ индекс
    """
    await update.message.reply_text(help_text, parse_mode='HTML')

async def schedule_daily_weather(application):
    """Планировщик для ежедневной отправки прогноза"""
    scheduler = AsyncIOScheduler(timezone=pytz.timezone('Europe/Moscow'))
    scheduler.add_job(
        weather_agent.send_weather,
        'cron',
        hour=8,
        minute=0,
        args=[application]
    )
    scheduler.start()
    logger.info("Планировщик запущен. Прогноз будет отправляться в 8:00")

async def main():
    """Главная функция"""
    # Создание приложения
    application = Application.builder().token(TELEGRAM_TOKEN).build()
    
    # Добавление обработчиков команд
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("weather", weather_command))
    application.add_handler(CommandHandler("help", help_command))
    
    # Запуск планировщика
    application.post_init = lambda: schedule_daily_weather(application)
    
    # Запуск бота
    logger.info("🚀 Бот запущен!")
    await application.run_polling()

if __name__ == '__main__':
    import asyncio
    asyncio.run(main())
