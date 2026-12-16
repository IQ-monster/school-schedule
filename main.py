import requests
import csv
import json
import io
import re
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

# Таблицы по дням недели: 0 = понедельник ... 4 = пятница
SHEET_IDS = {
    0: '1VofWY1vYGFHP-KGirs-0C84YOACDfp_rWkhJJP3Hpls',
    1: '16a3BJvbLhm6NrzutUCxc7XpSODV2LY9RtpcHafNtQlo',
    2: '1cHJdyoYvdI5RQAXeW3QCF5clT3MrhAVwnCIJJVQ-R1I',
    3: '1xSsWrXRtkI22AmsCN8BGro-aJQuoQXb0C3mPGIeBlzY',
    4: '1OsxZ-wXKNwZzb9SYNsoboAWiYS0fp9QlM89ZoP6WA24',
}

MY_CLASS = '10 и'
TZ = ZoneInfo('Asia/Yekaterinburg')
SWITCH_HOUR = 15

MONTHS = ['января', 'февраля', 'марта', 'апреля', 'мая', 'июня',
          'июля', 'августа', 'сентября', 'октября', 'ноября', 'декабря']
WEEKDAYS = ['понедельник', 'вторник', 'среда', 'четверг',
            'пятница', 'суббота', 'воскресенье']

ROOM_RE = re.compile(r'\d{3}')
CLASS_TOKEN = re.compile(r'^\s*\d{1,2}\s*[а-яё]\s*$', re.I)
SHIFT_RE = re.compile(r'сме', re.I)
REMOTE_RE = re.compile(r'\(\s*[ДдDd]\s*\)|дистан|(?<=\s)[Дд]\s*$', re.I)
REMOTE_MARK = re.compile(r'\(\s*[ДдDd]\s*\)|(?<=\s)[Дд]\s*$', re.I)


def sheet_url(sheet_id):
    return 'https://docs.google.com/spreadsheets/d/%s/export?format=csv' % sheet_id


def clean_teacher(text):
    t = ROOM_RE.sub(' ', text or '')
    t = re.sub(r'^[^А-Яа-яЁё]+', '', t.strip())
    return re.sub(r'\s+', ' ', t).strip()


def surname(text):
    t = clean_teacher(text)
    if not t:
        return ''
    return re.sub(r'[^А-Яа-яЁё-]', '', t.split(' ')[0])


def is_header_row(row):
    cells = [(c or '').strip() for c in row]
    if SHIFT_RE.search(' '.join(cells)):
        return True
    if MY_CLASS in cells:
        return True
    tokens = sum(1 for c in cells if CLASS_TOKEN.match(c))
    return tokens >= 3


def parse_lesson(raw):
    raw = re.sub(r'\s+', ' ', (raw or '')).strip()
    remote = bool(REMOTE_RE.search(raw))

    first = ROOM_RE.search(raw)
    head = raw[:first.start()].strip() if first else ''
    if not head:
        words = [w for w in raw.split(' ') if not ROOM_RE.fullmatch(w)]
        head = words[0] if words else (raw.split(' ')[0] if raw else '')
    subject = head if len(head) <= 28 else head.split(' ')[0]

    rooms = []
    teachers = []

    if '/' in raw:
        for seg in raw.split('/'):
            seg = seg.strip()
            if not seg:
                continue
            m = ROOM_RE.search(seg)
            if m:
                if m.group() not in rooms:
                    rooms.append(m.group())
                teachers.append(surname(seg.replace(m.group(), ' ')))
            elif teachers:
                extra = surname(seg)
                if extra:
                    teachers[-1] = (teachers[-1] + ' / ' + extra).strip(' /')

    if not rooms:
        found = ROOM_RE.findall(raw)
        rooms = list(dict.fromkeys(found))
        rest = raw
        for r in rooms:
            rest = rest.replace(r, ' ')
        rest = clean_teacher(rest.replace(subject, ' '))
        teachers = [surname(rest)] if rest else []

    if remote:
        rooms = []

    subject = REMOTE_MARK.sub('', subject)
    subject = re.sub(r'\s+', ' ', subject).strip() or 'урок'
    teachers = [t for t in teachers if t]

    return {
        'subject': subject,
        'room': ' / '.join(rooms),
        'teacher': ' / '.join(teachers),
        'remote': remote,
        'raw': raw,
    }


def extract_lessons(rows):
    header_i = None
    col = None
    for i, row in enumerate(rows):
        cells = [(c or '').strip() for c in row]
        if MY_CLASS in cells:
            header_i = i
            col = cells.index(MY_CLASS)
            break
    if header_i is None:
        print('Класс %s не найден в таблице' % MY_CLASS)
        return []

    lessons = []
    prev = None
    for row in rows[header_i + 1:]:
        if is_header_row(row):
            break
        num = (row[0] or '').strip() if row else ''
        if num == '0':
            break
        if num.isdigit():
            n = int(num)
            if prev is not None and n < prev:
                break
            prev = n
        cell = (row[col] or '').strip() if len(row) > col else ''
        if not cell:
            continue
        info = parse_lesson(cell)
        lessons.append({
            'number': num,
            'subject': info['subject'],
            'room': info['room'],
            'teacher': info['teacher'],
            'raw': info['raw'],
            'remote': info['remote'],
            'time': (row[1] or '').strip() if len(row) > 1 else '',
        })
    return lessons


def main():
    now = datetime.now(TZ)
    if now.hour >= SWITCH_HOUR:
        target = now + timedelta(days=1)
        is_tomorrow = True
    else:
        target = now
        is_tomorrow = False

    d = target.date()
    date_str = '%s %d %s %d года' % (
        WEEKDAYS[d.weekday()], d.day, MONTHS[d.month - 1], d.year)

    result = {
        'date': date_str,
        'date_iso': d.isoformat(),
        'day_name': WEEKDAYS[d.weekday()],
        'class': MY_CLASS,
        'is_tomorrow': is_tomorrow,
        'is_weekend': d.weekday() >= 5,
        'message': '',
        'updated': now.strftime('%H:%M'),
        'lessons': [],
    }

    if d.weekday() >= 5:
        prefix = 'Завтра ' if is_tomorrow else 'Сегодня '
        result['message'] = prefix + WEEKDAYS[d.weekday()] + ' 🎉'
    else:
        r = requests.get(sheet_url(SHEET_IDS[d.weekday()]), timeout=30)
        r.raise_for_status()
        r.encoding = 'utf-8'
        rows = list(csv.reader(io.StringIO(r.text)))
        result['lessons'] = extract_lessons(rows)

    result['lesson_count'] = len(result['lessons'])

    with open('schedule.json', 'w', encoding='utf-8') as f:
        json.dump(result, f, ensure_ascii=False, indent=2)

    with_t = sum(1 for l in result['lessons'] if l['teacher'])
    print('OK %s | уроков %d | с фамилиями %d' %
          (date_str, len(result['lessons']), with_t))


if __name__ == '__main__':
    main()
