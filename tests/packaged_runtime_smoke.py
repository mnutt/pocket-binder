"""Run with only the unpacked package's Python runtime (not unittest's imports).

Copy this file into an unpacked SPK and run it via chroot inside the build VM.
It adds no modules to the shipped runtime. All data uses a fresh /var directory.
"""
import sys
sys.path.insert(0, '/opt/app')
import app
import threading

face = b'RIFF\x04\x00\x00\x00WEBP'
card = {'id': 'base1-58', 'name': 'Pikachu', 'quantity': 3, 'category': 'Pokemon',
        'localId': '58', 'set': {'name': 'Base Set'},
        'image': 'https://assets.tcgdex.net/en/base/base1/58'}

class Proxy(app.BaseHTTPRequestHandler):
    def do_GET(self):
        data = face if self.path.endswith('/high.webp') else app.json.dumps(card).encode()
        self.send_response(200)
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)
    def log_message(self, *args):
        pass

proxy = app.HTTPServer(('127.0.0.1', 0), Proxy)
proxy_thread = threading.Thread(target=proxy.serve_forever)
proxy_thread.start()
app.os.environ['HTTP_PROXY'] = f'http://127.0.0.1:{proxy.server_port}'
server = app.HTTPServer(('127.0.0.1', 0), app.Handler)
ready = threading.Event()
def run():
    server.store = app.Store(app.Path('/var') / f'runtime-smoke-{app.os.getpid()}')
    for kind in ('details', 'images'):
        server.store.db.execute('INSERT INTO connections VALUES (?, ?)', (kind, 'test-token'))
    server.store.db.commit()
    ready.set()
    server.serve_forever()
    server.store.db.close()
thread = threading.Thread(target=run)
thread.start()
ready.wait(5)

def request(path, data=None, headers=None, status=200):
    connection = app.http.client.HTTPConnection('127.0.0.1', server.server_port, timeout=5)
    request_headers = {'X-Sandstorm-Permissions': 'edit', 'X-Requested-With': 'PocketBinder', **(headers or {})}
    connection.request('POST' if data is not None else 'GET', path,
                       app.json.dumps(data).encode() if data is not None else None, request_headers)
    response = connection.getresponse()
    body = response.read()
    assert response.status == status, (path, response.status, body)
    result = app.json.loads(body) if response.getheader('Content-Type') == 'application/json' and body else body
    connection.close()
    return result, response

try:
    for path in ('/', '/app.js', '/style.css', '/lookup.js', '/guide.js', '/navigation.js', '/celebration.js', '/print.js', '/print.css', '/fonts/Oxanium.ttf', '/api/connections'):
        request(path)
    request('/api/preview', {'csv': '\ufeffname,set,card_number,quantity\nPikachu,Base Set,58,3\n'})
    request('/api/lookup', {'path': 'cards/base1-58'})
    request('/api/preview-image', {'id': 'base1-58'})
    image, response = request('/images/base1-58')
    assert image == face
    request('/images/base1-58', headers={'If-None-Match': response.getheader('ETag')}, status=304)
    state, _ = request('/api/state')
    state, _ = request('/api/import', {'revision': state['revision'], 'mode': 'add', 'cards': [card]})
    deck = {'id': 'smoke', 'name': 'Café 水', 'cards': {card['id']: 1}, 'types': ['Lightning'], 'exclusions': []}
    state, _ = request('/api/decks', {'revision': state['revision'], 'decks': [deck]})
    request('/api/cache-image', {'id': card['id']})
    state, _ = request('/api/refresh-card', {'revision': state['revision'], 'id': card['id']})
    for path in ('/api/export/collection', '/api/export/deck/smoke', '/print-inventory', '/print-deck?id=smoke'):
        request(path)
    state, _ = request('/api/remove', {'revision': state['revision'], 'id': card['id'], 'quantity': 1})
    state, _ = request('/api/trade', {'revision': state['revision'], 'id': card['id'], 'quantity': 1, 'note': 'Traded for Évoli'})
    assert state['cards'][card['id']]['quantity'] == 1
    request('/api/lookup', {'path': 'invalid'}, status=400)
    request('/images/missing', status=404)
    print('Packaged runtime smoke passed: startup, SQLite, CSV, Unicode, lookup proxy, artwork, ETags, decks, printing, remove and trade.')
finally:
    server.shutdown()
    proxy.shutdown()
    thread.join()
    proxy_thread.join()
    server.server_close()
    proxy.server_close()
