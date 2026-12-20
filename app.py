#!/usr/bin/env python3
"""nanohook - webhook server that switches a Nanoleaf light array on and off."""

import logging
import os
import signal
import sys
import urllib.request

import requests
from flask import Flask

VER = '0.5.0'
APP_VERSION = f'nanohook/{VER}'
PORT = 8080
NANOLEAF_PORT = 16021
HTTP_TIMEOUT = (5, 10)  # (connect, read) seconds for Nanoleaf requests

logger = logging.getLogger('nanohook')


# --- Configuration ---

def env(name: str, default: str = '') -> str:
    return os.getenv(name) or default


def env_flag(name: str) -> bool:
    return env(name, default='0') not in ('0', 'false', 'False', 'no')


def load_settings() -> dict:
    s = {
        'host': env('HOST'),
        'auth_token': env('AUTH_TOKEN'),
        'on_hook': env('ON_HOOK', default='onhook'),
        'off_hook': env('OFF_HOOK', default='offhook'),
        'effect': env('EFFECT', default='Hip Hop'),
    }
    missing = [n for n in ('HOST', 'AUTH_TOKEN') if not s[n.lower()]]
    if missing:
        raise ValueError(f'{" and ".join(missing)} must be set')
    try:
        s['brightness'] = int(env('BRIGHTNESS', default='25'))
    except ValueError as e:
        raise ValueError(f'BRIGHTNESS must be an integer ({e})')
    if not 0 <= s['brightness'] <= 100:
        raise ValueError('BRIGHTNESS must be between 0 and 100')
    if s['on_hook'] == s['off_hook']:
        raise ValueError('ON_HOOK and OFF_HOOK must be different')
    return s


# --- The Nanoleaf ---

class Nanoleaf:
    def __init__(self, s: dict):
        self.s = s
        self.session = requests.Session()
        self.session.headers['User-Agent'] = APP_VERSION

    def put(self, path: str, body: dict) -> None:
        # The auth token is part of the URL, so errors from this are passed
        # through redact() before they are logged.
        logger.debug(f'PUT {path}: {body}')
        url = f'http://{self.s["host"]}:{NANOLEAF_PORT}/api/v1/{self.s["auth_token"]}/{path}'
        r = self.session.put(url, json=body, timeout=HTTP_TIMEOUT)
        r.raise_for_status()

    def redact(self, text: str) -> str:
        return text.replace(self.s['auth_token'], '***')

    def turn_on(self) -> None:
        self.put('state', {'on': {'value': True},
                           'brightness': {'value': self.s['brightness']}})
        self.put('effects', {'select': self.s['effect']})

    def turn_off(self) -> None:
        self.put('state', {'on': {'value': False}})


# --- Web server ---

def create_app(s: dict) -> Flask:
    app = Flask(__name__)
    nanoleaf = Nanoleaf(s)

    @app.route('/')
    def index():
        return 'Get Lost!'

    @app.route('/hook/<command>')
    def parse_hook(command):
        if command == s['on_hook']:
            state, action = 'On', nanoleaf.turn_on
        elif command == s['off_hook']:
            state, action = 'Off', nanoleaf.turn_off
        else:
            logger.debug('Request for an unknown hook.')
            return 'Hook Not Found!', 404

        try:
            action()
        except requests.RequestException as e:
            logger.warning(f'Could not turn Nanoleaf {state}: {nanoleaf.redact(str(e))}')
            return f'Could not turn Nanoleaf {state}.', 502
        logger.info(f'Turned Nanoleaf {state}')
        return f'Turned Nanoleaf {state}'

    return app


def healthcheck() -> int:
    """Exit status for Docker's HEALTHCHECK: 0 if the web server answers."""
    try:
        with urllib.request.urlopen(f'http://127.0.0.1:{PORT}/', timeout=5) as r:
            return 0 if r.status == 200 else 1
    except OSError:
        return 1


def main() -> int:
    if len(sys.argv) > 1 and sys.argv[1] == '--healthcheck':
        return healthcheck()

    debug = env_flag('DEBUG')
    logging.basicConfig(level=logging.DEBUG if debug else logging.INFO,
                        format='[%(levelname)s] %(asctime)s %(message)s',
                        datefmt='[%d %b %Y %H:%M:%S %Z]')
    # urllib3 logs request URLs at DEBUG, and the Nanoleaf's include the
    # auth token; keep it quiet so DEBUG=1 stays safe.
    for name in ('urllib3', 'charset_normalizer'):
        logging.getLogger(name).setLevel(logging.WARNING)

    logger.info(f'Startup: {APP_VERSION}')
    try:
        s = load_settings()
    except ValueError as e:
        logger.error(f'Configuration error: {e}. Exiting.')
        return 1

    # As PID 1 in a container, SIGTERM is ignored unless handled, and
    # docker stop would wait 10 seconds and then kill the server.
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))

    from waitress import serve
    try:
        serve(create_app(s), port=PORT)
    except (SystemExit, KeyboardInterrupt):
        pass
    logger.info('Stopped.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
