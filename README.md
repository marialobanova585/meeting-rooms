# Вариант 2. «Переговорная на двоих»

Сервис бронирования переговорных комнат на FastAPI.

## Установка

Нужен Python 3.12.

python -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements-dev.txt
## Запуск

python -m uvicorn app:app


Сервис читает начальные данные из `examples/config.json`. Другой файл можно указать через переменную `APP_CONFIG`.

## Тесты и линтер

python -m pytest -q
ruff check .


## Примеры запросов

Запускайте на только что запущенном сервере. Ключ `-i` показывает статус ответа.

1. Начальное состояние:
   `curl -i http://127.0.0.1:8000/state`
   Ответ: статус 200, тело `{"active_ids":[]}`

2. Забронировать комнату A с 10 до 12:
   `curl -i -X POST http://127.0.0.1:8000/bookings -H "Content-Type: application/json" -d '{"id":"b1","room":"A","start":10,"end":12}'`
   Ответ: статус 201, тело `{"id":"b1"}`

3. Пересекающаяся бронь A с 11 до 12:
   `curl -i -X POST http://127.0.0.1:8000/bookings -H "Content-Type: application/json" -d '{"id":"b2","room":"A","start":11,"end":12}'`
   Ответ: статус 409, тело `{"detail":"overlap"}`

4. Бронь сразу после первой, A с 12 до 13:
   `curl -i -X POST http://127.0.0.1:8000/bookings -H "Content-Type: application/json" -d '{"id":"b3","room":"A","start":12,"end":13}'`
   Ответ: статус 201, тело `{"id":"b3"}`

5. Отменить первую бронь:
   `curl -i -X DELETE http://127.0.0.1:8000/bookings/b1`
   Ответ: статус 204, тело пустое

6. Состояние:
   `curl -i http://127.0.0.1:8000/state`
   Ответ: статус 200, тело `{"active_ids":["b3"]}`

## GitHub Actions (один pull request)

- Запуск с ошибкой: https://github.com/marialobanova585/meeting-rooms/actions/runs/49157514946/job/151218392166?pr=1

- Запуск после исправления: https://github.com/marialobanova585/meeting-rooms/actions/runs/49157936717/job/151219749823?pr=1
