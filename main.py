import requests
import csv
import json
import io
import re
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

# Ссылки на таблицы по дням недели (0=Пн ... 4=Пт)
SHEET_IDS = {
    0: '1VofWY1vYGFHP-KGirs-0C84YOACDfp_rWkhJJP3Hpls',  # Понедельник
    1: '16a3BJvbLhm6NrzutUCxc7XpSODV2LY9RtpcHafNtQlo',  # Вторник
    2: '1cHJdyoYvdI5RQAXeW3QCF5clT3MrhAVwnCIJJVQ-R1I',  # Среда
    3: '1xSsWrXRtkI22AmsCN8BGro-aJQuoQXb0C3mPGIeBlzY',  # Четверг
    4: '1OsxZ-wXKNwZzb9SYNsoboAWiYS0fp9QlM89ZoP6WA24',  # Пятница
}

MY_CLASS = '10 и'
TZ = ZoneInfo('Asia/Yekaterinburg')
SWITCH_HOUR = 17  # После 17:00 показываем завтрашний день

def build_url(sheet_id):
    return f'https://docs.google.com/spreadsheets/d/{sheet_id}/export?format=csv'

def parse_lesson(raw):
    raw = raw.strip()
    if not raw:
        return None
    parts = raw.split()
    subject = parts[0]
    room, teacher = '', ''
    m = re.search(r'\b(\d{3})\b', raw)
    if m:
        room = m.group(1)
        teacher = raw[m.end():].strip()
    else:
        teacher = ' '.join(parts[1:])
    return {'raw': raw, 'subject': subject, 'room': room, 'teacher': teacher}

def extract_lessons(rows):
    header_index, class_col = None, None
    for i, row in enumerate(rows):
        if MY_CLASS in row:
            header_index, class_col = i, row.index(MY_CLASS)
            break
    if header_index is None:
        return '', []
    date = rows[0][0].strip() if rows and rows[0] else ''
    lessons = []
    for row in rows[header_index + 1:]:
        if len(row) <= class_col:
            continue
        raw_lesson = row[class_col]
        if not raw_lesson or not raw_lesson.strip():
            continue
        lesson = parse_lesson(raw_lesson)
        if lesson:
            lesson['number'] = row[0].strip()
            lesson['time'] = row[1].strip() if len(row) > 1 else ''
            lessons.append(lesson)
    return date, lessons

def main():
    now = datetime.now(TZ)
    
    # Если сейчас >= 17:00, берём завтрашний день
    if now.hour >= SWITCH_HOUR:
        target_date = now + timedelta(days=1)
        is_tomorrow = True
    else:
        target_date = now
        is_tomorrow = False
    
    weekday = target_date.weekday()  # 0=Пн ... 6=Вс
    
    # Определяем, выходной ли это
    if weekday not in SHEET_IDS:
        day_name = target_date.strftime('%A')
        day_name_ru = {
            'Monday': 'Понедельник', 'Tuesday': 'Вторник', 'Wednesday': 'Среда',
            'Thursday': 'Четверг', 'Friday': 'Пятница', 'Saturday': 'Суббота', 'Sunday': 'Воскресенье'
        }.get(day_name, day_name)
        
        result = {
            'date': target_date.strftime('%d.%m.%Y'),
            'day_name': day_name_ru,
            'class': MY_CLASS,
            'is_weekend': True,
            'is_tomorrow': is_tomorrow,
            'message': 'Сегодня выходной 🎉' if not is_tomorrow else 'Завтра выходной 🎉',
            'lessons': [],
        }
    else:
        resp = requests.get(build_url(SHEET_IDS[weekday]))
        resp.raise_for_status()
        rows = list(csv.reader(io.StringIO(resp.text)))
        date, lessons = extract_lessons(rows)
        
        result = {
            'date': date,
            'day_name': '',
            'class': MY_CLASS,
            'is_weekend': False,
            'is_tomorrow': is_tomorrow,
            'message': '',
            'lessons': lessons,
        }
    
    with open('schedule.json', 'w', encoding='utf-8') as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    
    status = "завтра" if is_tomorrow else "сегодня"
    print(f"OK: расписание на {status} ({result['date']}) | уроков: {len(result['lessons'])}")

if __name__ == '__main__':
    main()
