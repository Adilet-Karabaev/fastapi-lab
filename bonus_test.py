import requests
from time import sleep

base='http://127.0.0.1:8000'

print('register weak password')
r=requests.post(base+'/api/auth/register', json={'name':'A','email':'a@test.com','password':'password'})
print(r.status_code, r.json())

print('register strong password')
r=requests.post(base+'/api/auth/register', json={'name':'A','email':'a1@test.com','password':'correct-horse-battery-staple'})
print(r.status_code, r.json())

print('login fail attempt')
r=requests.post(base+'/api/auth/login', json={'email':'a1@test.com','password':'wrong'})
print(r.status_code, r.json())
for i in range(4):
    r=requests.post(base+'/api/auth/login', json={'email':'a1@test.com','password':'wrong'})
    print('attempt', i+2, r.status_code, r.json())

print('try correct while locked')
r=requests.post(base+'/api/auth/login', json={'email':'a1@test.com','password':'correct-horse-battery-staple'})
print(r.status_code, r.json())

print('refresh invalid token')
r=requests.post(base+'/api/auth/refresh', json={'refresh_token':'fake'})
print(r.status_code, r.text)

print('use a valid refresh token now')
if r.status_code != 200:
    # first login again to get token (maybe still locked if 15m not passed; skip may be ok)
    pass
