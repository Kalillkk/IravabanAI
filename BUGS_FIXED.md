# 🐛 BUGS FIXED — Iravaban AI v2.1.0

## BACKEND — server.js

### 🔴 CRITICAL
1. **`flitt-payment.js` не был импортирован** — checkout endpoint возвращал заглушку `/payment-demo`.
   Теперь: `require('./flitt-payment')` подключён, реальный платёж через Flitt работает.

2. **Shell Injection (security)** — `exec(\`python3 fast_rag.py "${userQuery}"\`)` позволяло
   выполнить любую команду через спец-символы в запросе пользователя.
   Исправлено: заменено на `spawn('python3', [FAST_RAG, query])` — аргументы не проходят через shell.

3. **Неправильные пути к Python-скриптам** — `'../parser/fast_rag.py'` — относительный путь
   ломается на Render.com в зависимости от CWD.
   Исправлено: `path.join(__dirname, '..', 'parser', 'fast_rag.py')` — абсолютный путь.

### 🟡 MEDIUM
4. **`require('child_process')` внутри async функции** — вызывался при каждом запросе.
   Перенесён на верхний уровень.

5. **Язык не учитывался в системном промпте** — `language` параметр принимался, но промпт
   был всегда на русском. Добавлены отдельные системные промпты для `ru`, `hy`, `en`.

6. **Нет обработки HTTP ошибок OpenRouter** — если API вернул 4xx/5xx, код падал молча.
   Добавлена проверка `if (!apiRes.ok)` с логированием.

---

## BACKEND — flitt-payment.js

### 🔴 CRITICAL
7. **Неправильный алгоритм подписи Fondy/Flitt** — код делал `key=val|key=val|...|SECRET`
   но правильный алгоритм: `SHA1( SECRET|val1|val2|... )` (только значения, отсортированные по ключу).
   Все платежи завершались ошибкой подписи. Исправлено.

---

## BACKEND — package.json

### 🟡 MEDIUM
8. **Нет поля `engines`** — Render мог запустить Node < 18, где нет встроенного `fetch`.
   Добавлено: `"engines": { "node": ">=18.0.0" }`.

---

## PARSER — parser.py

### 🔴 CRITICAL
9. **`urljoin` не импортирован на уровне модуля** — в `parse_general()` используется
   `urljoin(url, href)`, но импорт был `from urllib.parse import urlparse` только внутри
   цикла, без `urljoin`. Это вызывало `NameError` при каждом запуске парсера.
   Исправлено: `from urllib.parse import urljoin, urlparse` — в начале файла.

---

## PARSER — fast_rag.py

### 🔴 CRITICAL
10. **`--rebuild` флаг не был реализован** — `parser.py` вызывал `fast_rag.py --rebuild`
    для перестройки FAISS индекса, но `fast_rag.py` обрабатывал `--rebuild` как поисковый
    запрос, возвращая `[]`. Индекс никогда не обновлялся.
    Исправлено: добавлен метод `rebuild()` и обработчик `if sys.argv[1] == '--rebuild'`.

---

## FRONTEND — script.js

### 🔴 CRITICAL
11. **Google Client ID закомментирован** — `// client_id: ''` означало, что Google Login
    был полностью сломан. Добавлена переменная `GOOGLE_CLIENT_ID` с ясным комментарием,
    где взять ID (`console.cloud.google.com`).

12. **Роль `'ai'` вместо `'assistant'`** — при отправке истории на бэкенд, OpenRouter
    получал `role: 'ai'` что нарушает OpenAI-стандарт и вызывает ошибку API.
    Исправлено: перед отправкой `'ai'` конвертируется в `'assistant'`. В localStorage
    по-прежнему хранится `'ai'` для работы UI.

---

## FRONTEND — index.html

### 🔴 CRITICAL
13. **`script.js` не подключён** — старый `index.html` содержал inline JS без sidebar и
    полноценного UI. `script.js` с полным функционалом вообще не вызывался.
    Исправлено: создан новый полноценный `index.html` со всем UI + `<script src="script.js">`.

---

## DEPLOY

- Добавлен `render.yaml` с правильными настройками для Render.com
- `rootDir: backend` — чтобы Render запускал `npm install` из папки `backend/`
- `NODE_VERSION: 18.20.0` — фиксируем нужную версию Node

---

## Что нужно сделать вручную после деплоя:
1. **Google Client ID** — вставить в `frontend/script.js` переменную `GOOGLE_CLIENT_ID`
2. **Render Environment Variables** — установить в Dashboard:
   - `OPENROUTER_API_KEY` — ключ от OpenRouter
   - `FLITT_MERCHANT_ID` — ваш merchant ID Flitt
   - `FLITT_SECRET_KEY` — секретный ключ Flitt
