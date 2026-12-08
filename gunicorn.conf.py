"""Gunicorn settings for production.

One worker process (TensorFlow model + APScheduler live in it) with several
threads is the right fit for a small 2-4 GB server. Increase threads, not workers.
"""
import os

bind = os.environ.get('BIND', '0.0.0.0:8000')
workers = int(os.environ.get('WEB_WORKERS', '1'))
threads = int(os.environ.get('WEB_THREADS', '4'))
worker_class = 'gthread'
timeout = 120            # OCR on large photos can take a while
graceful_timeout = 30
keepalive = 5
limit_request_line = 8190
accesslog = '-'
errorlog = '-'
loglevel = os.environ.get('LOG_LEVEL', 'info')
forwarded_allow_ips = '*'  # only the Caddy container can reach this port
