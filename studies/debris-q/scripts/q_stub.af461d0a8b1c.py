"""q_stub.py - cft-debris DEBRIS-Q: the local stub server that stands in for CelesTrak in Q1 (DEBRIS-Q's plan, gate Q1).
It listens on 127.0.0.1 only and serves DEBRIS-H's recorded slot files (the ledger's debris-h box r2 svc/fetch/slotNN)
by a script, with planted faults: HTTP 500, 503, 403 and 429, no response (a sleep past the client's 60 s), a body that
fails its check, and a planted group change (a catalogue number dropped from a group's file, or a row added under a new
one). Standard library only. It makes no outside request.

cft-debris, MIT licence (see LICENSE at the repository root). Written by DEBRIS-Q, 2026-12-14.

usage: python -I -B tests/q_stub.py --script SCRIPT.json --dir <its folder, new or empty> [--port 0]
  SCRIPT.json: {"slots": [{"src": <a folder of gp-<group>.csv>, "fault": {"group": G, "kind": K}, "drop": {G: [cat]},
                "add": {G: [{"from_cat": C, "cat": NEW, "name": NAME}]}}, ...]}; slot k of the script answers the k-th
                request for stations and the requests after it, until the next request for stations. A request past the
                script's slots gets 404.
  The port chosen is written to <dir>/port.txt; every request is logged in <dir>/requests.tsv. It ends on a file
  <dir>/STOP (polled once a second).
"""
import argparse
import csv
import hashlib
import io
import json
import os
import sys
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

COLUMNS = ["OBJECT_NAME", "OBJECT_ID", "EPOCH", "MEAN_MOTION", "ECCENTRICITY", "INCLINATION", "RA_OF_ASC_NODE",
           "ARG_OF_PERICENTER", "MEAN_ANOMALY", "EPHEMERIS_TYPE", "CLASSIFICATION_TYPE", "NORAD_CAT_ID", "ELEMENT_SET_NO",
           "REV_AT_EPOCH", "BSTAR", "MEAN_MOTION_DOT", "MEAN_MOTION_DDOT"]
SLEEP_NORESPONSE = 75.0


class State:
    def __init__(self, script, d):
        self.script, self.d = script, d
        self.k = 0               # the script's slot answering now (1-based once the first stations request came)
        self.lock = threading.Lock()


def body_for(sl, group):
    p = os.path.join(sl["src"], "gp-%s.csv" % group)
    raw = open(p, "rb").read()
    drop = set(int(x) for x in sl.get("drop", {}).get(group, []))
    add = sl.get("add", {}).get(group, [])
    if not drop and not add:
        return raw
    rd = list(csv.reader(io.StringIO(raw.decode("utf-8"), newline="")))
    head, rows = rd[0], [r for r in rd[1:] if r]
    assert head == COLUMNS
    out = [r for r in rows if int(r[11]) not in drop]
    for a in add:
        src = [r for r in rows if int(r[11]) == int(a["from_cat"])][0]
        r = list(src)
        r[11] = str(a["cat"])
        r[0] = a["name"]
        out.append(r)
    f = io.StringIO(newline="")
    w = csv.writer(f, lineterminator="\r\n")
    w.writerow(head)
    w.writerows(out)
    return f.getvalue().encode("utf-8")


def make_handler(st):
    class H(BaseHTTPRequestHandler):
        def log_message(self, fmt, *args):
            pass

        def log_req(self, outcome, n=0, sha=""):
            with st.lock:
                with open(os.path.join(st.d, "requests.tsv"), "ab") as f:
                    f.write(("%.3f\t%d\t%s\t%s\t%d\t%s\t%s\n" % (time.time(), st.k, self.path, outcome, n, sha,
                                                               self.headers.get("User-Agent", ""))).encode("utf-8"))

        def do_GET(self):
            q = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query)
            g = (q.get("GROUP") or [""])[0]
            with st.lock:
                if g == "stations":
                    st.k += 1
                k = st.k
            slots = st.script["slots"]
            if k < 1 or k > len(slots):
                self.log_req("404 past the script")
                self.send_error(404)
                return
            sl = slots[k - 1]
            fault = sl.get("fault") or {}
            if fault.get("group") == g:
                kind = fault["kind"]
                if kind in ("500", "503", "403", "429"):
                    self.log_req("planted HTTP %s" % kind)
                    self.send_response(int(kind))
                    if kind in ("429", "503"):
                        self.send_header("Retry-After", "900")
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return
                if kind == "timeout":
                    self.log_req("planted no response (sleep %g s)" % SLEEP_NORESPONSE)
                    time.sleep(SLEEP_NORESPONSE)
                    return
                if kind == "bad":
                    b = b"this is not CelesTrak's CSV\n"
                    self.log_req("planted bad body", len(b), hashlib.sha256(b).hexdigest())
                    self.send_response(200)
                    self.send_header("Content-Type", "text/csv")
                    self.send_header("Content-Length", str(len(b)))
                    self.end_headers()
                    self.wfile.write(b)
                    return
            try:
                b = body_for(sl, g)
            except OSError:
                self.log_req("404 no file")
                self.send_error(404)
                return
            self.log_req("200", len(b), hashlib.sha256(b).hexdigest())
            self.send_response(200)
            self.send_header("Content-Type", "text/csv")
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)
    return H


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--script", required=True)
    ap.add_argument("--dir", required=True)
    ap.add_argument("--port", type=int, default=0)
    a = ap.parse_args()
    os.makedirs(a.dir, exist_ok=True)
    script = json.load(open(a.script, "rb"))
    st = State(script, a.dir)
    srv = ThreadingHTTPServer(("127.0.0.1", a.port), make_handler(st))
    srv.daemon_threads = True
    port = srv.server_address[1]
    with open(os.path.join(a.dir, "port.txt"), "w", newline="\n") as f:
        f.write("%d\n" % port)
    with open(os.path.join(a.dir, "requests.tsv"), "ab") as f:
        f.write(("# q_stub.py sha256 %s; script sha256 %s; 127.0.0.1:%d; started %.3f\n# t\tslot\tpath\toutcome\tbytes\t"
                 "sha256\tuser_agent\n" % (hashlib.sha256(open(os.path.abspath(__file__), "rb").read()).hexdigest(),
                                           hashlib.sha256(open(a.script, "rb").read()).hexdigest(), port,
                                           time.time())).encode("utf-8"))
    th = threading.Thread(target=srv.serve_forever, daemon=True)
    th.start()
    print("q_stub: listening on 127.0.0.1:%d" % port, flush=True)
    while not os.path.exists(os.path.join(a.dir, "STOP")):
        time.sleep(1.0)
    srv.shutdown()
    print("q_stub: stopped", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
