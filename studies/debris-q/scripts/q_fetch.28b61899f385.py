"""q_fetch.py - cft-debris DEBRIS-Q: the fetcher of CelesTrak's updates for the v1.0 service, one slot a call, run by
the Windows companion (tests/q_win.py) on the desktop. Standard library only.

cft-debris, MIT licence (see LICENSE at the repository root). Written by DEBRIS-Q, 2026-12-14, as a COPY of DEBRIS-H's
tests/h_fetch.py (cft-debris's own, MIT): its query, groups, order, spacing, compression, User-Agent, redirect rule,
body check, file names and request log are unchanged; h_fetch.py stays as it was. What differs is the failure rule,
DEBRIS-Q's plan section 5 (H stopped for good at any failure):

THE RULES, fixed here before any data:
- Slot j (j = 1, 2, ...) is due at t0 + j x slot_s (slot_s 10,800 s; another value only in a test). No request is made
  in a slot whose time has not come, in a slot attempted already, in a slot earlier than one attempted, or while the
  stop file <fetch dir>/STOP exists. When several slots are due (the companion was down), only the latest is attempted;
  the ones before it are written to slots.tsv as "missed" with no request.
- A slot requests the four groups' CSV in the order stations, fengyun-1c-debris, iridium-33-debris, cosmos-2251-debris,
  each 10 s after the previous one started (another spacing only in a test), each URL
  https://celestrak.org/NORAD/elements/gp.php?GROUP=<group>&FORMAT=csv (live: any other host refused; a test takes a
  base on 127.0.0.1 only). Accept-Encoding gzip, the fixed generic User-Agent, no redirect followed, nothing retried.
- A response that is not HTTP 200, a body that fails its check, or no response within 60 s ENDS THE SLOT: no further
  request in it, and an alert for a person. Such a slot is counted, and the next slot tries again.
- After a 500 or 503, nothing is requested for at least 15 minutes (900 s) from that response: a slot due in that time
  waits until it has passed (the next slot is 3 hours later in a live run).
- A 403 or 429 writes STOP: the fetcher makes no request until a person removes it (Logan's word), and it alerts.
- The body's check is H's: UTF-8 CSV, the 17 columns in order, at least one row, every row 17 fields; findings (rows of
  another ephemeris type, under half the previous body's rows, equal to the previous body) are logged, not refused.
- Every request is logged in requests.tsv (slot, group, URL, time, outcome, sizes, SHA-256, encoding, file, Date,
  Last-Modified, rows, kept, other rows, findings, and here the rule that followed); every slot in slots.tsv.
"""
import csv
import gzip
import hashlib
import http.client
import io
import os
import socket
import time
import urllib.error
import urllib.parse
import urllib.request

UA = "cft-debris-research-client/1.1 (low-volume: four CSV files every 3 hours)"
LIVE = "https://celestrak.org/NORAD/elements/gp.php"
GROUPS = ["stations", "fengyun-1c-debris", "iridium-33-debris", "cosmos-2251-debris"]
COLUMNS = ["OBJECT_NAME", "OBJECT_ID", "EPOCH", "MEAN_MOTION", "ECCENTRICITY", "INCLINATION", "RA_OF_ASC_NODE",
           "ARG_OF_PERICENTER", "MEAN_ANOMALY", "EPHEMERIS_TYPE", "CLASSIFICATION_TYPE", "NORAD_CAT_ID", "ELEMENT_SET_NO",
           "REV_AT_EPOCH", "BSTAR", "MEAN_MOTION_DOT", "MEAN_MOTION_DDOT"]
SLOT_S = 3 * 3600.0
SPACING_S = 10.0
TIMEOUT_S = 60.0
HOLD_S = 900.0
HOLD_CODES = (500, 503)
STOP_CODES = (403, 429)
RQ_HEAD = ("# slot\tgroup\turl\tt_request\toutcome\twire_bytes\tbody_bytes\tsha256\tcontent_encoding\tfile\tdate\t"
           "last_modified\trows\tkept\trows_other_type\tfindings\trule")
SL_HEAD = "# slot\tstatus\tbodies\tnote\tt_start\tt_end"


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None  # a 3xx then surfaces as an HTTPError: not 200, so the slot ends


OPENER = urllib.request.build_opener(NoRedirect)


def url_ok(url, live):
    u = urllib.parse.urlsplit(url)
    if live:
        return u.scheme == "https" and u.hostname == "celestrak.org" and u.port is None and not u.username and not u.password
    return u.scheme == "http" and u.hostname == "127.0.0.1" and not u.username and not u.password


def urls(base, live):
    b = LIVE if live else base
    return [(g, "%s?GROUP=%s&FORMAT=csv" % (b, g)) for g in GROUPS]


