"""Try the Night Sky MCP server without an AI: a small client that speaks MCP over stdio, as Claude Desktop or Claude Code would.

    python tools/mcp_client.py list                                the tools, with what an AI client is told about them
    python tools/mcp_client.py call TOOL '{"arg": ...}'            one call: prints the text; saves any picture and prints its path
    python tools/mcp_client.py calls '[["use_pack", {...}], ...]'  several calls in one session (as a client keeps one server)

It starts the server beside it (server.py) with the Python it runs under, and stops it at the end. The server's log goes to a
file, never to a pipe nobody reads. Pictures and the log go to MCPC_OUT (default: a nightsky-mcpc folder in the system's
temporary folder). Deliveries go where the server puts them (NIGHTSKY_DELIVERIES, else deliveries/ in the kit's folder)."""
import base64, json, os, subprocess, sys, tempfile, time
from pathlib import Path

SERVER = Path(__file__).resolve().parents[1] / 'server.py'
HERE = Path(os.environ.get('MCPC_OUT') or Path(tempfile.gettempdir()) / 'nightsky-mcpc')
HERE.mkdir(parents=True, exist_ok=True)


def session():
    env = dict(os.environ, PYTHONIOENCODING='utf-8')
    err = open(HERE / 'server-stderr.log', 'ab')
    p = subprocess.Popen([sys.executable, str(SERVER)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=err, env=env)
    n = [0]

    def rpc(method, params):
        n[0] += 1
        p.stdin.write((json.dumps({'jsonrpc': '2.0', 'id': n[0], 'method': method, 'params': params}) + '\n').encode()); p.stdin.flush()
        return json.loads(p.stdout.readline())
    rpc('initialize', {'protocolVersion': '2025-06-18', 'capabilities': {}, 'clientInfo': {'name': 'nightsky-test-client', 'version': '1'}})
    p.stdin.write(b'{"jsonrpc":"2.0","method":"notifications/initialized"}\n'); p.stdin.flush()
    return p, rpc


def one(rpc, name, args):
    r = rpc('tools/call', {'name': name, 'arguments': args})
    if 'error' in r: print('PROTOCOL ERROR:', r['error']); return
    res = r['result']
    if res.get('isError'): print('TOOL ERROR (isError=true):')
    for k, c in enumerate(res['content']):
        if c['type'] == 'text': print(c['text'])
        elif c['type'] == 'image':
            path = HERE / f'preview_{name}_{time.strftime("%H%M%S")}_{k}.png'
            path.write_bytes(base64.b64decode(c['data']))
            print(f'[a picture came back; saved at {path}]')


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    if len(sys.argv) < 2: print(__doc__); return
    p, rpc = session()
    try:
        if sys.argv[1] == 'list':
            for t in rpc('tools/list', {})['result']['tools']:
                print(f'## {t["name"]}\n{t["description"]}\n')
        else:
            seq = json.loads(sys.argv[2]) if sys.argv[1] == 'calls' else [[sys.argv[2], json.loads(sys.argv[3] if len(sys.argv) > 3 else '{}')]]
            for name, args in seq:
                print(f'=== {name} {json.dumps(args)}')
                one(rpc, name, args)
    finally:
        p.stdin.close(); p.wait(timeout=60)


if __name__ == '__main__':
    main()
