import urllib.request
import gzip
import xml.etree.ElementTree as ET
import json
import time
import re
from datetime import datetime, timezone, timedelta

EPG_URLS = [
    'https://epgx.net/epg.xml.gz',
    'https://teleguide.info/download/old/xmltv.xml.gz',
]

CYRILLIC_RE = re.compile(r'[а-яА-ЯёЁ]')

EXTRA_CHANNELS = {
    'discovery', 'discovery channel', 'national geographic', 'nat geo wild',
    'animal planet', 'tlc', 'viasat sport', 'viasat history', 'viasat nature',
    'viasat explore', 'tv1000', 'tv1000 action', 'tv1000 русское кино',
    'ru tv', 'ru.tv', 'bridge tv', 'bridge tv hits', 'bridge tv русский хит',
    'bridge tv classic', 'tnt music', 'ani', 'tiji', 'ti-ji', 'cartoon network',
    'nickelodeon', 'nick jr', 'disney', 'paramount comedy', 'fox', 'fox life',
    'sony sci-fi', 'sony channel', 'eurosport 1', 'eurosport 2', 'rtg tv',
    'ocean-tv', 'hd life', 'epic media', 'kaloopy', 'hhq', 'viva',
    'music box gold', 'music box russia', 'fon music', 'apple tv',
    'travel channel', 'travel channel hd', 'id xtra', 'id xtra hd',
    '2x2', 'fx', 'fx hd', 'star cinema', 'star family', 'cgtn'
}

def is_russian_channel(name, lang=''):
    if lang and lang.lower().startswith('ru'):
        return True
    if CYRILLIC_RE.search(name):
        return True
    # Проверяем очищенное от HD/скобок имя
    base_name = re.sub(r'\s*\(.*?\)\s*', '', name)
    base_name = re.sub(r'\b(hd|fhd|uhd|4k)\b', '', base_name).strip()
    if name in EXTRA_CHANNELS or base_name in EXTRA_CHANNELS:
        return True
    return False

def parse_xmltv_time(time_str):
    parts = time_str.strip().split(' ')
    dt = datetime.strptime(parts[0], '%Y%m%d%H%M%S')
    if len(parts) > 1:
        sign = 1 if parts[1][0] == '+' else -1
        hours = int(parts[1][1:3])
        mins = int(parts[1][3:5])
        tz = timezone(timedelta(hours=sign * hours, minutes=sign * mins))
        dt = dt.replace(tzinfo=tz)
    else:
        dt = dt.replace(tzinfo=timezone.utc)
    return int(dt.timestamp())

def fetch_and_parse_xml(url):
    print(f'Пробуем скачать EPG: {url}')
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
    with urllib.request.urlopen(req, timeout=90) as response:
        raw_data = response.read()

    if raw_data.startswith(b'\x1f\x8b'):
        print('Распаковываем Gzip-архив...')
        xml_data = gzip.decompress(raw_data)
    elif raw_data.lstrip().startswith(b'<?xml'):
        print('Получен несжатый XML...')
        xml_data = raw_data
    else:
        preview = raw_data[:120].decode('utf-8', errors='replace').replace('\n', ' ')
        raise ValueError(f'Сервер вернул не XML/Gzip (начало ответа: {preview!r})')

    return ET.fromstring(xml_data)

def main():
    root = None
    last_error = None

    for url in EPG_URLS:
        try:
            root = fetch_and_parse_xml(url)
            print(f'Успешно загружен источник: {url}')
            break
        except Exception as e:
            print(f'Ошибка при загрузке {url}: {e}')
            last_error = e

    if root is None:
        raise RuntimeError(f'Не удалось загрузить EPG ни из одного источника. Последняя ошибка: {last_error}')

    # Привязываем каждое имя только к первому найденному ch_id, чтобы не смешивать часовые пояса (+0 и +2)
    name_to_chid = {}
    chid_to_names = {}

    for channel in root.findall('channel'):
        ch_id = channel.get('id')
        for disp in channel.findall('display-name'):
            if disp.text:
                clean_name = re.sub(r'\s+', ' ', disp.text.strip().lower())
                lang = disp.get('lang', '')
                if is_russian_channel(clean_name, lang):
                    if clean_name not in name_to_chid:
                        name_to_chid[clean_name] = ch_id
                        chid_to_names.setdefault(ch_id, []).append(clean_name)

    result = {name: [] for name in name_to_chid}

    now = int(time.time())
    min_time = now - 14400   # -4 часа
    max_time = now + 86400   # +24 часа

    for prog in root.findall('programme'):
        ch_id = prog.get('channel')
        if ch_id in chid_to_names:
            start = parse_xmltv_time(prog.get('start'))
            stop = parse_xmltv_time(prog.get('stop'))
            if stop >= min_time and start <= max_time:
                title_el = prog.find('title')
                title = title_el.text.strip() if (title_el is not None and title_el.text) else ''
                for site_name in chid_to_names[ch_id]:
                    result[site_name].append({
                        'start': start,
                        'stop': stop,
                        'title': title
                    })

    # Сортируем передачи по времени начала и убираем пустые каналы
    clean_result = {}
    for k, v in result.items():
        if v:
            v.sort(key=lambda x: x['start'])
            clean_result[k] = v

    if not clean_result:
        raise RuntimeError('Список расписания оказался пустым после парсинга.')

    with open('epg_today.json', 'w', encoding='utf-8') as f:
        json.dump(clean_result, f, ensure_ascii=False, separators=(',', ':'))

    print(f'Готово! Сохранено каналов: {len(clean_result)}')

if __name__ == '__main__':
    main()