def check_body(body):
    """(ok, reason, rows, rows of another ephemeris type): h_fetch.py's check, unchanged"""
    try:
        txt = body.decode("utf-8")
    except UnicodeDecodeError:
        return False, "not UTF-8", 0, 0
    try:
        rd = csv.reader(io.StringIO(txt, newline=""))
        head = next(rd, None)
        if head != COLUMNS:
            return False, "the header is not the 17 columns", 0, 0
        n = other = 0
        for r in rd:
            if not r:
                continue
            if len(r) != 17:
                return False, "a row of %d fields" % len(r), n, other
            n += 1
            if r[9] != "0":
                other += 1
    except csv.Error as e:
        return False, "csv: %s" % e, 0, 0
    if n < 1:
        return False, "no rows", 0, 0
    return True, "", n, other


def append(path, line):
    with open(path, "ab") as f:
        f.write((line + "\n").encode("utf-8"))
        f.flush()
        os.fsync(f.fileno())


def write_new(path, data):
    with open(path, "xb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())


def read_slots(d):
    p = os.path.join(d, "slots.tsv")
    out = []
    if os.path.exists(p):
        for ln in open(p, encoding="utf-8"):
            q = ln.rstrip("\n").split("\t")
            if q and q[0].isdigit():
                out.append(q)
    return out


def read_requests(d):
    p = os.path.join(d, "requests.tsv")
    out = []
    if os.path.exists(p):
        for ln in open(p, encoding="utf-8"):
            if ln.startswith("#") or not ln.strip():
                continue
            out.append(ln.rstrip("\n").split("\t"))
    return out


def previous_body(d, g, seed_files):
    """the group's latest body kept before this slot, else the seed fetch's (seed_files[g])"""
    last = None
    for q in read_requests(d):
        if len(q) > 13 and q[1] == g and q[4] == "200" and q[13] == "kept":
            last = os.path.join(d, q[9])
    if last is None:
        last = seed_files.get(g)
    if last is None or not os.path.exists(last):
        return None, None
    b = open(last, "rb").read()
    return check_body(b)[2], hashlib.sha256(b).hexdigest()


def hold_until(d):
    """the end of the 15-minute hold after the latest 500 or 503 (0 if none)"""
    t = 0.0
    for q in read_requests(d):
        if len(q) > 4 and q[4].isdigit() and int(q[4]) in HOLD_CODES:
            t = max(t, float(q[3]) + HOLD_S)
    return t


def stop(d, why):
    p = os.path.join(d, "STOP")
    if not os.path.exists(p):
        write_new(p, ("STOP at %s: %s\n" % (time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), why)).encode("utf-8"))


