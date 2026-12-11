
import redis
import string
import secrets
import os
import socket
import re

from flask import Flask, request, jsonify, redirect
from urllib.parse import urlparse

app = Flask(__name__)

redis_host = os.environ.get('REDIS_HOST', 'localhost')
redis_port = int(os.environ.get('REDIS_PORT', 6379))

DEFAULT_TTL = int(os.environ.get('URL_TTL_SECONDS', 60 * 60 * 24 * 30))
ALPHABET = string.ascii_letters + string.digits
SHORT_ID_LENGTH = 6
MAX_ID_ATTEMPTS = 5

r = redis.Redis(
    host=redis_host,
    port=redis_port,
    decode_responses=True,
    socket_connect_timeout=2,
    socket_timeout=2
)


@app.route('/')
def index():
    return 'URL Shortener is running!'


@app.route('/whoami')
def whoami():
    return jsonify({'pod': socket.gethostname()})


@app.route('/healthz')
def healthz():
    try:
        r.ping()
        return jsonify({'status': 'ok'}), 200

    except redis.exceptions.RedisError:
        return jsonify({'status': 'redis unavailable'}), 503


def validate_url(original_url):
    if not isinstance(original_url, str) or not original_url.strip():
        return None, 'A valid URL is required'

    original_url = original_url.strip()

    try:
        parsed_url = urlparse(original_url)

        if parsed_url.scheme.lower() not in ('http', 'https'):
            return None, 'Only HTTP and HTTPS URLs are allowed'

        if not parsed_url.hostname:
            return None, 'URL must contain a valid hostname'

        parsed_url.port

        if any(char.isspace() for char in original_url):
            return None, 'URL cannot contain whitespace'

    except ValueError:
        return None, 'Invalid URL'

    return original_url, None


@app.route('/shorten', methods=['POST'])
def shorten():
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({
            'error': 'Request body must be valid JSON'
        }), 400

    original_url, error = validate_url(data.get('url'))

    if error:
        return jsonify({'error': error}), 400

    try:
        for _ in range(MAX_ID_ATTEMPTS):
            short_id = ''.join(
                secrets.choice(ALPHABET)
                for _ in range(SHORT_ID_LENGTH)
            )

            redis_key = f"url:{short_id}"

            if r.set(
                redis_key,
                original_url,
                nx=True,
                ex=DEFAULT_TTL
            ):
                break
        else:
            return jsonify({
                'error': 'Unable to generate a unique short URL'
            }), 503

    except redis.exceptions.RedisError:
        return jsonify({
            'error': 'URL storage is temporarily unavailable'
        }), 503

    short_url = request.host_url + short_id

    return jsonify({'short_url': short_url}), 201


@app.route('/shorten/custom', methods=['POST'])
def shorten_custom():
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({
            'error': 'Request body must be valid JSON'
        }), 400

    original_url, error = validate_url(data.get('url'))

    if error:
        return jsonify({'error': error}), 400

    alias = data.get('alias')

    if not isinstance(alias, str) or not alias.strip():
        return jsonify({
            'error': 'A custom alias is required'
        }), 400

    alias = alias.strip()

    if not re.fullmatch(r'[a-zA-Z0-9_-]{3,30}', alias):
        return jsonify({
            'error': 'Alias must be 3-30 characters and contain only letters, numbers, hyphens or underscores'
        }), 400

    redis_key = f"custom/{alias}"

    try:
        alias_created = r.set(
            redis_key,
            original_url,
            nx=True,
            ex=DEFAULT_TTL
        )

    except redis.exceptions.RedisError:
        return jsonify({
            'error': 'URL storage is temporarily unavailable'
        }), 503

    if not alias_created:
        return jsonify({
            'error': 'This alias is already taken'
        }), 409

    short_url = request.host_url + redis_key

    return jsonify({'short_url': short_url}), 201


@app.route('/<short_id>')
def redirect_short_url(short_id):
    redis_key = f"url:{short_id}"

    try:
        original_url = r.get(redis_key)

    except redis.exceptions.RedisError:
        return jsonify({
            'error': 'URL storage is temporarily unavailable'
        }), 503

    if original_url:
        return redirect(original_url)

    return 'URL not found', 404


# Backward compatibility for previously generated URLs.
@app.route('/<domain>/<short_id>')
def redirect_legacy_short_url(domain, short_id):
    redis_key = f"{domain}/{short_id}"

    try:
        original_url = r.get(redis_key)

    except redis.exceptions.RedisError:
        return jsonify({
            'error': 'URL storage is temporarily unavailable'
        }), 503

    if original_url:
        return redirect(original_url)

    return 'URL not found', 404


@app.route('/custom/<alias>')
def redirect_custom_alias(alias):
    redis_key = f"custom/{alias}"

    try:
        original_url = r.get(redis_key)

    except redis.exceptions.RedisError:
        return jsonify({
            'error': 'URL storage is temporarily unavailable'
        }), 503

    if original_url:
        return redirect(original_url)

    return 'URL not found', 404


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=8080)
