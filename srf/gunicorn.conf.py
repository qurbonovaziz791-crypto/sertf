import multiprocessing

workers          = multiprocessing.cpu_count() * 2 + 1
worker_class     = "sync"
max_requests     = 1200
max_requests_jitter = 100
timeout          = 30
keepalive        = 5
bind             = "0.0.0.0:8000"
accesslog        = "-"
errorlog         = "-"
loglevel         = "warning"
forwarded_allow_ips = "*"
