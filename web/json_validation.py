"""Validate JSON API envelopes before handlers create jobs or change settings."""
import json

from starlette.responses import JSONResponse


class JSONValidation:
    def __init__(self, app, max_bytes=4 * 1024 * 1024):
        self.app, self.max_bytes = app, max_bytes

    async def __call__(self, scope, receive, send):
        if scope['type'] == 'http' and scope['path'] == '/api/music/upload' and scope['method'] == 'POST':
            from starlette.formparsers import MultiPartException
            limit = 101 * 1024 * 1024
            headers = dict(scope.get('headers', []))
            try:
                if int(headers.get(b'content-length', b'0')) > limit:
                    return await self.reject(scope, receive, send, 'File nhạc vượt giới hạn 100 MB.', 413)
            except ValueError:
                return await self.reject(scope, receive, send, 'Content-Length không hợp lệ.', 400)
            received = 0
            async def limited_receive():
                nonlocal received
                message = await receive()
                received += len(message.get('body', b''))
                if received > limit:
                    # Starlette closes multipart temporary files on this exception.
                    raise MultiPartException('File nhạc vượt giới hạn 100 MB.')
                return message
            return await self.app(scope, limited_receive, send)
        if (scope['type'] != 'http' or not scope['path'].startswith('/api/')
                or scope['method'] not in ('POST', 'PUT', 'PATCH')
                or scope['path'] == '/api/music/upload'):
            return await self.app(scope, receive, send)
        body = bytearray()
        while True:
            message = await receive()
            if message['type'] == 'http.disconnect':
                return
            body.extend(message.get('body', b''))
            if len(body) > self.max_bytes:
                return await self.reject(scope, receive, send, 'Dữ liệu quá lớn; tối đa 4 MB.', 413)
            if not message.get('more_body', False):
                break
        if body:
            try:
                value = json.loads(body, parse_constant=self.invalid_constant)
                if not isinstance(value, dict):
                    raise ValueError('object required')
            except (ValueError, UnicodeDecodeError, RecursionError):
                return await self.reject(scope, receive, send, 'Dữ liệu phải là JSON object hợp lệ.', 400)

        if not body:
            body.extend(b'{}')
        delivered = False

        async def replay():
            nonlocal delivered
            if not delivered:
                delivered = True
                return {'type': 'http.request', 'body': bytes(body), 'more_body': False}
            return await receive()

        await self.app(scope, replay, send)

    @staticmethod
    def invalid_constant(value):
        raise ValueError('nonfinite number')

    @staticmethod
    async def reject(scope, receive, send, message, status):
        payload = {'error': message}
        if scope['path'].startswith('/api/posts'):
            payload['code'] = 'invalid_request'
        await JSONResponse(payload, status_code=status)(scope, receive, send)
