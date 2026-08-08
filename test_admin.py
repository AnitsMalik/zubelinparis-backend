import requests

s = requests.Session()

r = s.post('http://localhost:8000/api/auth/login', json={'email':'admin@zubelinparis.com','password':'Zubelin#2026'})
print('LOGIN Status:', r.status_code)
data = r.json()
print('Role:', data.get('role'))
print('Name:', data.get('name'))
print('Cookies:', list(s.cookies.keys()))

r2 = s.get('http://localhost:8000/api/auth/me')
print('ME Status:', r2.status_code)
print('ME Body:', r2.text)

r3 = s.get('http://localhost:8000/api/admin/metrics')
print('ADMIN METRICS Status:', r3.status_code)
print('ADMIN METRICS (first 200):', r3.text[:200])
