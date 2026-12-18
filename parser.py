import urllib.request
import gzip
import xml.etree.ElementTree as ET
import json
import time
import re
from datetime import datetime, timezone, timedelta

EPG_URL = 'https://iptvx.one' + '/epg/epg.xml.gz'

# Регулярное выражение для поиска кириллицы (автоматически захватывает все российские и региональные каналы)
CYRILLIC_RE = re.compile(r'[а-яА-ЯёЁ]')

# Дополнительные англоязычные названия каналов, вещающих на русском языке в РФ
EXTRA_CHANNELS = {
    'discovery', 'discovery channel', 'national geographic', 'nat geo wild',
    'animal planet', 'tlc', 'viasat sport', 'viasat history', 'viasat nature',
    'viasat explore', 'tv1000', 'tv1000 action', 'tv1000 русское кино',
    'ru tv', 'ru.tv', 'bridge tv', 'bridge tv hits', 'bridge tv русский хит',
    'bridge tv classic', 'tnt music', 'ani', 'tiji', 'ti-ji', 'cartoon network',
    'nickelodeon', 'nick jr', 'disney', 'paramount comedy', 'fox', 'fox life',
    'sony sci-fi', 'sony channel', 'eurosport 1', 'eurosport 2', 'rtg tv',
    'ocean-tv', 'hd life', 'epic media', 'kaloopy', 'hhq', 'viva',
    'music box gold', 'music box russia', 'fon music', 'apple tv'
}

def is_russian_channel(name, lang=''):
    if lang and lang.lower().startswith('ru'):
        return True
    if CYRILLIC_RE.search(name):
        return True
    if name in EXTRA_CHANNELS:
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

def main():
    print('Скачиваем EPG...')
    req = urllib.request.Request(EPG_URL, headers={'User-Agent': 'Mozilla/5.0'})
    with urllib.request.urlopen(req, timeout=90) as response:
        gz_data = response.read()

    print('Распаковываем XML...')
    xml_data = gzip.decompress(gz_data)
    root = ET.fromstring(xml_data)

    channel_map = {}
    result = {}

    for channel in root.findall('channel'):
        ch_id = channel.get('id')
        for disp in channel.findall('display-name'):
            if disp.text:
                clean_name = disp.text.strip().lower()
                lang = disp.get('lang', '')
                if is_russian_channel(clean_name, lang):
                    channel_map.setdefault(ch_id, []).append(clean_name)
                    result.setdefault(clean_name, [])

    now = int(time.time())
    min_time = now - 14400   # -4 часа
    max_time = now + 86400   # +24 часа

    for prog in root.findall('programme'):
        ch_id = prog.get('channel')
        if ch_id in channel_map:
            start = parse_xmltv_time(prog.get('start'))
            stop = parse_xmltv_time(prog.get('stop'))
            if stop >= min_time and start <= max_time:
                title_el = prog.find('title')
                title = title_el.text.strip() if (title_el is not None and title_el.text) else ''
                for site_name in channel_map[ch_id]:
                    result[site_name].append({
                        'start': start,
                        'stop': stop,
                        'title': title
                    })

    # Удаляем каналы без передач, чтобы не раздувать размер файла
    result = {k: v for k, v in result.items() if v}

    with open('epg_today.json', 'w', encoding='utf-8') as f:
        json.dump(result, f, ensure_ascii=False, separators=(',', ':'))

    print(f'Готово! Сохранено русскоязычных и региональных каналов: {len(result)}')

if __name__ == '__main__':
    main()
