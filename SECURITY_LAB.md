# FastAPI Security Lab - Part 6: Backend Security Basics

## 📋 Лабораторная работа по безопасности

Все уязвимости и защиты реализованы в этом проекте согласно Part 6 лабораторной.

### ✅ Реализованная защита:

#### STEP 1: Input Validation & Sanitization

1. **SQL Injection Protection**
   - ✅ Используется SQLModel ORM с параметризованными запросами
   - ✅ Endpoint: `GET /api/users/search?name=Alice`
   - Файл: [routers/users.py](routers/users.py)

2. **NoSQL Injection Prevention**
   - ✅ Strict Pydantic validation в `schemas/auth.py`
   - ✅ `extra='forbid'` запрещает дополнительные поля
   - Файл: [schemas/auth.py](schemas/auth.py)

3. **XSS (Cross-Site Scripting) Protection**
   - ✅ Bleach санитизация HTML в `lib/sanitizer.py`
   - ✅ Автоматическое удаление опасных тегов и скриптов
   - Endpoint: `POST /api/posts/`
   - Файл: [lib/sanitizer.py](lib/sanitizer.py)

4. **Mass Assignment Prevention**
   - ✅ `extra='forbid'` в Pydantic моделях
   - ✅ Явное указание разрешённых полей для обновления
   - Endpoint: `PUT /api/users/{user_id}`
   - Файл: [schemas/user.py](schemas/user.py)

#### STEP 2: Authentication Security

1. **Password Hashing**
   - ✅ Bcrypt с 12 раундами (высокая безопасность)
   - Файл: [auth_utils.py](auth_utils.py)

2. **JWT Security**
   - ✅ Только HS512 алгоритм (блокирует "none" attacks)
   - ✅ Обязательные claims: exp, iat, sub, iss, aud
   - Файл: [jwt_utils.py](jwt_utils.py)

3. **Brute Force Protection**
   - ✅ SlowAPI rate limiting: 5 попыток в минуту на `/api/auth/login`
   - Файл: [lib/rate_limit.py](lib/rate_limit.py)

#### STEP 3: Security Headers & CORS

1. **Security Headers**
   - ✅ X-Frame-Options: DENY (Clickjacking protection)
   - ✅ X-Content-Type-Options: nosniff
   - ✅ X-XSS-Protection: 1; mode=block
   - ✅ Strict-Transport-Security (HSTS)
   - ✅ Content-Security-Policy (CSP)
   - Файл: [middleware/security.py](middleware/security.py)

2. **CORS Lockdown**
   - ✅ Только whitelisted origins
   - ✅ НЕ используется "*" в production
   - Файл: [config.py](config.py)

#### STEP 4: Common Attack Vectors

1. **CSRF Protection**
   - ✅ Middleware для проверки CSRF tokens
   - Файл: [middleware/csrf.py](middleware/csrf.py)

2. **Rate Limiting**
   - ✅ Tiered limits на разные endpoints
   - ✅ Защита от API abuse
   - Файл: [lib/rate_limit.py](lib/rate_limit.py)

3. **Error Information Leakage**
   - ✅ Production: generic "Internal Server Error"
   - ✅ Debug mode: подробные ошибки
   - Файл: [main.py](main.py)

4. **File Upload Security**
   - ✅ Magic number validation (воех не только расширение)
   - ✅ MIME type проверка
   - ✅ Сканирование на вредоносный код (PHP, JavaScript)
   - Файл: [validators.py](validators.py)

---

## 🔐 Уязвимые Endpoints (для обучения)

Эти endpoints содержат намеренные уязвимости для демонстрации:

```bash
# ❌ SQL INJECTION - будет перехвачен роутером vulnerable
http GET :3000/api/vulnerable/users/search name=="' OR 1=1 --"

# ❌ MASS ASSIGNMENT - будет перехвачен роутером vulnerable
http PUT :3000/api/vulnerable/users/2 name="Bob" role="admin"

# ❌ XSS INJECTION - будет перехвачен роутером vulnerable
http POST :3000/api/vulnerable/posts \
  title="test" \
  content="<script>alert('xss')</script>" \
  author_id:=1
```

