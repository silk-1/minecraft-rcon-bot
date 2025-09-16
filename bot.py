import logging
import os
from telegram import Update, ReplyKeyboardMarkup, ReplyKeyboardRemove
from telegram.ext import Application, CommandHandler, MessageHandler, ContextTypes, ConversationHandler, filters
from mcrcon import MCRcon

# Настройка логирования
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# Состояния для ConversationHandler
SETUP_IP, SETUP_PORT, SETUP_PASSWORD, MAIN_MENU, UNBAN_NICK, UNMUTE_NICK, WHITELIST_NICK = range(7)

# Хранение RCON подключений (в памяти)
rcon_configs = {}

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Начинает процесс настройки RCON подключения."""
    await update.message.reply_text(
        "👋 Добро пожаловать! Давайте настроим подключение к RCON серверу Minecraft.\n\n"
        "Введите IP адрес сервера:",
        reply_markup=ReplyKeyboardRemove()
    )
    return SETUP_IP

async def setup_ip(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Сохраняет IP адрес."""
    ip = update.message.text
    context.user_data['ip'] = ip
    
    await update.message.reply_text(
        "✅ IP сохранен!\n\n"
        "Введите порт RCON (обычно 25575):"
    )
    return SETUP_PORT

async def setup_port(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Сохраняет порт."""
    try:
        port = int(update.message.text)
        context.user_data['port'] = port
        
        await update.message.reply_text(
            "✅ Порт сохранен!\n\n"
            "Введите пароль RCON:"
        )
        return SETUP_PASSWORD
    except ValueError:
        await update.message.reply_text("❌ Порт должен быть числом! Попробуйте снова:")
        return SETUP_PORT

async def setup_password(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Сохраняет пароль и завершает настройку."""
    password = update.message.text
    context.user_data['password'] = password
    
    # Сохраняем конфигурацию
    user_id = update.effective_user.id
    rcon_configs[user_id] = {
        'ip': context.user_data['ip'],
        'port': context.user_data['port'],
        'password': password
    }
    
    # Проверяем подключение
    try:
        result = await execute_rcon_command(user_id, 'list')
        await update.message.reply_text(
            f"✅ Настройка завершена! Подключение успешно.\n\n"
            f"Ответ сервера: {result}\n\n"
            f"Используйте /menu для доступа к управлению сервером."
        )
    except Exception as e:
        await update.message.reply_text(
            f"⚠️ Настройки сохранены, но не удалось подключиться: {str(e)}\n\n"
            f"Используйте /menu для попытки подключения."
        )
    
    return ConversationHandler.END

async def menu(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Показывает главное меню."""
    keyboard = [
        ['🔓 Разбан', '🔊 Снятие мута'],
        ['✅ Вайтлист', '🪙 Монеты'],
        ['🔄 Статус сервера']
    ]
    reply_markup = ReplyKeyboardMarkup(keyboard, resize_keyboard=True)
    
    await update.message.reply_text(
        "🎮 Главное меню управления сервером:\n\n"
        "🔓 Разбан - снять бан с игрока\n"
        "🔊 Снятие мута - снять мут с игрока\n"
        "✅ Вайтлист - добавить в белый список\n"
        "🪙 Монеты - управление экономикой\n"
        "🔄 Статус - информация о сервере",
        reply_markup=reply_markup
    )

async def handle_menu_selection(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Обрабатывает выбор в меню."""
    text = update.message.text
    user_id = update.effective_user.id
    
    if text == '🔓 Разбан':
        await update.message.reply_text(
            "Введите никнейм игрока для разбана:",
            reply_markup=ReplyKeyboardRemove()
        )
        return UNBAN_NICK
        
    elif text == '🔊 Снятие мута':
        await update.message.reply_text(
            "Введите никнейм игрока для снятия мута:",
            reply_markup=ReplyKeyboardRemove()
        )
        return UNMUTE_NICK
        
    elif text == '✅ Вайтлист':
        await update.message.reply_text(
            "Введите никнейм игрока для добавления в вайтлист:",
            reply_markup=ReplyKeyboardRemove()
        )
        return WHITELIST_NICK
        
    elif text == '🪙 Монеты':
        await update.message.reply_text(
            "💰 Функция управления монетами находится в разработке.\n\n"
            "Используйте /menu для возврата в меню.",
            reply_markup=ReplyKeyboardMarkup([['↩️ Назад']], resize_keyboard=True)
        )
        
    elif text == '🔄 Статус сервера':
        try:
            result = await execute_rcon_command(user_id, 'list')
            await update.message.reply_text(
                f"📊 Статус сервера:\n{result}\n\n"
                f"Используйте /menu для возврата в меню."
            )
        except Exception as e:
            await update.message.reply_text(
                f"❌ Ошибка получения статуса: {str(e)}\n\n"
                f"Используйте /menu для возврата в меню."
            )
    
    elif text == '↩️ Назад':
        await menu(update, context)
        
    return ConversationHandler.END

async def handle_unban(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Обрабатывает команду разбана."""
    nick = update.message.text
    user_id = update.effective_user.id
    
    try:
        result = await execute_rcon_command(user_id, f'unban {nick}')
        await update.message.reply_text(
            f"✅ Игрок {nick} разбанен!\n{result}\n\n"
            f"Используйте /menu для возврата в меню."
        )
    except Exception as e:
        await update.message.reply_text(
            f"❌ Ошибка разбана: {str(e)}\n\n"
            f"Используйте /menu для возврата в меню."
        )
    
    return ConversationHandler.END

async def handle_unmute(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Обрабатывает команду снятия мута."""
    nick = update.message.text
    user_id = update.effective_user.id
    
    try:
        result = await execute_rcon_command(user_id, f'unmute {nick}')
        await update.message.reply_text(
            f"✅ Мут с игрока {nick} снят!\n{result}\n\n"
            f"Используйте /menu для возврата в меню."
        )
    except Exception as e:
        await update.message.reply_text(
            f"❌ Ошибка снятия мута: {str(e)}\n\n"
            f"Используйте /menu для возврата в меню."
        )
    
    return ConversationHandler.END

async def handle_whitelist(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Обрабатывает команду добавления в вайтлист."""
    nick = update.message.text
    user_id = update.effective_user.id
    
    try:
        result = await execute_rcon_command(user_id, f'whitelist add {nick}')
        await update.message.reply_text(
            f"✅ Игрок {nick} добавлен в вайтлист!\n{result}\n\n"
            f"Используйте /menu для возврата в меню."
        )
    except Exception as e:
        await update.message.reply_text(
            f"❌ Ошибка добавления в вайтлист: {str(e)}\n\n"
            f"Используйте /menu для возврата в меню."
        )
    
    return ConversationHandler.END

async def execute_rcon_command(user_id: int, command: str) -> str:
    """Выполняет RCON команду."""
    config = rcon_configs.get(user_id)
    if not config:
        raise Exception("Сначала настройте подключение с помощью /start")
    
    try:
        with MCRcon(config['ip'], config['password'], port=config['port']) as mcr:
            response = mcr.command(command)
            return response
    except Exception as e:
        raise Exception(f"RCON ошибка: {str(e)}")

async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    """Отменяет текущую операцию."""
    await update.message.reply_text(
        "Операция отменена.",
        reply_markup=ReplyKeyboardRemove()
    )
    return ConversationHandler.END

async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Показывает справку."""
    await update.message.reply_text(
        "🤖 Бот для управления Minecraft сервером через RCON\n\n"
        "Доступные команды:\n"
        "/start - начать настройку подключения\n"
        "/menu - главное меню управления\n"
        "/help - показать эту справку\n\n"
        "Для работы бота необходимо:\n"
        "1. Включить RCON в server.properties\n"
        "2. Установить пароль RCON\n"
        "3. Разрешить подключение к порту RCON"
    )

def main() -> None:
    """Запускает бота."""
    # Получаем токен из переменных окружения
    token = os.getenv('TELEGRAM_BOT_TOKEN')
    if not token:
        raise ValueError("Токен бота не найден! Установите переменную окружения TELEGRAM_BOT_TOKEN")
    
    application = Application.builder().token(token).build()

    # Настройка ConversationHandler для первоначальной настройки
    setup_conv_handler = ConversationHandler(
        entry_points=[CommandHandler('start', start)],
        states={
            SETUP_IP: [MessageHandler(filters.TEXT & ~filters.COMMAND, setup_ip)],
            SETUP_PORT: [MessageHandler(filters.TEXT & ~filters.COMMAND, setup_port)],
            SETUP_PASSWORD: [MessageHandler(filters.TEXT & ~filters.COMMAND, setup_password)],
        },
        fallbacks=[CommandHandler('cancel', cancel)],
    )

    # Обработчики для меню и команд
    menu_conv_handler = ConversationHandler(
        entry_points=[
            CommandHandler('menu', menu),
            MessageHandler(filters.Regex('^(🔓 Разбан|🔊 Снятие мута|✅ Вайтлист)$'), handle_menu_selection)
        ],
        states={
            UNBAN_NICK: [MessageHandler(filters.TEXT & ~filters.COMMAND, handle_unban)],
            UNMUTE_NICK: [MessageHandler(filters.TEXT & ~filters.COMMAND, handle_unmute)],
            WHITELIST_NICK: [MessageHandler(filters.TEXT & ~filters.COMMAND, handle_whitelist)],
        },
        fallbacks=[CommandHandler('cancel', cancel)],
    )

    # Регистрация обработчиков
    application.add_handler(setup_conv_handler)
    application.add_handler(menu_conv_handler)
    application.add_handler(CommandHandler('help', help_command))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_menu_selection))

    # Запуск бота
    print("Бот запущен...")
    application.run_polling()

if __name__ == '__main__':
    main()
