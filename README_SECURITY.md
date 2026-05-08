# 🚀 FastAPI Security Lab - Part 6 Quick Start

## ⚡ Быстрый Старт (5 минут)

### 1️⃣ Установить зависимости
```bash
cd c:\Users\adile\fastapi-lab
pip install -r requirements.txt
```

### 2️⃣ Запустить сервер
```bash
python -m uvicorn main:app --reload
```

Сервер будет доступен на `http://localhost:8000`

### 3️⃣ Посетить документацию
```
http://localhost:8000/docs  # Swagger UI
http://localhost:8000/redoc # ReDoc
```

---

## 📚 Файлы для изучения

### Главные файлы безопасности:

1. **auth_utils.py** - Bcrypt хеширование пароля
2. **jwt_utils.py** - JWT с HS512 алгоритмом
3. **validators.py** - Magic number validation файлов
4. **config.py** - DEBUG режим, CORS, SECRET_KEY

### Роутеры (endpoints):

1. **routers/vulnerable.py** - Уязвимые endpoints для обучения
2. **routers/users.py** - Безопасные endpoints с SQLModel ORM
3. **routers/posts.py** - XSS защита через Bleach
4. **routers/auth.py** - Rate limiting 5/minute
5. **routers/uploads.py** - File upload с magic number validation

### Middleware & Libraries:

1. **middleware/security.py** - Security Headers (X-Frame, CSP, HSTS)
2. **middleware/csrf.py** - CSRF Token validation
3. **lib/sanitizer.py** - HTML/text sanitization
4. **lib/rate_limit.py** - SlowAPI limiter config

### Schemas (валидация):

1. **schemas/auth.py** - LoginRequest, LoginResponse
2. **schemas/user.py** - UserUpdateSafe (fieldwhitelisting)

---

## 🧪 Примеры тестирования

### ✅ Безопасные endpoints

```bash
# Поиск пользователей (SQL Injection protection)
curl "http://localhost:8000/api/users/search?name=Alice"

# Создание поста (XSS protection)
curl -X POST http://localhost:8000/api/posts/ \
  -H "Content-Type: application/json" \
  -d '{
    "title": "Test",
    "content": "<script>alert(1)</script>",
    "author_id": 1
  }'
# Content будет санитизирован!

# Обновление пользователя (Mass assignment protection)
curl -X PUT http://localhost:8000/api/users/1 \
  -H "Content-Type: application/json" \
  -d '{"name": "New Name", "role": "admin"}'
# Role не обновится! 422 error

# Вход (Rate limited 5/min)
curl -X POST http://localhost:8000/api/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email": "u@m.com", "password": "Pass123"}'
```

### ❌ Уязвимые endpoints (только для обучения)

Все они в `routers/vulnerable.py` и помечены как VULNERABLE.

```bash
# SQL Injection demo
curl "http://localhost:8000/api/vulnerable/users/search?name=' OR 1=1 --"

# Mass assignment demo
curl -X PUT http://localhost:8000/api/vulnerable/users/1 \
  -d '{"name": "Test", "role": "admin"}'

# XSS demo
curl -X POST http://localhost:8000/api/vulnerable/posts \
  -d '{"title":"t","content":"<script>alert(1)</script>","author_id":1}'
```

---

## 📋 Структура проекта

```
fastapi-lab/
├── 📄 main.py                    # Main app (updated with middleware)
├── 🔐 auth_utils.py              # Bcrypt hashing (12 rounds)
├── 🔑 jwt_utils.py               # JWT (HS512 only)
├── ✅ validators.py              # File validation
├── ⚙️ config.py                  # Configuration
├── 📊 models.py                  # Database models
│
├── 🛣️ routers/
│   ├── users.py                  # Secure endpoints
│   ├── auth.py                   # Login (rate limited)
│   ├── posts.py                  # XSS sanitized
│   ├── uploads.py                # File upload validation
│   ├── vulnerable.py            # Demo vulnerabilities
│   └── oauth.py                  # OAuth2
│
├── 🛡️ middleware/
│   ├── security.py               # Security headers
│   └── csrf.py                   # CSRF tokens
│
├── 📦 lib/
│   ├── sanitizer.py              # Bleach sanitization
│   └── rate_limit.py             # SlowAPI limiter
│
├── 📊 schemas/
│   ├── auth.py                   # Login schemas
│   └── user.py                   # User validation
│
├── 📚 SECURITY_LAB.md            # Full documentation
├── 🧪 TESTING_GUIDE.py           # Testing examples
├── 📝 CHANGES.md                 # Detailed change log
├── 📖 README.md                  # (This file)
└── 📋 requirements.txt           # Dependencies
```

---

## 🔐 Реализованные защиты