def due_slot(d, t0_unix, slot_s, t):
    """the slot to attempt at time t (None if none): the latest due slot after the last attempted one"""
    done = read_slots(d)
    last = max([int(q[0]) for q in done] or [0])
    j = int((t - t0_unix) // slot_s)
    return j if j > last else None


def run_slot(d, j, t0_unix, seed_files, base=None, slot_s=SLOT_S, spacing_s=SPACING_S, opener=None, now=time.time,
             sleep=time.sleep):
    """One slot. Returns (status, note, alerts): status ok, refused, held, ended, stopped."""
    live = base is None
    opener = opener or OPENER
    os.makedirs(d, exist_ok=True)
    rq = os.path.join(d, "requests.tsv")
    if not os.path.exists(rq):
        append(rq, RQ_HEAD)
    sl = os.path.join(d, "slots.tsv")
    if not os.path.exists(sl):
        append(sl, SL_HEAD)
    t0 = now()
    if os.path.exists(os.path.join(d, "STOP")):
        return "refused", "the stop file exists (no request until a person removes it)", []
    done = read_slots(d)
    last = max([int(q[0]) for q in done] or [0])
    if j < 1 or j <= last:
        return "refused", "slot %d is not after the last attempted (%d)" % (j, last), []
    due = t0_unix + j * slot_s
    if t0 < due:
        return "refused", "slot %d is due at %.3f, %.0f s from now" % (j, due, due - t0), []
    hu = hold_until(d)
    if t0 < hu:
        return "held", "a 500 or 503 at %.3f: nothing is requested until %.3f (%.0f s from now)" % (hu - HOLD_S, hu,
                                                                                                   hu - t0), []
    plan = urls(base, live)
    for g, u in plan:
        if not url_ok(u, live):
            return "refused", "%s mode refuses %s" % ("live" if live else "test", u), []
    for k in range(last + 1, j):
        append(sl, "%d\tmissed\t0\tnot attempted: slot %d was due when a request could next be made\t%.3f\t%.3f" % (
            k, j, t0, t0))
    sdir = os.path.join(d, "slot%02d" % j)
    os.makedirs(sdir, exist_ok=True)
    bodies = 0
    alerts = []
    t_req = None
    for i, (g, u) in enumerate(plan):
        if i:
            wait = t_req + spacing_s - now()
            if wait > 0:
                sleep(wait)
        t_req = now()
        req = urllib.request.Request(u, headers={"User-Agent": UA, "Accept-Encoding": "gzip"})
        code = hdr = raw = None
        try:
            with opener.open(req, timeout=TIMEOUT_S) as r:
                code, hdr, raw = r.status, r.headers, r.read()
        except urllib.error.HTTPError as e:
            code, hdr = e.code, e.headers
        except (urllib.error.URLError, socket.timeout, TimeoutError, ConnectionError, OSError,
                http.client.HTTPException) as e:
            why = "%s: %s" % (type(e).__name__, getattr(e, "reason", e))
            append(rq, "%d\t%s\t%s\t%.3f\tnoresponse\t\t\t\t\t\t\t\t\t\t\t%s\tthe slot ends; the next slot tries again" % (
                j, g, u, t_req, why.replace("\t", " ")))
            append(sl, "%d\tnoresponse\t%d\tno response for %s: %s\t%.3f\t%.3f" % (j, bodies, g, why.replace("\t", " "),
                                                                                 t0, now()))
            alerts.append("slot %d: no response for %s (%s): the slot ended; the next slot tries again" % (j, g, why))
            return "ended", "noresponse", alerts
        if code != 200:
            date = hdr.get("Date", "") if hdr else ""
            extra = "Location %s; Retry-After %s" % ((hdr.get("Location", "") if hdr else ""),
                                                     (hdr.get("Retry-After", "") if hdr else ""))
            if code in STOP_CODES:
                rule = "STOP: no request until a person's word"
                stop(d, "slot %d %s: HTTP %d" % (j, g, code))
                st = "stopped"
            elif code in HOLD_CODES:
                rule = "the slot ends; nothing requested for 900 s; the next slot tries again"
                st = "ended"
            else:
                rule = "the slot ends; the next slot tries again"
                st = "ended"
            append(rq, "%d\t%s\t%s\t%.3f\t%d\t\t\t\t\t\t%s\t\t\t\t\tthe response is not 200 (%s)\t%s" % (
                j, g, u, t_req, code, date, extra, rule))
            append(sl, "%d\t%s\t%d\tHTTP %d for %s; %s\t%.3f\t%.3f" % (j, "stopped" if st == "stopped" else "http%d" % code,
                                                                     bodies, code, g, rule, t0, now()))
            alerts.append("slot %d: HTTP %d for %s: %s" % (j, code, g, rule))
            return st, "HTTP %d" % code, alerts
        enc = (hdr.get("Content-Encoding") or "").strip().lower()
        wire = len(raw)
        reason = ""
        body = raw
        if enc == "gzip":
            try:
                body = gzip.decompress(raw)
            except (OSError, EOFError) as e:
                reason = "gzip: %s" % e
        elif enc not in ("", "identity"):
            reason = "Content-Encoding %s" % enc
        ok, why, nrows, nother = (False, reason, 0, 0) if reason else check_body(body)
        sha = hashlib.sha256(body).hexdigest()
        if not ok:
            fn = "slot%02d/rejected-gp-%s.body" % (j, g)
            write_new(os.path.join(d, fn), body)
            append(rq, "%d\t%s\t%s\t%.3f\t200\t%d\t%d\t%s\t%s\t%s\t%s\t%s\t%d\trejected\t%d\tthe body fails its check: %s\t"
                       "the slot ends; the next slot tries again" % (
                           j, g, u, t_req, wire, len(body), sha, enc or "none", fn, hdr.get("Date", ""),
                           hdr.get("Last-Modified", ""), nrows, nother, why))
            append(sl, "%d\tbody\t%d\tthe body for %s fails its check: %s\t%.3f\t%.3f" % (j, bodies, g, why, t0, now()))
            alerts.append("slot %d: the body for %s fails its check (%s): the slot ended" % (j, g, why))
            return "ended", "body", alerts
        prows, psha = previous_body(d, g, seed_files)
        find = []
        if nother:
            find.append("FINDING %d rows of another ephemeris type (kept, never checked)" % nother)
        if prows is not None and nrows < 0.5 * prows:
            find.append("FINDING %d rows, under half the previous body's %d" % (nrows, prows))
        if psha is not None and psha == sha:
            find.append("FINDING equal to the previous body")
        fn = "slot%02d/gp-%s.csv" % (j, g)
        write_new(os.path.join(d, fn), body)
        bodies += 1
        append(rq, "%d\t%s\t%s\t%.3f\t200\t%d\t%d\t%s\t%s\t%s\t%s\t%s\t%d\tkept\t%d\t%s\tkept" % (
            j, g, u, t_req, wire, len(body), sha, enc or "none", fn, hdr.get("Date", ""), hdr.get("Last-Modified", ""),
            nrows, nother, "; ".join(find)))
    append(sl, "%d\tok\t%d\t\t%.3f\t%.3f" % (j, bodies, t0, now()))
    return "ok", "", alerts
