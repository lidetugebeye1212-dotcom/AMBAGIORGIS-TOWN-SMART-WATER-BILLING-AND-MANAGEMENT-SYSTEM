# Ambagiorgis Town Smart Water Billing and Management System

A modular **Django + PostgreSQL + React (Vite) + Telegram Bot** system for **Ambagiorgis Town Water Office, Ethiopia**.

## Project Structure
- `backend/` — Django 6 + Django REST Framework + Celery + `python-telegram-bot`
- `frontend/` — React + Vite staff administration dashboard (connects to `/api/v1/`)
- `deploy/` — Nginx reverse-proxy config and PostgreSQL backup script
- `docs/` — Architecture, ER diagram, API reference, Deployment guide, and Business questions
<!-- docker compose exec web python manage.py seed_sample_data -->
<!-- http://localhost?utm_source=chatgpt.com
http://localhost/admin/?utm_source=chatgpt.com
http://localhost/api/v1/?utm_source=chatgpt.com -->
<!-- Task	Command
Check running containers	docker compose ps
View all logs	docker compose logs -f
View Django logs	docker compose logs -f web
Stop containers	docker compose down
Restart containers	docker compose restart
Rebuild after code changes	docker compose up -d --build
Check database migrations	docker compose exec web python manage.py showmigrations -->
## Quick Local Development

### 1. Backend (Django)
```bash
cd backend
pip install -r requirements.txt
# For quick local testing without PostgreSQL:
# set USE_SQLITE_FOR_DEV=True and DJANGO_DEBUG=True
python manage.py migrate
python manage.py seed_sample_data
python manage.py test tests
python manage.py runserver
```usernamehp lidetu@ password
   Task	Command
   Apply migrations	docker compose exec web python manage.py migrate
   Create migrations	docker compose exec web python manage.py makemigrations
   Seed sample data	docker compose exec web python manage.py seed_sample_data
   Create superuser	docker compose exec web python manage.py createsuperuser
   Check migrations	docker compose exec web python manage.py showmigrations
   Django system check	docker compose exec web python manage.py check
### 2. Frontend (React + Vite)
```bash
cd frontend
npm install
npm run dev
```
The Vite dev server runs at `http://localhost:5173` and proxies `/api` and `/reports` requests to Django at `http://127.0.0.1:8000`.

### 3. Telegram Bot
```bash
cd backend
python manage.py run_telegram_bot
```
the got BAD /Gateway  nignx  error 
1,docker compose restart nginx
