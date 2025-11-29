import random
import time
import sqlite3
from datetime import datetime, timedelta
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes

BOT_TOKEN = "token"

NUMBER_DESCRIPTIONS = {
    1: "text",
    2: "text",
    3: "text",
    4: "text",
    5: "text",
    6: "text",
    7: "text",
    8: "text",
    9: "text",
    10: "text"
}

user_requests = {}

# создание БД / creating a database

def init_db():
    conn = sqlite3.connect('users.db')
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            user_id INTEGER PRIMARY KEY,
            username TEXT,
            first_name TEXT,
            total_score INTEGER DEFAULT 0,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    conn.commit()
    conn.close()

# обработка пользователя из бота и запись его / processing a user from a bot and recording it

def get_or_create_user(user_id, username, first_name):
    conn = sqlite3.connect('users.db')
    cursor = conn.cursor()
    
    cursor.execute('SELECT * FROM users WHERE user_id = ?', (user_id,))
    user = cursor.fetchone()
    
    if user is None:
        cursor.execute(
            'INSERT INTO users (user_id, username, first_name, total_score) VALUES (?, ?, ?, ?)',
            (user_id, username, first_name, 0)
        )
    else:
        cursor.execute(
            'UPDATE users SET username = ?, first_name = ?, updated_at = CURRENT_TIMESTAMP WHERE user_id = ?',
            (username, first_name, user_id)
        )
    
    conn.commit()
    conn.close()

# Обновка очков / Points update

def update_user_score(user_id, score):
    conn = sqlite3.connect('users.db')
    cursor = conn.cursor()
    
    cursor.execute(
        'UPDATE users SET total_score = total_score + ?, updated_at = CURRENT_TIMESTAMP WHERE user_id = ?',
        (score, user_id)
    )
    
    conn.commit()
    conn.close()

# Получение топа юзеров / Getting top users

def get_top_users(limit=10):
    conn = sqlite3.connect('users.db')
    cursor = conn.cursor()
    
    cursor.execute(
        'SELECT user_id, username, first_name, total_score FROM users ORDER BY total_score DESC LIMIT ?',
        (limit,)
    )
    
    users = cursor.fetchall()
    conn.close()
    return users

# Получение позиции пользователя в топе / Getting a user's position in the top

def get_user_rank(user_id):
    conn = sqlite3.connect('users.db')
    cursor = conn.cursor()
    
    cursor.execute('''
        SELECT rank FROM (
            SELECT user_id, RANK() OVER (ORDER BY total_score DESC) as rank 
            FROM users
        ) WHERE user_id = ?
    ''', (user_id,))
    
    result = cursor.fetchone()
    conn.close()
    return result[0] if result else None

async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    user_id = user.id
    current_time = time.time()

# Сохраняем и обновляем пользователя в БД / Saving and updating the user in the database

    get_or_create_user(user_id, user.username, user.first_name)

    if user_id not in user_requests:
        user_requests[user_id] = {
            'count': 0,
            'reset_time': current_time + 12 * 60 * 60,
            'total_score': 0
        }

    user_data = user_requests[user_id]

    if current_time >= user_data['reset_time']:
        user_data['count'] = 0
        user_data['total_score'] = 0
        user_data['reset_time'] = current_time + 12 * 60 * 60

    if user_data['count'] >= 10:
        reset_time = datetime.fromtimestamp(user_data['reset_time'])
        time_left = reset_time - datetime.now()
        hours_left = int(time_left.total_seconds() // 3600)
        minutes_left = int((time_left.total_seconds() % 3600) // 60)

        await update.message.reply_text(
            f"Лимит исчерпан!\n"
            f"Следующие попытки будут доступны через: {hours_left}ч {minutes_left}м"
        )
        return

    user_data['count'] += 1
    random_number = random.randint(1, 10)
    description = NUMBER_DESCRIPTIONS[random_number]

    user_data['total_score'] += random_number
    
# Обновляем очки / Updating points

    update_user_score(user_id, random_number)

    remaining_attempts = 10 - user_data['count']
    await update.message.reply_text(
        f"{random_number} - {description}\n"
        f"Осталось попыток: {remaining_attempts}/10\n"
        f"Текущая сумма очков: {user_data['total_score']}"
    )

async def stats_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    user_id = user.id

    if user_id in user_requests:
        user_data = user_requests[user_id]
        remaining_attempts = 10 - user_data['count']
        reset_time = datetime.fromtimestamp(user_data['reset_time'])
        time_left = reset_time - datetime.now()
        hours_left = int(time_left.total_seconds() // 3600)
        minutes_left = int((time_left.total_seconds() % 3600) // 60)

# находим позицию в топе / Finding a position in the top

        user_rank = get_user_rank(user_id)
        
        await update.message.reply_text(
            f"Ваша статистика:\n"
            f"• Использовано попыток: {user_data['count']}/10\n"
            f"• Осталось попыток: {remaining_attempts}\n"
            f"• Общая сумма очков: {user_data['total_score']}\n"
            f"• Место в топе: {user_rank}\n"
            f"• Сброс через: {hours_left}ч {minutes_left}м"
        )
    else:
        await update.message.reply_text(
            "Вы еще не использовали команду /Free_spin. Статистика отсутствует."
        )

async def top_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    user_id = user.id
    
# выводим топ пользователей / display top users

    top_users = get_top_users(10)
    
    if not top_users:
        await update.message.reply_text("Топ пуст. Используйте /Free_spin чтобы начать зарабатывать очки!")
        return
    
# Формируем сообщение / Forming a message

    top_message = " ТОП ИГРОКОВ \n\n"
    
    for i, (user_id_db, username, first_name, total_score) in enumerate(top_users, 1):
        display_name = first_name or username or f"User{user_id_db}"
        medal = ""
        
        if i == 1:
            medal = "🥇"
        elif i == 2:
            medal = "🥈"
        elif i == 3:
            medal = "🥉"
        
        top_message += f"{medal} {i}. {display_name} - {total_score} очков\n"
    
# Добавляем позицию того кто попросил / We add the position of the one who asked

    user_rank = get_user_rank(user_id)
    if user_rank:
        top_message += f"\n📊 Ваше место: {user_rank}"
    
    await update.message.reply_text(top_message)

# запускаем базу данных / launch the database

def main():
    init_db()
    
    app = Application.builder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("Free_spin", start_command))
    app.add_handler(CommandHandler("stats", stats_command))
    app.add_handler(CommandHandler("top", top_command))

    print("Бот запущен...")
    app.run_polling()

if __name__ == "__main__":
    main()