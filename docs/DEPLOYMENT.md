# Production Deployment Guide

## 1. Prerequisites
- Docker Engine 24+ and Docker Compose v2
- Domain name pointing to the server (for HTTPS via Let's Encrypt / Certbot)
- Telegram Bot Token from `@BotFather`

## 2. Environment Configuration
1. Copy `.env.example` to `.env`:
   ```bash
   cp .env.example .env
   ```
2. Set strong, unique values for:
   - `DJANGO_SECRET_KEY` (50+ random characters)
   - `DJANGO_DEBUG=False`
   - `DJANGO_ALLOWED_HOSTS=billing.ambagiorgiswater.gov.et`
   - `CSRF_TRUSTED_ORIGINS=https://billing.ambagiorgiswater.gov.et`
   - `DB_PASSWORD` (strong PostgreSQL password)
   - `TELEGRAM_BOT_TOKEN`
   - `SECURE_SSL_REDIRECT=True`, `SESSION_COOKIE_SECURE=True`, `CSRF_COOKIE_SECURE=True` (after TLS is configured)

## 3. Build & Launch Services
```bash
docker compose up -d --build
```
Create the initial Super Administrator:
```bash
docker compose exec web python manage.py createsuperuser
```

## 4. Database Backups
Run manual or cron-scheduled backups using `deploy/backup_db.sh`:
```bash
chmod +x deploy/backup_db.sh
./deploy/backup_db.sh
```
Backups are stored as compressed `.sql.gz` files in `./backups/`.
