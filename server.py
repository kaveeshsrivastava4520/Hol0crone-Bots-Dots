"""Local CodeForensics server. Run python server.py."""
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError
import json, re, sys, webbrowser, os
import sources
from review import review

UI = Path(__file__).parent/'codeforensics'
FILES = {'index.html':'text/html','script.js':'text/javascript','style.css':'text/css'}

def analyze(payload):
    if not isinstance(payload,dict):
        raise ValueError('Expected a JSON object.')
    selected={}
    for platform,limit in [('codeforces',24),('leetcode',50)]:
        h=payload.get(platform,'')
        if not isinstance(h,str) or (h and not re.fullmatch(r'[a-zA-Z0-9_.-]{1,%d}'%limit,h)):
            raise ValueError('Invalid '+platform+' username.')
        if h: selected[platform]=h
    if not selected: raise ValueError('Enter at least one username.')
    history,profiles,rows,notes={},{},[],[]
    with ThreadPoolExecutor(2) as pool:
        jobs={k:pool.submit(getattr(sources,k),h) for k,h in selected.items()}
        for k,job in jobs.items():
            try:
                batch,events,*extra=job.result()
                review(batch)
            except HTTPError as e:
                notes.append(f'{k} returned HTTP {e.code}. Check the username or retry later.')
                continue
            except (OSError,ValueError,KeyError,TypeError,AttributeError,IndexError) as e:
                notes.append(f'{k} unavailable ({type(e).__name__}). Check the profile and internet connection.')
                continue
            profiles[k]=selected[k]
            rows.extend(batch)
            history[k]=events or []
            if events is None: notes.append('Codeforces rating history unavailable.')
            if extra: notes.extend(extra[0])
    if not profiles: raise ConnectionError(' '.join(notes))
    return dict(profiles=profiles,history=history,rows=rows,warnings=notes,analysis=review(rows))

class Handler(BaseHTTPRequestHandler):
    def reply(self,status,data,mime='application/json'):
        if isinstance(data,dict): data=json.dumps(data,allow_nan=False).encode()
        self.send_response(status)
        self.send_header('Content-Type',mime+'; charset=utf-8')
        self.send_header('Content-Length',str(len(data)))
        self.send_header('Cache-Control','no-store')
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        name=self.path.split('?')[0][1:] or 'index.html'
        if name=='api/health': return self.reply(200,dict(status='ok'))
        if name not in FILES: return self.reply(404,dict(error='Not found'))
        self.reply(200,(UI/name).read_bytes(),FILES[name])

    def do_POST(self):
        try:
            if self.path not in ['/api/analyze','/api/review']:
                return self.reply(404,dict(error='Not found'))
            n=int(self.headers.get('Content-Length',0))
            if not 0<n<=3000000 or self.headers.get_content_type()!='application/json':
                raise ValueError('Expected JSON up to 3 MB.')
            data=json.loads(self.rfile.read(n))
            if self.path=='/api/analyze': result=analyze(data)
            else: result=review(data)
            self.reply(200,result)
        except (ValueError,TypeError,KeyError,RecursionError) as e:
            self.reply(400,dict(error=str(e)[:250]))
        except ConnectionError as e:
            self.reply(502,dict(error=str(e)))

if __name__=='__main__':
    host=os.getenv('HOST','127.0.0.1')
    try: server=ThreadingHTTPServer((host,int(os.getenv('PORT','8765'))),Handler)
    except OSError:
        if 'PORT' in os.environ: raise
        server=ThreadingHTTPServer((host,0),Handler)
    url='http://127.0.0.1:'+str(server.server_port)
    print(url,flush=True)
    if '--no-browser' not in sys.argv: webbrowser.open(url)
    try: server.serve_forever()
    except KeyboardInterrupt: server.server_close()

