#!/usr/bin/env python3
"""HTTP request handler for the GenSci API."""

import json
import sys
from http.server import BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs

import mimetypes
import os
from pathlib import Path
import numpy as np

from routes import ROUTES

# ─── Constants (matching original) ──────────────────────────
DATA_DIRS = None  # Will be imported from routes at use


class _NumpyEncoder(json.JSONEncoder):
    """Custom JSON encoder that handles numpy types (bool_, int_, float_)."""
    def default(self, obj):
        if isinstance(obj, (np.bool_,)):
            return bool(obj)
        if isinstance(obj, (np.integer,)):
            return int(obj)
        if isinstance(obj, (np.floating,)):
            return float(obj)
        if isinstance(obj, np.ndarray):
            return obj.tolist()
        return super().default(obj)


class APIHandler(BaseHTTPRequestHandler):

    def _cors(self):
        origin = self.headers.get('Origin', '')
        allowed = getattr(self, '_allowed_origins', [])
        if origin in allowed:
            self.send_header('Access-Control-Allow-Origin', origin)
        else:
            self.send_header('Access-Control-Allow-Origin', '')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')

    def _json(self, data, status=200):
        body = json.dumps(data, cls=_NumpyEncoder).encode()
        self.send_response(status)
        self._cors()
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_error(self, message, status=400):
        self._json({'error': message}, status)

    def do_OPTIONS(self):
        self.send_response(204)
        self._cors()
        self.end_headers()

    def _serve_static(self, path: str):
        """Serve static files from the dist/ directory."""
        if path == '/':
            path = '/index.html'
        static_dir = Path(__file__).resolve().parent.parent / 'dist'
        file_path = static_dir / path.lstrip('/')
        if not file_path.exists() or not file_path.is_file():
            # SPA fallback: serve index.html for any unmatched route
            file_path = static_dir / 'index.html'
        if not file_path.exists():
            self._json({'error': 'Not found'}, 404)
            return
        mime_type, _ = mimetypes.guess_type(str(file_path))
        if mime_type is None:
            mime_type = 'application/octet-stream'
        body = file_path.read_bytes()
        self.send_response(200)
        self.send_header('Content-Type', mime_type)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-cache')
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        parsed = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(parsed.query).items()}
        handler = ROUTES.get(('GET', parsed.path))
        if handler:
            return handler(self, q)
        # Fallback: serve static frontend
        self._serve_static(parsed.path)

    def do_POST(self):
        parsed = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(parsed.query).items()}
        length = int(self.headers.get('Content-Length', 0))
        raw = self.rfile.read(length) if length else b'{}'
        try:
            data = json.loads(raw) if raw else {}
        except json.JSONDecodeError:
            return self._json({'error': 'Invalid JSON'}, 400)

        handler = ROUTES.get(('POST', parsed.path))
        if handler:
            # Pass JSON body for chat endpoints, query params for others
            is_json_body = parsed.path.startswith('/api/llm/') or parsed.path == '/api/milestone'
            return handler(self, data if is_json_body else q)
        self._json({'error': 'Not found'}, 404)

    def log_message(self, format, *args):
        pass  # quiet