| Attack | Prevention | File |
|--------|-----------|------|
| SQL Injection | SQLModel ORM | routers/users.py |
| Mass Assignment | extra='forbid' | schemas/user.py |
| XSS | Bleach HTML sanitization | lib/sanitizer.py |
| Brute Force | SlowAPI rate limiting | lib/rate_limit.py |
| CSRF | Token validation | middleware/csrf.py |
| Weak Passwords | Bcrypt 12 rounds | auth_utils.py |
| Algorithm Confusion | HS512 only | jwt_utils.py |
| Clickjacking | X-Frame-Options | middleware/security.py |
| MIME Sniffing | X-Content-Type | middleware/security.py |
| File Upload Attack | Magic numbers | validators.py |

---

## 🎯 Key Features

### 🔒 Security
- ✅ Bcrypt password hashing (12 rounds)
- ✅ JWT with HS512 algorithm
- ✅ Rate limiting on authentication
- ✅ XSS sanitization via Bleach
- ✅ CSRF token validation
- ✅ Security headers middleware
- ✅ File upload validation
- ✅ Mass assignment prevention

### 🎁 Convenience
- ✅ Auto-generated API docs (/docs)
- ✅ CORS configured
- ✅ Exception handlers
- ✅ Error sanitization
- ✅ Debug mode toggle

### 📊 Testing
- ✅ Vulnerable endpoints for learning
- ✅ Secure endpoints for production
- ✅ Testing guide with examples
- ✅ Curl commands for manual testing

---

## 🚀 Environment Variables

Создайте `.env` файл:

```env
# Database
DATABASE_URL=postgresql://user:pass@localhost:5432/dbname

# Security
SECRET_KEY=your-super-secret-key-change-in-production
DEBUG=False

# OAuth (optional)
GOOGLE_CLIENT_ID=your-client-id
GOOGLE_CLIENT_SECRET=your-secret

# CORS
CORS_ORIGINS=["http://localhost:5173", "http://localhost:3000"]
```

---

## 📡 Endpoints Summary

### Authentication
```
POST /api/auth/login              # Login (5/min)
POST /api/auth/register           # Register
POST /api/auth/oauth/google       # OAuth2
```

### Users
```
GET /api/users                    # List all (30/min)
GET /api/users/search?name=       # Search (20/min, SQL safe)
GET /api/users/{id}              # Get one (50/min)
PUT /api/users/{id}              # Update (10/min, mass assignment safe)
DELETE /api/users/{id}           # Delete (5/min)
```

### Posts
```
GET /api/posts                   # List posts
POST /api/posts/                 # Create (XSS safe)
```

### Uploads
```
POST /api/uploads/avatar         # Upload (5/min, magic number validated)
```

### Status
```
GET /                            # Health check
GET /api/status                  # API status
```

---

## 🧪 Testing Commands

### Check Security Headers
```bash
curl -I http://localhost:8000/api/users
```

### Test SQL Injection Prevention
```bash
curl "http://localhost:8000/api/users/search?name=' OR 1=1 --"
```

### Test Mass Assignment Prevention
```bash
curl -X PUT http://localhost:8000/api/users/1 \
  -H "Content-Type: application/json" \
  -d '{"name":"Test","role":"admin"}'
# Should return 422
```

### Test Rate Limiting
```bash
for i in {1..6}; do
  curl -X POST http://localhost:8000/api/auth/login \
    -H "Content-Type: application/json" \
    -d '{"email":"x@x.com","password":"Pass123"}'
done
# 6th request = 429
```

---

## 🐛 Troubleshooting

### Issue: Port already in use
```bash
# Change port
python -m uvicorn main:app --reload --port 8001
```

### Issue: Database connection error
```bash
# Check DATABASE_URL in config.py
# Make sure PostgreSQL is running
```

### Issue: Dependencies not installing
```bash
# Update pip first
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### Issue: CORS blocking requests
```bash
# Check CORS_ORIGINS in config.py
# Add your frontend origin
```

---

## 📚 Learning Resources

- [OWASP Top 10](https://owasp.org/www-project-top-ten/)
- [FastAPI Security](https://fastapi.tiangolo.com/advanced/security/)
- [NIST Cybersecurity](https://csrc.nist.gov/)
- [CWE Top 25](https://cwe.mitre.org/top25/)

---

## 📖 More Documentation

- **SECURITY_LAB.md** - Полная техническая документация
- **TESTING_GUIDE.py** - Подробные примеры тестирования
- **CHANGES.md** - Детальный отчёт о всех изменениях

---

## ✅ Checklist перед запуском

- [ ] Все зависимости установлены (`pip install -r requirements.txt`)
- [ ] PostgreSQL работает (или используется SQLite)
- [ ] PORT 8000 свободен
- [ ] .env файл создан (если нужен)
- [ ] Можете посетить http://localhost:8000/docs

---

## 🎉 Ready to Go!

```bash
# Start server
python -m uvicorn main:app --reload

# Visit documentation
# http://localhost:8000/docs
```

**Вы готовы!")
