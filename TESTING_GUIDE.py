#!/usr/bin/env python
"""
FastAPI Security Lab - Part 6: Quick Testing & Verification Script
Шпаргалка по использованию лабораторной
"""

# ============================================================================
# PART 1: ЗАПУСК СЕРВЕРА
# ============================================================================

# В PowerShell:
# cd c:\Users\adile\fastapi-lab
# python -m uvicorn main:app --reload

# Или сразу через Python:
# python main.py

# ============================================================================
# PART 2: ТЕСТИРОВАНИЕ ЗАЩИТЫ ОТ SQL INJECTION
# ============================================================================

"""
УЯЗВИМЫЙ endpoint (только для обучения):
GET /api/vulnerable/users/search?name=' OR 1=1 --

БЕЗОПАСНЫЙ endpoint (SQLModel ORM):
GET /api/users/search?name=Alice
"""

# ============================================================================
# PART 3: ТЕСТИРОВАНИЕ ЗАЩИТЫ ОТ MASS ASSIGNMENT
# ============================================================================

"""
УЯЗВИМЫЙ endpoint (только для обучения):
PUT /api/vulnerable/users/1
{
  "name": "Bob",
  "role": "admin",           # ❌ Будет установлен!
  "hashed_password": "hacked" # ❌ Будет установлен!
}

БЕЗОПАСНЫЙ endpoint (Pydantic extra='forbid'):
PUT /api/users/1
{
  "name": "Bob",
  "email": "bob@mail.com"    # ✅ OK
}

Попытка установить extra field:
{
  "name": "Bob",
  "role": "admin"            # ❌ 422 error - extra field not allowed
}
"""

# ============================================================================
# PART 4: ТЕСТИРОВАНИЕ ЗАЩИТЫ ОТ XSS
# ============================================================================

"""
УЯЗВИМЫЙ endpoint (только для обучения):
POST /api/vulnerable/posts
{
  "title": "Test",
  "content": "<script>alert('xss')</script>",  # ❌ Сохранится как есть
  "author_id": 1
}

БЕЗОПАСНЫЙ endpoint (Bleach sanitization):
POST /api/posts/
{
  "title": "Test",
  "content": "<script>alert('xss')</script>",  # ✅ <script> удалится
  "author_id": 1
}

Response: content будет "alert('xss')"
"""

# ============================================================================
# PART 5: ТЕСТИРОВАНИЕ PASSWORD HASHING & JWT
# ============================================================================

"""
Login и получение JWT:
POST /api/auth/login
{
  "email": "user@mail.com",
  "password": "SecurePass123"  # ✅ Хэшируется bcrypt с 12 раундами
}

Response:
{
  "access_token": "eyJhbGciOiJIUzUxMiIsInR5cCI6IkpXVCJ9...",
  "token_type": "bearer"
}

JWT claims (обязательные):
- "exp": время истечения (15 минут)
- "iat": время создания
- "sub": ID пользователя
- "iss": "fastapi-lab" (issuer)
- "aud": "api-users" (audience)
- "type": "access"
"""

# ============================================================================
# PART 6: ТЕСТИРОВАНИЕ RATE LIMITING (BRUTE FORCE ЗАЩИТА)
# ============================================================================

"""
Login rate limit: 5 попыток в минуту на IP

Попытка 1-5: ✅ 200 OK
Попытка 6+: ❌ 429 Too Many Requests

Это предотвращает атаки на перебор пароля.
"""

# ============================================================================
# PART 7: ТЕСТИРОВАНИЕ SECURITY HEADERS
# ============================================================================

"""
Все endpoints автоматически получают:

X-Frame-Options: DENY
  - Предотвращает Clickjacking атаки

X-Content-Type-Options: nosniff
  - Предотвращает MIME-type sniffing

X-XSS-Protection: 1; mode=block
  - XSS Protection (для старых браузеров)

Strict-Transport-Security: max-age=31536000; includeSubDomains
  - HSTS (Force HTTPS)

Content-Security-Policy: default-src 'self'; ...
  - Строгая политика на загрузку ресурсов

Проверить: curl -I http://localhost:8000/api/users
"""

# ============================================================================
# PART 8: ТЕСТИРОВАНИЕ CORS (CROSS-ORIGIN RESOURCE SHARING)
# ============================================================================

"""
Разрешённые origins (из config.py):
- http://localhost:5173  (Frontend)
- http://localhost:3000  (Dev server)
- https://your-production-domain.com

Попытка доступа с другого origin:
curl http://localhost:8000/api/users -H "Origin: http://evil.com"

Response: ❌ CORS headers не включены в ответ
"""

# ============================================================================
# PART 9: ТЕСТИРОВАНИЕ FILE UPLOAD SECURITY
# ============================================================================

