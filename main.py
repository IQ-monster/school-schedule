import requests
import csv
import json
import io

# ВСТАВЬ СЮДА ССЫЛКУ ИЗ ШАГА 1
SHEET_URL = "https://docs.google.com/spreadsheets/d/1cHJdyoYvdI5RQAXeW3QCF5clT3MrhAVwnCIJJVQ-R1I/export?format=csv"

def main():
    # Забираем данные из Google Таблицы
    response = requests.get(SHEET_URL)
    text = response.text
    
    # Читаем CSV
    reader = csv.reader(io.StringIO(text))
    
    data = []
    for row in reader:
        # Убираем полностью пустые строки
        if any(cell.strip() for cell in row):
            data.append(row)
    
    # Сохраняем всё в удобный JSON-файл
    with open('schedule.json', 'w', encoding='utf-8') as f:
        json.dump({"schedule": data}, f, ensure_ascii=False, indent=2)
    print("Расписание обновлено!")

if __name__ == "__main__":
    main()
