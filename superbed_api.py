"""Bounded, fixed-destination image transport."""
import json
import re
from urllib.parse import parse_qs, urlsplit

import httpx

UPLOAD_URL = 'https://api.superbed.cc/api/v1/upload/'
TEST_URL = 'https://api.superbed.cc/api/v1/entries/'
MAX_IMAGE_BYTES = 20 * 1024 * 1024
MAX_RESPONSE_BYTES = 65536
TIMEOUT = httpx.Timeout(45.0, connect=10.0)
PREVIEW = re.compile(r'^/files/(?:[a-fA-F0-9]{8}(?:-[a-fA-F0-9]{4}){3}-[a-fA-F0-9]{12}/(?:file-preview|image-preview)|tools/[a-fA-F0-9]{8}(?:-[a-fA-F0-9]{4}){3}-[a-fA-F0-9]{12}\.(?:png|jpg|jpeg|gif|webp))$')


class SuperbedError(Exception):
    pass


def _api_key(key):
    if not isinstance(key, str) or not key.strip() or len(key) > 512 or '\r' in key or '\n' in key:
        raise SuperbedError('A valid Superbed API key is required.')
    return key.strip()


def _file_url(value):
    if not isinstance(value, str) or not value or len(value) > 4096:
        raise SuperbedError('Select an uploaded or tool-generated Dify image file.')
    try:
        u = urlsplit(value)
        allowed = (u.scheme, u.hostname, u.port) in {
            ('https', 'upload.dify.ai', None), ('https', 'upload.dify.ai', 443),
            ('http', 'api', 5001),
        }
        path = PREVIEW.fullmatch(u.path)
        q = parse_qs(u.query, keep_blank_values=True, max_num_fields=8)
        signed = all(len(q.get(k, [])) == 1 and q[k][0] for k in ('timestamp', 'nonce', 'sign'))
        valid_query = set(q) <= {'timestamp', 'nonce', 'sign', 'as_attachment', 'user_id', 'tenant_id'}
        if not (allowed and path and signed and valid_query) or u.username or u.password or u.fragment:
            raise ValueError
        if not re.fullmatch(r'\d{1,16}', q['timestamp'][0]) or not re.fullmatch(r'[0-9a-fA-F]{16,128}', q['nonce'][0]) or not re.fullmatch(r'[A-Za-z0-9_=-]{20,256}', q['sign'][0]):
            raise ValueError
        return value
    except (ValueError, TypeError):
        raise SuperbedError('Use a signed Dify file preview from Dify Cloud or the default self-hosted API service; arbitrary file URLs are not supported.') from None


def _read_bounded(response, maximum):
    try:
        length = response.headers.get('content-length')
        if length is not None and not 0 <= int(length) <= maximum:
            raise SuperbedError('The returned file or response exceeds the size limit.')
        data = bytearray()
        for chunk in response.iter_bytes(65536):
            if len(data) + len(chunk) > maximum:
                raise SuperbedError('The returned file or response exceeds the size limit.')
            data.extend(chunk)
        return bytes(data)
    except (ValueError, httpx.HTTPError):
        raise SuperbedError('Could not read the image or response.') from None


def _image_format(data):
    if len(data) < 12 or len(data) > MAX_IMAGE_BYTES:
        raise SuperbedError('The image is empty or exceeds 20 MiB.')
    if data.startswith(b'\x89PNG\r\n\x1a\n') and data[12:16] == b'IHDR':
        return ('png', 'image/png')
    if data[:3] == b'\xff\xd8\xff':
        return ('jpg', 'image/jpeg')
    if data[:6] in (b'GIF87a', b'GIF89a'):
        return ('gif', 'image/gif')
    if data[:4] == b'RIFF' and data[8:12] == b'WEBP':
        return ('webp', 'image/webp')
    raise SuperbedError('Only PNG, JPEG, GIF and WebP images are supported.')


def validate_key(key, client=None):
    key = _api_key(key)
    try:
        with (client or httpx.Client(timeout=TIMEOUT, follow_redirects=False)) as c:
            # The test checks the response status only; never read or return account records.
            with c.stream('GET', TEST_URL, headers={'X-API-Key': key}, follow_redirects=False) as r:
                if r.status_code >= 200 and r.status_code < 300:
                    return
                raise SuperbedError('Credential validation failed; check your API key and plan.')
    except httpx.HTTPError:
        raise SuperbedError('Could not connect to the Superbed API.') from None


def upload_image(file, confirmed, key, client=None):
    if confirmed is not True:
        raise SuperbedError('Confirm that this image may be publicly accessible before uploading.')
    if getattr(file, 'type', None) != 'image':
        raise SuperbedError('Select a Dify image file.')
    size = getattr(file, 'size', None)
    if isinstance(size, int) and (size < 1 or size > MAX_IMAGE_BYTES):
        raise SuperbedError('The image is empty or exceeds 20 MiB.')
    url = _file_url(getattr(file, 'url', None))
    key = _api_key(key)
    try:
        with (client or httpx.Client(timeout=TIMEOUT, follow_redirects=False)) as c:
            # Dify preview requires the platform-signed URL. Never attach Superbed credentials.
            with c.stream('GET', url, follow_redirects=False) as r:
                if r.status_code != 200:
                    raise SuperbedError('Could not read the signed Dify image. Upload it again in Dify.')
                data = _read_bounded(r, MAX_IMAGE_BYTES)
            extension, mimetype = _image_format(data)
            # Use a neutral filename rather than sharing the source filename.
            with c.stream('POST', UPLOAD_URL, headers={'X-API-Key': key}, files={'files': ('image.' + extension, data, mimetype)}, follow_redirects=False) as r:
                if r.status_code == 429:
                    raise SuperbedError('Upload is rate limited. Check quota and verify the account before retrying.')
                if r.status_code in (400, 401, 403, 413, 415, 422):
                    raise SuperbedError('Upload rejected. Check image format, API key and plan.')
                if not 200 <= r.status_code < 300:
                    raise SuperbedError('Upload outcome is uncertain. Check your Superbed account before retrying.')
                raw = _read_bounded(r, MAX_RESPONSE_BYTES)
            try:
                body = json.loads(raw)
                item = body['files'][0]
                result = item['url']
                ident = item['id']
                u = urlsplit(result)
                if not (body['success'] is True and body['succeed'] == 1 and body['failed'] == 0 and len(body['files']) == 1 and isinstance(ident, str) and ident and len(ident) <= 128 and isinstance(result, str) and len(result) <= 4096 and u.scheme == 'https' and u.hostname and not u.username and not u.password and not u.fragment):
                    raise ValueError
                return {'id': ident, 'url': result}
            except (ValueError, TypeError, KeyError, IndexError, AttributeError):
                raise SuperbedError('No confirmed upload result. Check your Superbed account before retrying.') from None
    except httpx.HTTPError:
        raise SuperbedError('Connection interrupted. Check your Superbed account before retrying.') from None
