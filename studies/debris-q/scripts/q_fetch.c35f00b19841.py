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

THE FIX OF 2026-12-17 (verifier-Q's defect: a slot's row was written only at its end, so a slot interrupted after a
request counted as not attempted and was requested again, without end, by the companion's tick loop):
- ONE ATTEMPT A SLOT, EVER. Before a slot's first request, run_slot appends (and fsyncs) a row "j begun" to slots.tsv.
  A slot is attempted if slots.tsv holds any row for it, or requests.tsv any request of it, or its slotNN folder exists
  (attempted(): the latest of the three); run_slot refuses any slot not after the latest attempted. So no request is
  made without a durable begun row for its slot, and no slot gets a second begun row: a slot's requests all come from
  one call of run_slot, which requests each group at most once. At most 4 requests a slot, whatever fails.
- ANY EXCEPTION after the begun row (the first request included: a body write that fails, a header not expected, a
  fault in the opener) ends the slot with a row "j fault", writes STOP with the exception's type and message, and
  alerts: no request until a person removes STOP, as for a 403 or 429. WHERE STOP CANNOT BE WRITTEN (fix 2), the row and
  the alert say so, run_slot returns ended (not stopped), and the fetcher tries the next slot when due; the begun row
  still bars this slot. A KeyboardInterrupt or SystemExit there writes a row "j interrupted" (no STOP) and goes on up.
  An exception before the begun row has made no request.
- A slot begun with no end row (its process ended mid-slot: a kill leaves nothing else) is INTERRUPTED: the companion,
  at its next tick, appends "j interrupted" (close_interrupted), counts it and alerts. No request of it is repeated; the
  next slot tries again when due. Its kept bodies are not checked (only an ok slot is); its sets are checked at the
  next good slot. Its last request may have no row in requests.tsv (the process ended before the row): the bound rests
  on the begun row, not on the request log.
- READING slots.tsv: read_slots() gives one row a slot, its end row (the last row that is not "begun"), else its begun
  row (status "begun": in progress, or interrupted until close_interrupted marks it); read_slot_rows() gives every row.
- append() starts a new line if the file's last byte is not a newline (a row cut short by a crash), so that a cut row
  can never swallow the next slot's begun row.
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
    lead = b""
    if os.path.exists(path) and os.path.getsize(path) > 0:
        with open(path, "rb") as f:
            f.seek(-1, 2)
            if f.read(1) != b"\n":
                lead = b"\n"         # a row cut short by a crash: the new row starts on its own line
    with open(path, "ab") as f:
        f.write(lead + (line + "\n").encode("utf-8"))
        f.flush()
        os.fsync(f.fileno())


def write_new(path, data):
    with open(path, "xb") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())


def read_slot_rows(d):
    """every row of slots.tsv, in order (a slot may have a begun row and then its end row)"""
    p = os.path.join(d, "slots.tsv")
    out = []
    if os.path.exists(p):
        for ln in open(p, encoding="utf-8"):
            q = ln.rstrip("\n").split("\t")
            if q and q[0].isdigit():
                out.append(q)
    return out


def read_slots(d):
    """one row a slot, by slot number: its end row (the last row that is not "begun"), else its begun row (status
    "begun": a slot in progress, or interrupted and not yet marked so)"""
    by = {}
    for q in read_slot_rows(d):
        j = int(q[0])
        if len(q) > 1 and q[1] == "begun":
            by.setdefault(j, q)
        else:
            by[j] = q
    return [by[j] for j in sorted(by)]


def attempted(d):
    """the latest slot attempted: any row of it in slots.tsv, any request of it in requests.tsv, or its slotNN folder"""
    js = [int(q[0]) for q in read_slot_rows(d)]
    js += [int(q[0]) for q in read_requests(d) if q and q[0].isdigit()]
    if os.path.isdir(d):
        js += [int(x[4:]) for x in os.listdir(d) if x.startswith("slot") and x[4:].isdigit()
               and os.path.isdir(os.path.join(d, x))]
    return max(js or [0])


