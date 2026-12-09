import requests
import logging
import sys
from datetime import datetime

# Настройка логирования
logging.basicConfig(
    format='[%(levelname)s] [%(asctime)s] %(message)s',
    level=logging.INFO,
    handlers=[logging.StreamHandler(sys.stdout)]
)

counter = 1
claimed = True
session = requests.Session()

# Данные VK
token = input('Token: ').strip()
vanity = input('Domen: ').strip()
group_id = int(input('Group_Id: ').strip())

# Telegram настройки
TG_BOT_TOKEN = '8871326821:AAE2TjNiZavTGRkhrrU-ta5t-MI4oNfrU84'
TG_CHAT_ID   = '-1004474826293'

# --- Настройки прокси ТОЛЬКО для Telegram ---
tg_proxies = {
    "http": "http://PCw3BD:ctfbSM@213.139.223.235:9823",
    "https": "http://PCw3BD:ctfbSM@213.139.223.235:9823",
}

def send_telegram(text: str) -> None:
    """Отправляет сообщение в Telegram через прокси."""
    url = f'https://api.telegram.org/bot{TG_BOT_TOKEN}/sendMessage'
    payload = {
        'chat_id': TG_CHAT_ID,
        'text': text,
        'parse_mode': 'HTML',
    }
    try:
        # Используем requests напрямую с аргументом proxies
        resp = requests.post(url, json=payload, proxies=tg_proxies, timeout=15)
        resp.raise_for_status()
        logging.info('Telegram уведомление отправлено через прокси.')
    except requests.exceptions.RequestException as e:
        logging.error(f'Ошибка отправки в Telegram (через прокси): {e}')

def try_claim(screen_name, vk_token, vk_group_id):
    url = 'https://api.vk.com/method/groups.edit'
    params = {
        'access_token': vk_token,
        'group_id': vk_group_id,
        'screen_name': screen_name,
        'v': '5.192'
    }
    try:
        # Здесь используется session, в котором НЕТ прокси
        response = session.post(url, params=params, timeout=1)
        response.raise_for_status()
        return response.json()
    except requests.exceptions.RequestException as e:
        logging.error(f'error: {e}')
        return {}

while claimed:
    result = try_claim(vanity, token, group_id)
    logging.warning(f'Try {counter}: {result}')
    counter += 1

    if 'response' in result and result['response'] == 1:
        logging.info(f'owned: {vanity}')
        now = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        message = (
            f'✅ <b>Successfully </b>\n\n'
            f'Занятый ID: <code>{group_id}</code>\n'
            f'Screen name: <code>{vanity}</code>\n'
            f'Время: {now}\n'
            f'Запросов: {counter - 1}'
        )
        send_telegram(message)
        break

    elif 'error' in result:
        error_msg = result['error'].get('error_msg', 'unknown')
        logging.error(f'error: {error_msg}')

input("Press Enter to exit...")
