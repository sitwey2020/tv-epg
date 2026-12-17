import urllib.request
import gzip
import xml.etree.ElementTree as ET
import json
import time
from datetime import datetime, timezone, timedelta

EPG_URL = 'https://iptvx.one' + '/epg/epg.xml.gz'

MY_CHANNELS = {
    'первый канал', 'россия 1', 'россия культура', 'россия 24', 'нтв', 'пятый канал',
    'твц', 'спас', 'домашний', 'звезда', 'мир', 'пятница', 'рен тв', 'тв 3',
    'тнт', 'стс', 'тнт4', 'суббота', 'ю', '2х2', 'муз-тв', 'ru tv', 'отр',
    'москва 24', 'санкт-петербург', 'дом кино', 'известия', 'солнце',
    'загородный', 'охотник и рыболов', 'discovery', 'national geographic', 'nat geo wild'
    'твц', 'тв центр', 'ртр-планета', 'планета ртр', 'россия ртр', 'карусель', 'матч тв', 'че', 'дисней'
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
