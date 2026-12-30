import base64
import json
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx
import yaml
from dify_plugin.file.file import File
from dify_plugin.core.entities.plugin.setup import PluginConfiguration
from dify_plugin.entities.tool import ToolProviderConfiguration
from superbed_api import SuperbedError, upload_image, validate_key, UPLOAD_URL, MAX_IMAGE_BYTES

PNG = base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jRqsAAAAASUVORK5CYII=')
PATH = '/files/12345678-1234-1234-1234-123456789012/file-preview?timestamp=1798632000&nonce=1234567890abcdef&sign=abcdefghijklmnopqrstuvwxyz123456'
URL = 'http://api:5001' + PATH
KEY = 'unit-test-key'
RESULT = {'success': True, 'succeed': 1, 'failed': 0, 'files': [{'id': 'test-image', 'url': 'https://pic1.imgdd.cc/i/test.png'}]}


class TransportTests(unittest.TestCase):
    def file(self, url=URL, **kw):
        return File(type=kw.pop('type', 'image'), url=url, size=kw.pop('size', len(PNG)), filename='private-source.png', **kw)

    def client(self, source=None, result=None):
        self.calls = []
        def handle(req):
            self.calls.append(req)
            if req.method == 'GET':
                self.assertNotIn('X-API-Key', req.headers)
                return source if source is not None else httpx.Response(200, content=PNG)
            self.assertEqual(str(req.url), UPLOAD_URL)
            self.assertEqual(req.headers['X-API-Key'], KEY)
            self.assertIn(b'name="files"; filename="image.png"', req.content)
            self.assertNotIn(b'private-source', req.content)
            self.assertNotIn(b'timestamp=', req.content)
            self.assertIn(PNG, req.content)
            return result if result is not None else httpx.Response(200, json=RESULT)
        return httpx.Client(transport=httpx.MockTransport(handle))

    def test_success(self):
        for origin in ('http://api:5001', 'https://upload.dify.ai'):
            with self.subTest(origin=origin):
                self.assertEqual(upload_image(self.file(origin+PATH), True, KEY, self.client()), RESULT['files'][0])
                self.assertEqual(len(self.calls), 2)
        self.assertEqual(upload_image(self.file(URL.replace('/file-preview?', '/image-preview?')), True, KEY, self.client()), RESULT['files'][0])

    def test_confirmation_is_explicit(self):
        for value in (False, None, 'true', 1):
            with self.subTest(value=value), self.assertRaises(SuperbedError):
                upload_image(self.file(), value, KEY, self.client())
            self.assertEqual(self.calls, [])

    def test_reject_untrusted_sources(self):
        for url in ('https://example.org/image.png','https://upload.dify.ai.example.org'+PATH,
                    'https://user@upload.dify.ai'+PATH, 'https://upload.dify.ai:444'+PATH,
                    'http://api:5002'+PATH, URL+'&extra=1', URL+'#fragment',
                    'http://api:5001/files/../../secret?'+PATH.split('?')[1],
                    'http://api:5001'+PATH.split('?')[0], URL+'&sign=twice'):
            with self.subTest(url=url), self.assertRaises(SuperbedError):
                upload_image(self.file(url), True, KEY, self.client())
            self.assertEqual(self.calls, [])

    def test_type_and_size(self):
        for image in (self.file(type='document'), self.file(size=MAX_IMAGE_BYTES+1), self.file(size=0)):
            with self.assertRaises(SuperbedError):
                upload_image(image, True, KEY, self.client())
            self.assertEqual(self.calls, [])

    def test_source_redirect_denied(self):
        with self.assertRaises(SuperbedError):
            upload_image(self.file(), True, KEY, self.client(source=httpx.Response(302,headers={'Location':'https://example.org/secret'})))
        self.assertEqual(len(self.calls),1)

    def test_invalid_image(self):
        with self.assertRaises(SuperbedError):
            upload_image(self.file(), True, KEY, self.client(source=httpx.Response(200, content=b'<html>not image</html>')))
        self.assertEqual(len(self.calls),1)

    def test_source_size_limit(self):
        with self.assertRaises(SuperbedError):
            upload_image(self.file(), True, KEY, self.client(source=httpx.Response(200, headers={'Content-Length': str(MAX_IMAGE_BYTES+1)}, content=PNG)))
        self.assertEqual(len(self.calls),1)

    def test_upload_error_no_retry(self):
        for status in (301, 401, 403, 429, 503):
            with self.subTest(status=status), self.assertRaises(SuperbedError) as e:
                upload_image(self.file(), True, KEY, self.client(result=httpx.Response(status,content=KEY.encode())))
            self.assertNotIn(KEY, str(e.exception))
            self.assertEqual(len(self.calls),2)

    def test_unconfirmed_results(self):
        for body in ({}, dict(RESULT, failed=1), dict(RESULT, files=[{'id':'test','url':'http://example.org/a'}]), dict(RESULT, files=[{'id':'test','url':None}])):
            with self.subTest(body=body), self.assertRaises(SuperbedError):
                upload_image(self.file(), True, KEY, self.client(result=httpx.Response(200,json=body)))

    def test_invalid_key(self):
        for key in ('', None, 'bad\nheader'):
            with self.assertRaises(SuperbedError):
                upload_image(self.file(), True, key, self.client())
            self.assertEqual(self.calls,[])

    def test_validation(self):
        for status in (200, 403):
            def handle(req):
                self.assertEqual(str(req.url),'https://api.superbed.cc/api/v1/entries/')
                self.assertEqual(req.headers['X-API-Key'], KEY)
                return httpx.Response(status, content=b'ignored')
            c = httpx.Client(transport=httpx.MockTransport(handle))
            if status == 200:
                validate_key(KEY, c)
            else:
                with self.assertRaises(SuperbedError):
                    validate_key(KEY,c)

    def test_manifest_provider(self):
        manifest = PluginConfiguration.model_validate(yaml.safe_load(Path('manifest.yaml').read_text()))
        provider = ToolProviderConfiguration.model_validate(yaml.safe_load(Path('provider/superbed.yaml').read_text()))
        self.assertEqual(manifest.name, 'superbed')
        self.assertEqual(provider.tools[0].identity.name,'upload_public_image')
        self.assertFalse(provider.tools[0].parameters[1].default)


if __name__ == '__main__':
    unittest.main()
