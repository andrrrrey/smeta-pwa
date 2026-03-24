# Смета AI

## Структура проекта

```
smeta/
├── main.py           ← FastAPI бэкенд
├── requirements.txt
└── static/
    ├── index.html    ← Интерфейс
    ├── style.css     ← Стили
    └── app.js        ← Логика фронтенда
```

## Установка и запуск

```bash
cd smeta

# Установить зависимости
pip install -r requirements.txt

# Вставить API ключ в main.py — строка:
# ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
# Заменить "" на "sk-ant-ВАШ_КЛЮЧ"

# Запустить
uvicorn main:app --reload
```

Открыть в браузере: http://localhost:8000

## Деплой на сервер (Render / Railway / VPS)

```bash
# Переменная окружения вместо хардкода:
export ANTHROPIC_API_KEY=sk-ant-...
uvicorn main:app --host 0.0.0.0 --port 8000
```
