from argparse import ArgumentParser
from errno import EACCES, EADDRINUSE
from functools import cache
from hashlib import sha256
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from io import BytesIO
import json
from pathlib import Path
import socket
import sys
from threading import Lock, Thread
from time import monotonic
from urllib.parse import urlsplit
import webbrowser

import numpy as np
import sklearn
from sklearn.ensemble import RandomForestClassifier


class LiveRefit:
    def __init__(self, load_data, settings, batch_size=10):
        self.load_data = load_data
        self.settings = dict(settings)
        self.total = settings['n_estimators']
        self.batch_size = batch_size
        self.lock = Lock()
        self.estimator = None
        self.began = None
        self.ended = None
        self.batches = []
        self.state = {'status': 'ready', 'trees': 0, 'total': self.total,
                      'development_rows': 0, 'deepest_tree': None, 'average_leaves': None, 'error': None}

    def snapshot(self):
        with self.lock:
            elapsed = (self.ended or monotonic()) - self.began if self.began is not None else 0
            return {**self.state, 'elapsed_seconds': round(elapsed, 1), 'batches': self.batches.copy()}

    def start(self):
        with self.lock:
            if self.state['status'] == 'running':
                return False
            self.estimator = None
            self.began, self.ended = monotonic(), None
            self.batches = []
            self.state.update(status='running', trees=0, development_rows=0,
                              deepest_tree=None, average_leaves=None, error=None)
        Thread(target=self._run, name='dry-bean-refit', daemon=True).start()
        return True

    def _run(self):
        try:
            inputs, target = self.load_data()
            with self.lock:
                self.state['development_rows'] = len(target)
            forest = RandomForestClassifier(**{**self.settings, 'warm_start': True})
            built = 0
            total_leaves = 0
            deepest = 0
            for count in [*range(self.batch_size, self.total, self.batch_size), self.total]:
                forest.set_params(n_estimators=count).fit(inputs, target)
                for estimator in forest.estimators_[built:]:
                    deepest = max(deepest, estimator.tree_.max_depth)
                    total_leaves += estimator.tree_.n_leaves
                built = len(forest.estimators_)
                with self.lock:
                    self.state.update(trees=built, deepest_tree=deepest, average_leaves=round(total_leaves / built, 1))
                    self.batches.append({'trees': count, 'seconds': round(monotonic() - self.began, 1)})
            with self.lock:
                self.estimator = forest.set_params(warm_start=False)
                self.state['status'] = 'complete'
                self.ended = monotonic()
        except Exception as error:
            with self.lock:
                self.state.update(status='failed', error=str(error))
                self.ended = monotonic()


def load_project(folder):
    config = json.loads((folder / 'training_settings.json').read_text(encoding='utf-8'))
    if sklearn.__version__ != config['sklearn_version']:
        raise ValueError(f"This demo uses scikit-learn {config['sklearn_version']} to reproduce the notebook.")

    @cache
    def development_data():
        path = folder / 'development_beans.npz'
        data = path.read_bytes()
        if sha256(data).hexdigest() != config['development_sha256']:
            raise ValueError('The bundled development data failed its integrity check. Extract the demo again.')
        with np.load(BytesIO(data), allow_pickle=False) as archive:
            X, y = archive['X'], archive['y']
        if X.shape != (config['development_rows'], config['feature_count']) or len(y) != len(X):
            raise ValueError('The development data does not match the notebook split.')
        return X, y

    return LiveRefit(development_data, config['parameters'])


class AnalyzerHTTPServer(ThreadingHTTPServer):
    allow_reuse_address = sys.platform != 'win32'

    def server_bind(self):
        if sys.platform == 'win32':
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()


def create_server(page, refit, port):
    page_bytes = page.read_bytes()

    class BrowserHandler(BaseHTTPRequestHandler):
        def _reply(self, status, content, content_type):
            self.send_response(status)
            self.send_header('Content-Type', content_type)
            self.send_header('Content-Length', str(len(content)))
            self.send_header('Cache-Control', 'no-store')
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.end_headers()
            try:
                self.wfile.write(content)
            except (BrokenPipeError, ConnectionResetError):
                pass

        def _json(self, status, data):
            self._reply(status, json.dumps(data, allow_nan=False).encode('utf-8'), 'application/json; charset=utf-8')

        def _local_host(self):
            port = self.server.server_port
            return self.headers.get('Host') in {f'127.0.0.1:{port}', f'localhost:{port}'}

        def do_GET(self):
            path = urlsplit(self.path).path
            if not self._local_host():
                self._json(403, {'error': 'Open the analyzer on this computer.'})
            elif path in ('/', '/dry_bean_analyzer.html'):
                self._reply(200, page_bytes, 'text/html; charset=utf-8')
            elif path == '/api/refit':
                self._json(200, refit.snapshot())
            else:
                self._json(404, {'error': 'Page not found.'})

        def do_POST(self):
            if urlsplit(self.path).path != '/api/refit':
                self._json(404, {'error': 'Page not found.'})
                return
            if (not self._local_host() or self.headers.get('Origin') != f"http://{self.headers.get('Host')}"
                    or self.headers.get_content_type() != 'application/json'):
                self._json(403, {'error': 'Start the refit from the local analyzer page.'})
                return
            try:
                size = int(self.headers.get('Content-Length', '0'))
            except ValueError:
                size = -1
            if not 0 <= size <= 32:
                self._json(400, {'error': 'Invalid request size.'})
                return
            self.rfile.read(size)
            started = refit.start()
            self._json(202 if started else 409, refit.snapshot())

        def log_message(self, format, *args):
            pass

    return AnalyzerHTTPServer(('127.0.0.1', port), BrowserHandler)


def create_local_server(page, refit, port):
    try:
        return create_server(page, refit, port)
    except OSError as error:
        port_unavailable = error.errno in {EADDRINUSE, EACCES} or getattr(error, 'winerror', None) in {10048, 10013}
        if not port or not port_unavailable:
            raise
    return create_server(page, refit, 0)


def main():
    parser = ArgumentParser(description='Run the Dry Bean Analyzer and real local Random Forest refits.')
    parser.add_argument('--port', type=int, default=8765)
    parser.add_argument('--open', action='store_true', dest='open_browser')
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    page = root / 'dry_bean_analyzer.html'
    with create_local_server(page, load_project(root), args.port) as server:
        if args.port and server.server_port != args.port:
            print(f'Port {args.port} is occupied. Using port {server.server_port} for this window.', flush=True)
        url = f'http://127.0.0.1:{server.server_port}/#training'
        print(f'Dry Bean Analyzer is ready at {url}', flush=True)
        print('Keep this window open during your demo. Press Ctrl+C to stop.', flush=True)
        if args.open_browser:
            webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == '__main__':
    main()
