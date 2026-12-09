import requests, csv, json, io, re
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
SWITCH_HOUR = 15

def parse_lesson(raw):
    raw = raw.strip()
    if not raw: return None
    parts = raw.split(); subject = parts[0]
    if subject.isdigit() and len(parts) > 1: subject = parts[1]
    m = re.search(r'\b(\d{3})\b', raw)
    room = m.group(1) if m else ''
    return {'subject': subject, 'room': room}

def extract(rows):
    hi = ci = None
    for i, row in enumerate(rows):
        if MY_CLASS in row: hi, ci = i, row.index(MY_CLASS); break
    if hi is None: return []
    out = []
    for row in rows[hi+1:]:
        if len(row) <= ci: continue
        ls = parse_lesson(row[ci])
        if ls:
            ls['number'] = row[0].strip(); ls['time'] = row[1].strip() if len(row) > 1 else ''
            out.append(ls)
    return out

def row_text(ls):
    return f"{ls['number']}. {ls['subject']}" + (f" каб. {ls['room']}" if ls['room'] else '') + (f" {ls['time']}" if ls['time'] else '')

def build(lessons):
    o = {'date': 'расписание 10 и', 'lesson_count': str(len(lessons))}
    for i, l in enumerate(lessons, 1):
        o[f'lesson_{i}_number'] = l['number']; o[f'lesson_{i}_subject'] = l['subject']
        o[f'lesson_{i}_room'] = l['room']; o[f'lesson_{i}_time'] = l['time']
    return o

def main():
    now = datetime.now(TZ)
    target = now + timedelta(days=1) if now.hour >= SWITCH_HOUR else now
    wd = target.weekday()
    if wd not in SHEET_IDS:
        result = build([])
    else:
        url = f'https://docs.google.com/spreadsheets/d/{SHEET_IDS[wd]}/export?format=csv'
        rows = list(csv.reader(io.StringIO(requests.get(url).text)))
        result = build(extract(rows))
    with open('schedule.json', 'w', encoding='utf-8') as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    print('OK')

if __name__ == '__main__':
    main()

if __name__ == '__main__':
    main()