def close_interrupted(d, now=time.time):
    """slots begun with no end row (their process ended mid-slot): each gets an end row "interrupted"; returns
    [(slot, note)]. Called by the companion before it fetches; never makes a request."""
    out = []
    for q in read_slots(d):
        if len(q) > 1 and q[1] == "begun":
            j = int(q[0])
            kept = sum(1 for r in read_requests(d) if r and r[0] == str(j) and len(r) > 13 and r[13] == "kept")
            note = ("begun at %s with no end row: the fetching process ended mid-slot; no request of it is repeated; "
                    "%d bodies kept, not checked; the next slot tries again" % (q[4] if len(q) > 4 else "?", kept))
            append(os.path.join(d, "slots.tsv"), "%d\tinterrupted\t%d\t%s\t%s\t%.3f" % (
                j, kept, note, q[4] if len(q) > 4 else "", now()))
            out.append((j, note))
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
    last = attempted(d)
    j = int((t - t0_unix) // slot_s)
    return j if j > last else None


def run_slot(d, j, t0_unix, seed_files, base=None, slot_s=SLOT_S, spacing_s=SPACING_S, opener=None, now=time.time,
             sleep=time.sleep):
    """One slot. Returns (status, note, alerts): status ok, refused, held, ended (an end of the slot, or a fault after
    the begun row whose STOP could not be written), stopped (a 403, a 429, or a fault after the begun row: STOP
    written). refused and held are returned before any begun row and any request."""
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
    last = attempted(d)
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
    # the begun row, durable before any request (the fix of 2026-12-17): from here the slot counts as attempted
    append(sl, "%d\tbegun\t0\tbefore its first request: the slot is attempted once, ever\t%.3f\t%.3f" % (j, t0, t0))
    alerts = []
    try:
        return _requests(d, j, plan, t0, seed_files, live, rq, sl, spacing_s, opener, now, sleep, alerts)
    except Exception as e:     # any fault after the begun row: STOP, a fault row, an alert; never a repeat request
        why = ("%s: %s" % (type(e).__name__, e)).replace("\t", " ").replace("\n", " ")
        status = "stopped"
        try:
            stop(d, "slot %d: a fault after its begun row: %s" % (j, why))
            note = "a fault after the slot's begun row (%s): STOP written; no request until a person removes it" % why
        except Exception as e2:       # STOP not written: the begun row still bars the slot; the next slot may be tried
            status = "ended"
            note = ("a fault after the slot's begun row (%s): STOP could NOT be written (%s: %s); the fetcher is NOT "
                    "stopped and tries the next slot when due; this slot is not requested again" % (
                        why, type(e2).__name__, e2))
        try:
            append(sl, "%d\tfault\t%d\t%s\t%.3f\t%.3f" % (j, sum(1 for r in read_requests(d) if r and r[0] == str(j)
                                                                   and len(r) > 13 and r[13] == "kept"),
                                                         note.replace("\t", " "), t0, now()))
        except Exception:
            pass              # the begun row stands: the slot is attempted, and STOP (if written) holds the fetcher
        alerts.append("slot %d: %s" % (j, note))
        return status, "fault: %s" % why, alerts
    except (KeyboardInterrupt, SystemExit):
        try:
            append(sl, "%d\tinterrupted\t0\tinterrupted in this process (KeyboardInterrupt or SystemExit); no request of "
                       "it is repeated\t%.3f\t%.3f" % (j, t0, now()))
        except Exception:
            pass
        raise


def _requests(d, j, plan, t0, seed_files, live, rq, sl, spacing_s, opener, now, sleep, alerts):
    """the slot's requests, each group once, after its begun row (run_slot's guarded part)"""
    sdir = os.path.join(d, "slot%02d" % j)
    os.makedirs(sdir, exist_ok=True)
    bodies = 0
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
