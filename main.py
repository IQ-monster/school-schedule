import requests
import csv
import json
import io
import re
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

SHEET_IDS = {
    0: '1VofWY1vYGFHP-KGirs-0C84YOACDfp_rWkhJJP3Hpls',
    1: '16a3BJvbLhm6NrzutUCxc7XpSODV2LY9RtpcHafNtQlo',
    2: '1cHJdyoYvdI5RQAXeW3QCF5clT3MrhAVwnCIJJVQ-R1I',
    3: '1xSsWrXRtkI22AmsCN8BGro-aJQuoQXb0C3mPGIeBlzY',
    4: '1OsxZ-wXKNwZzb9SYNsoboAWiYS0fp9QlM89ZoP6WA24',
}

MY_CLASS = '10 и'
TZ = ZoneInfo('Asia/Yekaterinburg')
SWITCH_HOUR = 17

def build_url(sheet_id):
    return f'https://docs.google.com/spreadsheets/d/{sheet_id}/export?format=csv'

def parse_lesson(raw):
    raw = raw.strip()
    if not raw:
        return None
    parts = raw.split()
    subject = parts[0]
    if subject.isdigit() and len(parts) > 1:
        subject = parts[1]
    room, teacher = '', ''
    m = re.search(r'\b(\d{3})\b', raw)
    if m:
        room = m.group(1)
        teacher = raw[m.end():].strip()
    else:
        teacher = ' '.join(parts[1:])
    return {'subject': subject, 'room': room, 'teacher': teacher}

def extract_lessons(rows):
    date = rows[0][0].strip() if rows and rows[0] else ''
    header_index, class_col = None, None
    for i, row in enumerate(rows):
        if MY_CLASS in row:
            header_index, class_col = i, row.index(MY_CLASS)
            break
    if header_index is None:
        return date, []
    
    lessons = []
    for row in rows[header_index + 1:]:
        if len(row) <= class_col:
            continue
        raw_lesson = row[class_col]
        if not raw_lesson or not raw_lesson.strip():
            continue
        lesson = parse_lesson(raw_lesson)
        if lesson:
            lesson['number'] = row[0].strip() if row[0] else ''
            lesson['time'] = row[1].strip() if len(row) > 1 else ''
            lessons.append(lesson)
    return date, lessons

def main():
    now = datetime.now(TZ)
    
    if now.hour >= SWITCH_HOUR:
        target_date = now + timedelta(days=1)
        is_tomorrow = True
    else:
        target_date = now
        is_tomorrow = False
    
    weekday = target_date.weekday()
    
    if weekday not in SHEET_IDS:
        day_name_ru = {5: 'Суббота', 6: 'Воскресенье'}.get(weekday, 'Выходной')
        result = {
            'date': target_date.strftime('%d.%m.%Y'),
            'day_name': day_name_ru,
            'is_weekend': 'true',
            'is_tomorrow': 'true' if is_tomorrow else 'false',
            'message': f'Завтра {day_name_ru} 🎉' if is_tomorrow else 'Сегодня выходной 🎉',
            'lesson_count': '0',
        }
    else:
        resp = requests.get(build_url(SHEET_IDS[weekday]))
        resp.raise_for_status()
        rows = list(csv.reader(io.StringIO(resp.text)))
        date, lessons = extract_lessons(rows)
        result = {
            'date': date,
            'day_name': '',
            'is_weekend': 'false',
            'is_tomorrow': 'true' if is_tomorrow else 'false',
            'message': '',
            'lesson_count': str(len(lessons)),
        }
        # Добавляем каждый урок как отдельный ключ
        for i, lesson in enumerate(lessons, 1):
            result[f'lesson_{i}_number'] = lesson['number']
            result[f'lesson_{i}_subject'] = lesson['subject']
            result[f'lesson_{i}_room'] = lesson['room']
            result[f'lesson_{i}_time'] = lesson['time']
    
    with open('schedule.json', 'w', encoding='utf-8') as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    
    status = "завтра" if is_tomorrow else "сегодня"
    print(f"OK: расписание на {status} | уроков: {len(result) - 6}")

if __name__ == '__main__':
    main()
