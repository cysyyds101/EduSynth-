import requests

url = 'http://127.0.0.1:5000/api/upload'
files = {'file': open('test.pdf', 'rb')}

print('Testing file upload...')
try:
    response = requests.post(url, files=files, timeout=300)
    print(f'Status code: {response.status_code}')
    print(f'Response: {response.text}')
except Exception as e:
    print(f'Error: {str(e)}')