---

## ✅ Безопасные Endpoints

```bash
# SECURE: Поиск пользователей (защищён от SQL Injection)
http GET :3000/api/users/search name=="Alice"

# SECURE: Обновление пользователя (защищён от mass assignment)
http PUT :3000/api/users/1 name="New Name" email="new@mail.com"
# ❌ Это будет отклонено (extra field):
http PUT :3000/api/users/1 name="Test" role="admin"

# SECURE: Создание поста (защищён от XSS)
http POST :3000/api/posts/ \
  title="My Post" \
  content="<script>alert('xss')</script>" \
  author_id:=1
# Content будет санитизирован: <script> удалится

# SECURE: Загрузка файла (magic number validation)
http -f POST :3000/api/uploads/avatar file@./image.png

# SECURE: Вход (rate limited 5/minute)
http POST :3000/api/auth/login email="user@mail.com" password="Pass123"
```

---

## 🧪 Testing Security

### 1. SQL Injection Test
```bash
# Должно вернуть пусто или ошибку
curl "http://localhost:8000/api/users/search?name=test%27%20OR%201=1%20--"
```

### 2. Mass Assignment Test
```bash
# 422 Unprocessable Entity (extra field rejected)
curl -X PUT http://localhost:8000/api/users/1 \
  -H "Content-Type: application/json" \
  -d '{"name": "Test", "role": "admin"}'
```

### 3. XSS Test
```bash
# <script> будет удалён
curl -X POST http://localhost:8000/api/posts/ \
  -H "Content-Type: application/json" \
  -d '{
    "title": "Test",
    "content": "<script>alert(\"xss\")</script>Test",
    "author_id": 1
  }'
```

### 4. Rate Limit Test
```bash
# 6-й запрос вернёт 429 Too Many Requests
for i in {1..6}; do
  curl -X POST http://localhost:8000/api/auth/login \
    -H "Content-Type: application/json" \
    -d '{"email": "test@mail.com", "password": "Pass123"}'
done
```

### 5. Security Headers Check
```bash
# Проверить наличие защитных headers
curl -I http://localhost:8000/api/users | grep -E "X-Frame|X-Content|CSP"
```

### 6. CORS Test
```bash
# Должно быть отклонено (unknown origin)
curl http://localhost:8000/api/users \
  -H "Origin: http://evil.com"
```

---

## 📦 Dependencies

Все зависимости уже в `requirements.txt`:

```
slowapi              # Rate limiting
bleach               # XSS sanitization
python-magic-bin     # File type detection (Windows)
```

---

## 🚀 Запуск

```bash
# Установить зависимости
pip install -r requirements.txt

# Запустить сервер
uvicorn main:app --reload

# Посетить документацию
http://localhost:8000/docs
```

---

## 🔧 Конфигурация

### config.py
- `DEBUG`: Toggle детальных ошибок
- `CORS_ORIGINS`: Whitelisted domains
- `SECRET_KEY`: JWT signing key

### auth_utils.py
- `bcrypt__rounds=12`: Password hashing strength
- `check_password_strength()`: Custom validation rules

### jwt_utils.py
- `algorithm="HS512"`: Only this algorithm accepted
- `require: ["exp", "iat", "sub"]`: Mandatory claims

---

## ⚠️ Production Checklist

- [ ] DEBUG=False в production
- [ ] SECRET_KEY установлена из environment
- [ ] CORS_ORIGINS точно настроены
- [ ] HTTPS включён
- [ ] Логирование безопасности настроено
- [ ] WAF (Cloudflare/AWS WAF) добавлен
- [ ] Регулярный audit с `pip-audit` и `bandit`

```bash
# Проверить vulnerable dependencies
pip install pip-audit
pip-audit

# Проверить код на security issues
pip install bandit
bandit -r . -f json -o security-report.json
```

---

## 📚 References

- [OWASP Top 10](https://owasp.org/www-project-top-ten/)
- [FastAPI Security](https://fastapi.tiangolo.com/advanced/security/)
- [Passlib Documentation](https://passlib.readthedocs.io/)
- [Python-Jose JWT](https://python-jose.readthedocs.io/)
