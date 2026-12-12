# Gunicorn loads this automatically when it sits in the directory you start it from
# (next to manage.py). Flags in the Render start command override these values.
workers = 1              # one copy of Django in memory instead of several
worker_class = "gthread"
threads = 4              # concurrency without another process
max_requests = 500       # recycle the worker to release memory that has built up
max_requests_jitter = 50
timeout = 60