"""
Magic number validation:
POST /api/uploads/avatar

Проверяется:
1. Content-Type header (image/jpeg, image/png, etc.)
2. Magic number (первые bytes файла)
3. Вредоносный контент (<?php, <script>)

✅ .png файл -> OK
❌ php файл переименованный в .png -> REJECTED
❌ exe файл -> REJECTED
❌ php с <? тегом -> REJECTED

Rate limit: 5 загрузок в минуту
"""

# ============================================================================
# PART 10: ТЕСТИРОВАНИЕ CSRF PROTECTION
# ============================================================================

"""
CSRF Token Protection (middleware/csrf.py)

POST, PUT, DELETE, PATCH методы требуют:
1. Cookie: csrf_token=<token>
2. Header: X-CSRF-Token: <token>

Если токены не совпадают:
Response: 403 Forbidden - CSRF token missing or invalid

Примечание: В production это обычно auto-генерируется фронтенд.
"""

# ============================================================================
# PART 11: ТЕСТИРОВАНИЕ ERROR SANITIZATION
# ============================================================================

"""
Production mode (DEBUG=False):
- Database errors скрыты
- Response: 500 Internal Server Error
- Log: (в консоль/файл на сервере)

Debug mode (DEBUG=True):
- Полные stack traces видны
- Response: 500 {error: "Full SQL error text"}

Это предотвращает информационные утечки.
"""

# ============================================================================
# МОДЕЛИ ДАННЫХ И ВАЛИДАЦИЯ
# ============================================================================

"""
Pydantic Models с extra='forbid':

schemas/auth.py:
  - LoginRequest: email + password (мин 6 символов)
  - UserUpdateSafe: name + email (не role, не hashed_password)

schemas/user.py:
  - UserUpdateSafe: whitelist явно указана

models.py:
  - User, Post, APIKey: все с полной валидацией
"""

# ============================================================================
# REQUIREMENTS & DEPENDENCIES
# ============================================================================

"""
Обязательные пакеты для лабораторной:

slowapi              # Rate limiting
bleach               # XSS sanitization
python-magic-bin     # File type detection
passlib[bcrypt]      # Password hashing
python-jose          # JWT tokens
pydantic-settings    # Configuration management
fastapi              # Web framework
sqlmodel             # ORM + Pydantic

Установка:
pip install -r requirements.txt
"""

# ============================================================================
# ПРИМЕРЫ CURL ЗАПРОСОВ
# ============================================================================

"""
1. Create User (регистрация):
curl -X POST http://localhost:8000/api/auth/register \\
  -H "Content-Type: application/json" \\
  -d '{
    "name": "Alice",
    "email": "alice@mail.com",
    "password": "SecurePass123"
  }'

2. Login:
curl -X POST http://localhost:8000/api/auth/login \\
  -H "Content-Type: application/json" \\
  -d '{
    "email": "alice@mail.com",
    "password": "SecurePass123"
  }'

3. Get Token:
TOKEN="eyJhbGciOiJIUzUxMiIsInR5cCI6IkpXVCJ9..."

4. Secure Search (with token):
curl http://localhost:8000/api/users/search?name=Alice \\
  -H "Authorization: Bearer $TOKEN"

5. Update User:
curl -X PUT http://localhost:8000/api/users/1 \\
  -H "Content-Type: application/json" \\
  -H "Authorization: Bearer $TOKEN" \\
  -d '{
    "name": "Alice Updated"
  }'

6. Check Security Headers:
curl -I http://localhost:8000/api/users | grep -E "X-|Content-Security"

7. Test Rate Limit:
for i in {1..6}; do
  curl -X POST http://localhost:8000/api/auth/login \\
    -H "Content-Type: application/json" \\
    -d '{
      "email": "test@mail.com",
      "password": "Pass123"
    }'
done
# 6-й запрос = 429 Too Many Requests
"""

# ============================================================================
# PRODUCTION CHECKLIST
# ============================================================================

"""
Перед продакшеном:

[ ] DEBUG=False в config.py
[ ] SECRET_KEY установлена в ENV переменной
[ ] CORS_ORIGINS содержат только свои домены
[ ] HTTPS redirect включён
[ ] Логирование безопасности настроено (логи всех auth attempts)
[ ] CSRF tokens генерируются правильно
[ ] Rate limits соответствуют требованиям API
[ ] Все зависимости обновлены (pip-audit)
[ ] Код проверен на уязвимости (bandit)
[ ] WAF (Cloudflare/AWS) добавлен перед приложением
[ ] Regular backups настроены
[ ] Monitoring и alerts настроены

Команды:
pip install pip-audit bandit
pip-audit  # Check for vulnerable packages
bandit -r . -f json -o security-report.json  # Scan code
"""

print("✅ FastAPI Security Lab - Part 6 Setup Complete!")
print("\nДокументация: SECURITY_LAB.md")
print("Запуск: python -m uvicorn main:app --reload")
print("Docs: http://localhost:8000/docs")
