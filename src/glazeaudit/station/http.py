from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from ..ledger import wire
from .service import action


READ_ROUTES = {
    '/healthz': ('health', ()), '/status': ('status', ()), '/audit': ('audit', ()),
    '/estimate': ('estimate', ()), '/tables': ('tables', ()), '/available': ('available', ()),
    '/read': ('read', ('kind',)), '/assess': ('assess', ('name',)),
}


def request(path, uri):
    target = urlsplit(uri)
    if target.path == '/routes' and not target.query:
        return 200, dict(routes=sorted((*READ_ROUTES, '/routes')))
    route = READ_ROUTES.get(target.path)
    if route is None:
        return 404, dict(error='route absent')
    command, fields = route
    try:
        given = parse_qs(target.query, strict_parsing=True, keep_blank_values=True, max_num_fields=6)
        if set(given) != set(fields) or any(len(items) != 1 for items in given.values()):
            raise ValueError('unexpected or duplicate parameter')
        args = {key: values[0] for key, values in given.items()}
        return 200, action(path, command, **args)
    except (TypeError, ValueError, KeyError) as exc:
        return 400, dict(error=str(exc))
    except OSError:
        return 503, dict(error='ledger unavailable')


def server_for(path, host, port):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            status, result = request(path, self.path)
            binary = isinstance(result, bytes)
            content = result if binary else wire(result)
            self.send_response(status)
            self.send_header('Content-Type', 'application/octet-stream' if binary else 'application/json')
            self.send_header('Content-Length', str(len(content)))
            self.end_headers()
            self.wfile.write(content)

    return ThreadingHTTPServer((host, port), Handler)
