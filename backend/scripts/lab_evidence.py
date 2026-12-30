"""Repeat the lab checks from the GP2 report on this computer.

Run from GP2_Demo\\backend after setup:
    .\\.venv\\Scripts\\python.exe "path\\to\\lab_evidence.py"

Uses its own server on port 8010 and a temporary copy of nexis-demo.db, so the demo data
is not changed. Removes only the containers it started. Writes lab_evidence.txt beside this file.
"""
import json
import os
import platform
import sqlite3
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

import docker

URL, PASSWORD = "http://127.0.0.1:8010/api", "Evidence-Only-2027"
lines, failed, started = [], 0, []


def say(text):
    print(text, flush=True)
    lines.append(text)


def check(name, ok, detail):
    global failed
    failed += not ok
    say("%s  %s: %s" % ("PASS" if ok else "FAIL", name, detail))


def api(method, path, token=None, body=None):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = "Bearer " + token
    request = urllib.request.Request(URL + path, method=method, headers=headers,
                                     data=json.dumps(body).encode() if body else None)
    try:
        with urllib.request.urlopen(request, timeout=60) as answer:
            return answer.status, json.load(answer)
    except urllib.error.HTTPError as error:
        return error.code, json.load(error)


def student(name):
    email = name + "@evidence-test.com"
    api("POST", "/auth/register", body={"email": email, "password": PASSWORD, "full_name": "Evidence Student"})
    return api("POST", "/auth/login", body={"email": email, "password": PASSWORD})[1]["access_token"]


def main(db_file):
    engine = docker.from_env()

    def sql(text, *values):
        db = sqlite3.connect(db_file, timeout=30)
        try:
            row = db.execute(text, values).fetchone()
            db.commit()
            return row[0] if row else None
        finally:
            db.close()

    def start(kind, token):
        code, answer = api("POST", kind["start"], token)
        if code != 201:
            sys.exit("Could not start the %s lab: %s %s" % (kind["name"], code, answer))
        container = sql("select container_id from lab_sessions where id=?", answer["session_id"])
        started.append(container)
        return answer["session_id"], container

    def exists(container):
        try:
            engine.containers.get(container)
            return True
        except docker.errors.NotFound:
            return False

    def inside(container, command, user=""):
        result = engine.containers.get(container).exec_run(["sh", "-c", command], user=user)
        return result.output.decode(errors="replace").strip()

    say("System: %s, Python %s, Docker %s" % (platform.platform(), platform.python_version(), engine.version()["Version"]))
    a, b = student("a"), student("b")
    linux = api("GET", "/linux-labs/catalog", a)[1][0]["id"]
    general = next(c["id"] for c in api("GET", "/challenges", a)[1] if c["title"] == "SQL Injection Basics")
    kinds = [{"name": "general", "start": "/labs/start/%d" % general, "stop": "/labs/%d", "mb": 128},
             {"name": "Linux", "start": "/linux-labs/start/%d" % linux, "stop": "/linux-labs/%d", "mb": 256}]

    check("Start without signing in", api("POST", kinds[1]["start"])[0] == 401, "HTTP 401 expected")
    for kind in kinds:
        name, times = kind["name"], []
        for _ in range(20):
            begin = time.perf_counter()
            session, _container = start(kind, a)
            times.append(time.perf_counter() - begin)
            api("DELETE", kind["stop"] % session, a)
        check("FR1 %s, 20 starts" % name, max(times) < 30, "first %.2f s, longest %.2f s" % (times[0], max(times)))

        one, box_a = start(kind, a)
        two, box_b = start(kind, b)
        nets = [inside(box, "ls /sys/class/net") for box in (box_a, box_b)]
        check("FR2 %s, two students" % name, box_a != box_b and nets == ["lo", "lo"], "separate containers, interfaces %s" % nets)
        check("%s second lab, same student" % name, api("POST", kind["start"], a)[0] == 409, "HTTP 409 expected")
        check("%s stop by another student" % name, api("DELETE", kind["stop"] % one, b)[0] == 404, "HTTP 404 expected")
        info = engine.containers.get(box_a).attrs
        host = info["HostConfig"]
        limits = (host["ReadonlyRootfs"], host["CapDrop"], host["SecurityOpt"], host["Memory"], host["NanoCpus"],
                  host["PidsLimit"], info["Config"]["User"])
        check("%s limits" % name, limits == (True, ["ALL"], ["no-new-privileges:true"], kind["mb"] * 1024 ** 2,
                                             500000000, 64, "10001:10001"),
              "read-only=%s cap_drop=%s security=%s memory=%s nano_cpus=%s pids=%s user=%s" % limits)
        answer = inside(box_a, "touch /etc/test", user="0")
        check("%s write as root" % name, "Read-only file system" in answer, answer)
        api("DELETE", kind["stop"] % one, a)
        api("DELETE", kind["stop"] % two, b)
        check("FR2 %s removed on stop" % name, not exists(box_a) and not exists(box_b), "both containers gone")

    session, box = start(kinds[0], a)
    solved = api("POST", "/challenges/%d/submit" % general, a, {"flag": "NEXIS{demo_sql_injection}"})[1].get("correct")
    say("INFO  FR2 known gap: flag accepted=%s, container still running=%s" % (solved, exists(box)))
    api("DELETE", kinds[0]["stop"] % session, a)

    waiting = []
    for kind, token in zip(kinds, (a, b)):
        session, box = start(kind, token)
        sql("update lab_sessions set started_at=datetime(started_at,'-61 minutes') where id=?", session)
        waiting.append((kind["name"], session, box))
    say("...   waiting up to 80 s for automatic cleanup, start time moved back 61 minutes")
    begin = time.time()
    while time.time() - begin < 80 and any(exists(box) for _n, _s, box in waiting):
        time.sleep(1)
    time.sleep(2)
    for name, session, box in waiting:
        status = sql("select status from lab_sessions where id=?", session)
        check("FR2 %s expiry" % name, status == "expired" and not exists(box), "status %s, container gone=%s" % (status, not exists(box)))


if __name__ == "__main__":
    source = Path("nexis-demo.db")
    if not source.is_file() or not Path("app/main.py").is_file():
        sys.exit("Run this from GP2_Demo\\backend after setup_demo has finished.")
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        copy = Path(folder) / "evidence.db"
        old, new = sqlite3.connect(source), sqlite3.connect(copy)
        old.backup(new)
        old.close()
        new.close()
        env = dict(os.environ, NEXIS_DATABASE_URL="sqlite:///" + copy.as_posix())
        with open(Path(folder) / "server.log", "w") as log:
            server = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8010"],
                                      env=env, stdout=log, stderr=log)
        try:
            for _ in range(60):
                if server.poll() is not None:
                    sys.exit("The test server did not start. Is port 8010 in use?")
                try:
                    api("GET", "/health")
                    break
                except OSError:
                    time.sleep(0.5)
            main(str(copy))
            say("RESULT: %s" % ("ALL PASSED" if not failed else "%d FAILED" % failed))
        finally:
            server.terminate()
            server.wait(15)
            for container in started:
                try:
                    docker.from_env().containers.get(container).remove(force=True)
                except docker.errors.APIError:
                    pass
            Path(__file__).with_name("lab_evidence.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
