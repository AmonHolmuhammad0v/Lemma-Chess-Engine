# Lemma, шахматный движок. Copyright (C) 2026 deserve
# SPDX-License-Identifier: GPL-3.0-or-later
"""Сайт на своей машине с заголовками для потоков: python3 web/test/serve.py web/site 8123"""
import http.server,sys,os,functools
class H(http.server.SimpleHTTPRequestHandler):
    def end_headers(s): s.send_header('Cross-Origin-Opener-Policy','same-origin');s.send_header('Cross-Origin-Embedder-Policy','require-corp');super().end_headers()
    def log_message(*a):pass
http.server.ThreadingHTTPServer(('127.0.0.1',int(sys.argv[2])),functools.partial(H,directory=sys.argv[1])).serve_forever()
