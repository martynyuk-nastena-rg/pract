"""Loopback HTTP interface for Unity and the browser diagnostic client."""
import argparse
import json
import sqlite3
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from service import Studio

class Handler(BaseHTTPRequestHandler):
    def send(self, code, payload, mime='application/json; charset=utf-8'):
        body=payload.encode('utf-8') if isinstance(payload,str) else json.dumps(payload,ensure_ascii=False).encode('utf-8')
        self.send_response(code)
        self.send_header('Content-Type',mime)
        self.send_header('Content-Length',str(len(body)))
        self.end_headers(); self.wfile.write(body)
    def do_GET(self):
        if self.path=='/api/state': self.send(200,self.server.studio.snapshot())
        elif self.path=='/': self.send(200,Path(__file__).with_name('index.html').read_text(),'text/html; charset=utf-8')
        else: self.send(404,{'error':'Not found'})
    def do_POST(self):
        if not self.path.startswith('/api/'): self.send(404,{'error':'Not found'}); return
        try:
            size=int(self.headers.get('Content-Length','0'))
            if not 0<size<=65536: raise ValueError('Invalid request size')
            data=json.loads(self.rfile.read(size))
            if not isinstance(data,dict): raise ValueError('JSON object required')
            self.send(200,self.server.studio.execute(self.path[5:],data))
        except (ValueError,KeyError,TypeError,sqlite3.IntegrityError,PermissionError) as error:
            self.send(400,{'error':str(error)})
    def log_message(self, fmt, *args):
        pass

def make_server(path,port=8765):
    server=HTTPServer(('127.0.0.1',port),Handler)
    server.studio=Studio(path)
    return server
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--db',type=Path,default=Path(__file__).resolve().parents[1]/'data/working.sqlite3')
    parser.add_argument('--port',type=int,default=8765)
    args=parser.parse_args()
    server=make_server(args.db,args.port)
    print(f'Production Board: http://127.0.0.1:{server.server_port}',flush=True)
    try: server.serve_forever()
    except KeyboardInterrupt: pass
    finally: server.server_close()
