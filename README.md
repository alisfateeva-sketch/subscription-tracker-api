Трекер подписок и расходов (subscription-tracker-api)

Курсовая работа по дисциплине «Введение в DevOps» (НИУ МЭИ, ИВТИ, кафедра ВМСС).
Автор: Фатеева Алиса, группа А-09-24.

О чём проект

Небольшое веб-приложение и REST API на Python + FastAPI, которое помогает вести учёт регулярных подписок (музыка, кино, связь, облако, спорт и т.д.) и понимать, сколько денег на них уходит.
Что умеет:
• Добавлять, редактировать и удалять подписки с разной периодичностью списания (раз в неделю, раз в две недели, раз в месяц, раз в год).
• Делить подписки на обязательные и дополнительные (те, от которых можно отказаться при нехватке бюджета).
• Создавать свои категории и фильтровать список по ним.
• Считать общие траты за месяц, прогноз на год, сумму возможной экономии и ближайшие списания на 7 дней вперёд.
• Показывать расписание платежей в календаре и графики расходов прямо в браузере.

Ссылки

• Документация API (Swagger UI): https://alisfateeva-sketch.github.io/subscription-tracker-api/
• Docker-образ в GHCR: ghcr.io/alisfateeva-sketch/subscription-tracker-api:latest

Как запустить локально (через Python)

1. Клонируем репозиторий и заходим в папку:bash
git clone https://github.com/alisfateeva-sketch/subscription-tracker-api.git
cd subscription-tracker-api
Используйте код с осторожностью.
2. Создаём виртуальное окружение и ставим зависимости:bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
Используйте код с осторожностью.
3. Запускаем сервер:bash
uvicorn app.main:app --reload
Используйте код с осторожностью.
4. Открываем в браузере:
	• Веб-интерфейс: http://127.0.0.1:8000
	• Интерактивный Swagger: http://127.0.0.1:8000/docs

Как запустить через Docker

Можно скачать готовый образ из GitHub Container Registry без ручной сборки:
bash
docker run -d -p 8000:8000 ghcr.io/alisfateeva-sketch/subscription-tracker-api:latest
Используйте код с осторожностью.

Автотесты и CI/CD

Запуск тестов локально:
bash
pytest -v
Используйте код с осторожностью.
В репозитории настроены два пайплайна в .github/workflows:
• tests.yml — прогоняет тесты на pytest при каждом Pull Request и push в main.
• deploy.yml — обновляет Swagger UI на GitHub Pages и собирает свежий Docker-образ в ghcr.io.