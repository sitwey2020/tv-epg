import urllib.request
import gzip
import xml.etree.ElementTree as ET
import json
import time
from datetime import datetime, timezone, timedelta

EPG_URL = 'https://iptvx.one' + '/epg/epg.xml.gz'

MY_CHANNELS = {
    'первый канал', 'первый', 'россия 1', 'россия-1', 'ртр-планета', 'планета ртр', 'россия ртр',
    'россия культура', 'россия к', 'россия 24', 'россия-24', 'нтв', 'пятый канал', '5 канал',
    'твц', 'тв центр', 'тв-центр', 'спас', 'домашний', 'звезда', 'мир', 'мир 24',
    'пятница', 'пятница!', 'рен тв', 'рен-тв', 'тв 3', 'тв-3', 'тнт', 'стс', 'стс love',
    'тнт4', 'тнт 4', 'суббота', 'суббота!', 'ю', 'че', 'че!', '2х2', 'муз-тв', 'муз тв',
    'ru tv', 'ru.tv', 'отр', 'москва 24', 'санкт-петербург', 'дом кино', 'дом кино премиум',
    'известия', 'солнце', 'карусель', 'мульт', 'мультиландия', 'детский мир', 'ani', 'ti-ji', 'tiji',
    'матч тв', 'матч!', 'матч премьер', 'матч! премьер', 'матч страна', 'матч арена', 'матч игра',
    'кхл', 'кхл prime', 'евроспорт 1', 'viasat sport', 'бокс тв', 'удар',
    'загородный', 'загородная жизнь', 'охотник и рыболов', 'охота и рыбалка', 'диалоги о рыбалке',
    'discovery', 'discovery channel', 'national geographic', 'nat geo wild', 'animal planet',
    'моя планета', 'наука', 'наука 2.0', 'история', '365 дней тв', 'телепутешествия', 'живая планета',
    'кинопремьера', 'кинохит', 'киносемья', 'киносвидание', 'кинокомедия', 'киномикс',
    'мужское кино', 'родное кино', 'наше новое кино', 'русский роман', 'русский бестселлер',
    'русский детектив', 'мосфильм. золотая коллекция', 'победа', 'иллюзион+', 'еврокино',
    'тнт music', 'bridge tv', 'bridge tv hits', 'bridge tv русский хит', 'жара', 'шансон тв',
    'рбк', 'соловьев live', 'вместе-рф', 'белрос', 'тнв-планета', 'настоящее время'
}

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
    with urllib.request.urlopen(req, timeout=60) as response:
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
                if clean_name in MY_CHANNELS:
                    channel_map[ch_id] = clean_name
                    result.setdefault(clean_name, [])

    now = int(time.time())
    min_time = now - 14400
    max_time = now + 86400

    for prog in root.findall('programme'):
        ch_id = prog.get('channel')
        if ch_id in channel_map:
            start = parse_xmltv_time(prog.get('start'))
            stop = parse_xmltv_time(prog.get('stop'))
            if stop >= min_time and start <= max_time:
                title_el = prog.find('title')
                title = title_el.text.strip() if (title_el is not None and title_el.text) else ''
                site_name = channel_map[ch_id]
                result[site_name].append({
                    'start': start,
                    'stop': stop,
                    'title': title
                })

    with open('epg_today.json', 'w', encoding='utf-8') as f:
        json.dump(result, f, ensure_ascii=False)

    print(f'Готово! Сохранено каналов: {len(result)}')

if __name__ == '__main__':
    main()
