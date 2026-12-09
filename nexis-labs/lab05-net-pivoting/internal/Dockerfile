# Internal target: only on the management net; no route from the student's box.
FROM python:3.12-slim
RUN mkdir -p /srv && printf '%s' 'NEXIS{t4nn3l_thr0ugh_th3_jump_h0st}' > /srv/flag.txt && \
    printf '%s\n' 'import http.server,socketserver' \
      'class H(http.server.BaseHTTPRequestHandler):' \
      ' def do_GET(s):' \
      '  s.send_response(200); s.end_headers()' \
      '  s.wfile.write(open("/srv/flag.txt","rb").read())' \
      ' def log_message(s,*a): pass' \
      'socketserver.TCPServer(("0.0.0.0",8080),H).serve_forever()' > /srv/app.py
EXPOSE 8080
CMD ["python3","/srv/app.py"]
