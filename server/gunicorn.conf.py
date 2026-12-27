"""How the application is served. gunicorn finds this file by itself."""

workers = 3
threads = 8
# Longer than the proxy in front keeps its connections, so that it never writes into a closed one.
keepalive = 150
# A way to steer the running server, which nobody uses.
control_socket_disable = True
