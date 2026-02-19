from __future__ import annotations

from http.server import BaseHTTPRequestHandler, HTTPServer
import cgi


HTML = """<!doctype html>
<html>
  <head>
    <meta charset='utf-8'/>
    <title>Upload Test Target</title>
    <style>
      body{font-family:system-ui, sans-serif; margin:24px;}
      input,button{font-size:16px; padding:8px; margin:6px 0;}
      #result{margin-top:14px; padding:10px; border:1px solid #ccc;}
    </style>
  </head>
  <body>
    <h1>Dry-run Upload Target</h1>
    <form action='/upload' method='post' enctype='multipart/form-data'>
      <div><label>Title</label><br/><input id='title' name='title' type='text' /></div>
      <div><label>File</label><br/><input id='file' name='file' type='file' accept='image/png' /></div>
      <button id='submit' type='submit'>Submit</button>
    </form>
    <div id='result'>Waiting…</div>
  </body>
</html>"""


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):  # noqa: N802
        if self.path != "/":
            self.send_response(404)
            self.end_headers()
            return
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(HTML.encode("utf-8"))

    def do_POST(self):  # noqa: N802
        if self.path != "/upload":
            self.send_response(404)
            self.end_headers()
            return

        form = cgi.FieldStorage(fp=self.rfile, headers=self.headers, environ={
            "REQUEST_METHOD": "POST",
            "CONTENT_TYPE": self.headers.get("Content-Type"),
        })

        title = form.getvalue("title", "")
        file_item = form["file"] if "file" in form else None
        ok = bool(title) and file_item is not None

        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()

        msg = "OK" if ok else "FAIL"
        out = f"<div id='result'>{msg}: title_len={len(title)} file={'yes' if file_item is not None else 'no'}</div>"
        self.wfile.write(out.encode("utf-8"))


def main():
    httpd = HTTPServer(("127.0.0.1", 8765), Handler)
    print("Test target running: http://127.0.0.1:8765/")
    httpd.serve_forever()


if __name__ == "__main__":
    main()
