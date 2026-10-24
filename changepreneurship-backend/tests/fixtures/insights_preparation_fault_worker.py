"""Test-only fixed worker wrapper; no production fault/command configuration."""
from pathlib import Path
import runpy
import socket
import sys
from time import sleep

worker, parent, mode, port = sys.argv[1:]
if mode not in ('dns-stall', 'connect-stall'):
    raise SystemExit(2)
backend = Path(__file__).resolve().parents[2]
if Path(worker).resolve() != backend / 'src/services/insights_preparation_worker.py':
    raise SystemExit(2)


def notify_and_stall():
    with socket.socket() as connection:
        connection.connect(('127.0.0.1', int(port)))
        connection.sendall(b'1')
    sleep(10)  # request owner must actually die before this returns


if mode == 'dns-stall':
    original = socket.getaddrinfo

    def resolve(host, *args, **kwargs):
        if host == 'synthetic-stalled.invalid':
            notify_and_stall()
        return original(host, *args, **kwargs)

    socket.getaddrinfo = resolve
else:
    # Injection at actual SQLAlchemy/Psycopg connect call, not a wire simulation.
    import psycopg
    original_connect = psycopg.connect

    def connect(*args, **kwargs):
        notify_and_stall()
        return original_connect(*args, **kwargs)

    psycopg.connect = connect

sys.argv = [worker, parent]
runpy.run_path(worker, run_name='__main__')
