import os
from datetime import date
from flask import Flask, abort, flash, redirect, render_template, request
from jinja2 import DictLoader
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from database import engine

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "dev-secret-change-me")

STATUSES = ["submitted", "under review", "accepted", "rejected", "withdrawn"]

class RuleError(Exception):
    pass

def q(conn, sql, **p):
    return conn.execute(text(sql), p).mappings().all()

def one(conn, sql, **p):
    return conn.execute(text(sql), p).mappings().first()

def clean(v):
    v = (v or "").strip()
    return v or None

def req(f, name):
    v = clean(f.get(name))
    if v is None:
        raise RuleError(f"'{name}' is required.")
    return v

def req_int(f, name):
    try:
        return int(req(f, name))
    except ValueError:
        raise RuleError(f"'{name}' must be a whole number.")

def csv_list(v):
    seen, out = set(), []
    for x in (v or "").split(","):
        x = x.strip()
        if x and x.lower() not in seen:
            seen.add(x.lower())
            out.append(x)
    return out

def opts(conn, sql):
    return [(r[0], r[1]) for r in conn.execute(text(sql)).all()]

def db_message(e):
    o = e.orig
    kinds = {"23505": "Duplicate value (unique constraint)",
             "23503": "Foreign-key constraint (missing or still-referenced record)",
             "23514": "CHECK constraint failed", "23502": "Required value missing (NOT NULL)",
             "22007": "Invalid date/time", "22008": "Invalid date/time", "22P02": "Invalid value format"}
    first = str(o).strip().splitlines()[0]
    return f"{kinds.get(getattr(o, 'pgcode', None), 'Database error')}: {first}"

def attempt(fn):
    try:
        with engine.begin() as conn:
            return fn(conn), None
    except RuleError as e:
        return None, str(e)
    except DBAPIError as e:
        return None, db_message(e)

def act(fn, back, ok="Done."):
    _, err = attempt(fn)
    flash(err or ok, "error" if err else "ok")
    return redirect(back)

def listing(title, base, sql, detail=False):
    with engine.connect() as c:
        res = c.execute(text(sql))
        headers, rows = list(res.keys()), [tuple(r) for r in res.fetchall()]
    return render_template("list.html", title=title, base=base, headers=headers, rows=rows, detail=detail)

def crud_form(title, base, fields, saver, loader=None, rid=None):
    with engine.connect() as c:
        flds = fields(c, rid is None)
        values = {}
        if rid is not None:
            values = loader(c, rid)
            if values is None:
                abort(404)
    if request.method == "POST":
        _, err = attempt(lambda conn: saver(conn, request.form, rid))
        if not err:
            flash("Saved.", "ok")
            return redirect(base)
        flash(err, "error")
        values = request.form.to_dict()
    return render_template("form.html", title=title, fields=flds, values=values, cancel=base)

def crud_delete(base, table, idcol, rid):
    def go(conn):
        r = conn.execute(text(f"DELETE FROM {table} WHERE {idcol} = :i"), {"i": rid})
        if r.rowcount == 0:
            raise RuleError("Record not found.")
    return act(go, base, "Deleted.")

def check_no_self_review(conn, pid):
    bad = q(conn, """SELECT u.given_name || ' ' || u.surname AS name
                     FROM review rv
                     JOIN paper_author pa ON pa.paper_id = rv.paper_id AND pa.author_id = rv.reviewer_id
                     JOIN app_user u ON u.user_id = rv.reviewer_id
                     WHERE rv.paper_id = :p""", p=pid)
    if bad:
        raise RuleError(f"Self-review rejected: {bad[0]['name']} has reviewed paper {pid} "
                        f"and therefore cannot be one of its authors.")

def check_session_assignment(conn, pid):
    p = one(conn, """SELECT p.status, p.session_id, t.conference_id AS track_conf, s.conference_id AS session_conf
                     FROM paper p JOIN track t ON t.track_id = p.track_id
                     LEFT JOIN conference_session s ON s.session_id = p.session_id
                     WHERE p.paper_id = :p""", p=pid)
    if p["session_id"] is None:
        return
    if p["status"] != "accepted":
        raise RuleError("Invalid session assignment: only accepted papers can be scheduled in a session.")
    if p["track_conf"] != p["session_conf"]:
        raise RuleError("Invalid session assignment: the paper's track and the session belong to "
                        "different conferences.")

def user_fields(c, creating):
    return [dict(name="given_name", label="Given name", kind="text"),
            dict(name="surname", label="Surname", kind="text"),
            dict(name="email", label="E-mail (unique)", kind="text"),
            dict(name="affiliation", label="Affiliation", kind="text"),
            dict(name="country", label="Country", kind="text"),
            dict(name="phone_number", label="Phone (optional)", kind="text"),
            dict(name="is_author", label="Has author profile", kind="checkbox"),
            dict(name="orcid", label="ORCID (optional, 0000-0000-0000-0000)", kind="text"),
            dict(name="research_areas", label="Research areas", kind="text", help="comma-separated"),
            dict(name="is_reviewer", label="Has reviewer profile", kind="checkbox"),
            dict(name="years_experience", label="Years of reviewing experience", kind="number"),
            dict(name="expertise", label="Expertise areas", kind="text", help="comma-separated")]

def user_values(c, uid):
    u = one(c, "SELECT * FROM app_user WHERE user_id = :u", u=uid)
    if not u:
        return None
    v = dict(u)
    a = one(c, "SELECT orcid FROM author WHERE author_id = :u", u=uid)
    r = one(c, "SELECT years_experience FROM reviewer WHERE reviewer_id = :u", u=uid)
    v["is_author"], v["orcid"] = a is not None, (a["orcid"] if a else "")
    v["research_areas"] = ", ".join(x["area_label"] for x in q(
        c, "SELECT area_label FROM author_research_area WHERE author_id = :u ORDER BY 1", u=uid))
    v["is_reviewer"], v["years_experience"] = r is not None, (r["years_experience"] if r else "")
    v["expertise"] = ", ".join(x["area_label"] for x in q(
        c, "SELECT area_label FROM reviewer_expertise WHERE reviewer_id = :u ORDER BY 1", u=uid))
    return v

def save_user(conn, f, uid):
    d = dict(g=req(f, "given_name"), s=req(f, "surname"), e=req(f, "email").lower(),
             a=req(f, "affiliation"), c=req(f, "country"), p=clean(f.get("phone_number")))
    is_a, is_r = bool(f.get("is_author")), bool(f.get("is_reviewer"))
    if not (is_a or is_r):
        raise RuleError("A user must have an author profile, a reviewer profile, or both.")
    if uid is None:
        uid = conn.execute(text("""INSERT INTO app_user (given_name, surname, email, affiliation, country, phone_number)
                                   VALUES (:g, :s, :e, :a, :c, :p) RETURNING user_id"""), d).scalar_one()
    else:
        r = conn.execute(text("""UPDATE app_user SET given_name=:g, surname=:s, email=:e, affiliation=:a,
                                 country=:c, phone_number=:p WHERE user_id=:u"""), {**d, "u": uid})
        if r.rowcount == 0:
            raise RuleError("User not found.")
    if is_a:
        conn.execute(text("""INSERT INTO author (author_id, orcid) VALUES (:u, :o)
                             ON CONFLICT (author_id) DO UPDATE SET orcid = EXCLUDED.orcid"""),
                     {"u": uid, "o": clean(f.get("orcid"))})
        conn.execute(text("DELETE FROM author_research_area WHERE author_id = :u"), {"u": uid})
        for a in csv_list(f.get("research_areas")):
            conn.execute(text("INSERT INTO author_research_area VALUES (:u, :a)"), {"u": uid, "a": a})
    else:
        conn.execute(text("DELETE FROM author WHERE author_id = :u"), {"u": uid})
    if is_r:
        yrs = req_int(f, "years_experience")
        conn.execute(text("""INSERT INTO reviewer (reviewer_id, years_experience) VALUES (:u, :y)
                             ON CONFLICT (reviewer_id) DO UPDATE SET years_experience = EXCLUDED.years_experience"""),
                     {"u": uid, "y": yrs})
        conn.execute(text("DELETE FROM reviewer_expertise WHERE reviewer_id = :u"), {"u": uid})
        for a in csv_list(f.get("expertise")):
            conn.execute(text("INSERT INTO reviewer_expertise VALUES (:u, :a)"), {"u": uid, "a": a})
    else:
        conn.execute(text("DELETE FROM reviewer WHERE reviewer_id = :u"), {"u": uid})

@app.route("/users")
def users():
    return listing("Users", "/users", """
        SELECT u.user_id AS id, u.given_name || ' ' || u.surname AS name, u.email, u.affiliation, u.country,
               u.phone_number AS phone,
               CASE WHEN a.author_id IS NOT NULL THEN 'author ' ELSE '' END ||
               CASE WHEN r.reviewer_id IS NOT NULL THEN 'reviewer' ELSE '' END AS roles
        FROM app_user u LEFT JOIN author a ON a.author_id = u.user_id
        LEFT JOIN reviewer r ON r.reviewer_id = u.user_id ORDER BY u.user_id""")

@app.route("/users/new", methods=["GET", "POST"])
def user_new():
    return crud_form("New user", "/users", user_fields, save_user, user_values)

@app.route("/users/<int:rid>/edit", methods=["GET", "POST"])
def user_edit(rid):
    return crud_form(f"Edit user {rid}", "/users", user_fields, save_user, user_values, rid)

@app.post("/users/<int:rid>/delete")
def user_delete(rid):
    return crud_delete("/users", "app_user", "user_id", rid)

def paper_fields(c, creating):
    f = [dict(name="track_id", label="Track", kind="select", options=opts(
            c, """SELECT t.track_id, c.acronym || ' / ' || t.name FROM track t
                  JOIN conference c ON c.conference_id = t.conference_id ORDER BY t.track_id""")),
         dict(name="title", label="Title", kind="text"),
         dict(name="abstract", label="Abstract", kind="textarea"),
         dict(name="submission_date", label="Submission date (blank = today)", kind="date"),
         dict(name="status", label="Status", kind="select", options=[(s, s) for s in STATUSES]),
         dict(name="session_id", label="Session (blank = none)", kind="select", blank=True, options=opts(
            c, """SELECT s.session_id, c.acronym || ' / ' || s.title FROM conference_session s
                  JOIN conference c ON c.conference_id = s.conference_id ORDER BY s.session_id""")),
         dict(name="keywords", label="Keywords", kind="text", help="comma-separated"),
         dict(name="author_ids", label="Author user IDs in order", kind="text", help="e.g. 3,6 (first = position 1)"),
         dict(name="corresponding_id", label="Corresponding author user ID", kind="number")]
    if creating:
        f.append(dict(name="file_location", label="File location of version 1", kind="text"))
    return f

def paper_values(c, pid):
    p = one(c, "SELECT * FROM paper WHERE paper_id = :p", p=pid)
    if not p:
        return None
    v = dict(p)
    v["keywords"] = ", ".join(r["keyword"] for r in q(c, "SELECT keyword FROM paper_keyword WHERE paper_id=:p ORDER BY 1", p=pid))
    au = q(c, "SELECT author_id, is_corresponding FROM paper_author WHERE paper_id=:p ORDER BY author_position", p=pid)
    v["author_ids"] = ",".join(str(a["author_id"]) for a in au)
    v["corresponding_id"] = next((a["author_id"] for a in au if a["is_corresponding"]), "")
    return v

def save_paper(conn, f, pid):
    status = req(f, "status")
    if status not in STATUSES:
        raise RuleError("Invalid status.")
    d = dict(t=req_int(f, "track_id"), ti=req(f, "title"), ab=req(f, "abstract"),
             sd=clean(f.get("submission_date")) or date.today().isoformat(), st=status,
             se=int(f["session_id"]) if clean(f.get("session_id")) else None)
    try:
        ids = [int(x) for x in csv_list(f.get("author_ids"))]
    except ValueError:
        raise RuleError("Author IDs must be whole numbers separated by commas.")
    corr = req_int(f, "corresponding_id")
    if not ids:
        raise RuleError("A paper needs at least one author.")
    if len(set(ids)) != len(ids):
        raise RuleError("The same author is listed twice.")
    if corr not in ids:
        raise RuleError("The corresponding author must be one of the listed authors.")

    if pid is None:
        loc = req(f, "file_location")
        pid = conn.execute(text("""INSERT INTO paper (track_id, title, abstract, submission_date, status, session_id)
                                   VALUES (:t, :ti, :ab, :sd, :st, :se) RETURNING paper_id"""), d).scalar_one()
        conn.execute(text("INSERT INTO paper_version (paper_id, version_no, file_location) VALUES (:p, 1, :l)"),
                     {"p": pid, "l": loc})
    else:
        r = conn.execute(text("""UPDATE paper SET track_id=:t, title=:ti, abstract=:ab, submission_date=:sd,
                                 status=:st, session_id=:se WHERE paper_id=:p"""), {**d, "p": pid})
        if r.rowcount == 0:
            raise RuleError("Paper not found.")
    conn.execute(text("DELETE FROM paper_author WHERE paper_id = :p"), {"p": pid})
    for pos, aid in enumerate(ids, start=1):
        conn.execute(text("INSERT INTO paper_author VALUES (:p, :a, :pos, :c)"),
                     {"p": pid, "a": aid, "pos": pos, "c": aid == corr})
    conn.execute(text("DELETE FROM paper_keyword WHERE paper_id = :p"), {"p": pid})
    for k in csv_list(f.get("keywords")):
        conn.execute(text("INSERT INTO paper_keyword VALUES (:p, :k)"), {"p": pid, "k": k})
    check_no_self_review(conn, pid)
    check_session_assignment(conn, pid)

@app.route("/papers")
def papers():
    return listing("Papers", "/papers", """
        SELECT p.paper_id AS id, p.title, p.status, c.acronym AS conference, t.name AS track, p.session_id AS session
        FROM paper p JOIN track t ON t.track_id = p.track_id
        JOIN conference c ON c.conference_id = t.conference_id ORDER BY p.paper_id""", detail=True)

@app.route("/papers/new", methods=["GET", "POST"])
def paper_new():
    return crud_form("New paper", "/papers", paper_fields, save_paper, paper_values)

@app.route("/papers/<int:rid>/edit", methods=["GET", "POST"])
def paper_edit(rid):
    return crud_form(f"Edit paper {rid}", "/papers", paper_fields, save_paper, paper_values, rid)

@app.post("/papers/<int:rid>/delete")
def paper_delete(rid):
    return crud_delete("/papers", "paper", "paper_id", rid)

@app.route("/papers/<int:pid>")
def paper_detail(pid):
    with engine.connect() as c:
        p = one(c, """SELECT p.*, t.name AS track, cf.acronym FROM paper p JOIN track t ON t.track_id = p.track_id
                      JOIN conference cf ON cf.conference_id = t.conference_id WHERE p.paper_id = :p""", p=pid)
        if not p:
            abort(404)
        authors = q(c, """SELECT pa.author_position, u.user_id, u.given_name || ' ' || u.surname AS name, u.email,
                          pa.is_corresponding FROM paper_author pa JOIN app_user u ON u.user_id = pa.author_id
                          WHERE pa.paper_id = :p ORDER BY pa.author_position""", p=pid)
        kws = [r["keyword"] for r in q(c, "SELECT keyword FROM paper_keyword WHERE paper_id=:p ORDER BY 1", p=pid)]
        versions = q(c, "SELECT * FROM paper_version WHERE paper_id=:p ORDER BY version_no DESC", p=pid)
        reviews = q(c, """SELECT rv.review_id, u.given_name || ' ' || u.surname AS reviewer, rv.overall_score,
                          rv.recommendation FROM review rv JOIN app_user u ON u.user_id = rv.reviewer_id
                          WHERE rv.paper_id = :p ORDER BY rv.review_id""", p=pid)
    return render_template("paper.html", p=p, authors=authors, kws=kws, versions=versions, reviews=reviews)

@app.post("/papers/<int:pid>/versions")
def version_add(pid):
    def go(conn):
        loc = req(request.form, "file_location")
        vn = clean(request.form.get("version_no"))
        vn = int(vn) if vn else conn.execute(
            text("SELECT COALESCE(MAX(version_no), 0) + 1 FROM paper_version WHERE paper_id = :p"), {"p": pid}).scalar_one()
        conn.execute(text("""INSERT INTO paper_version (paper_id, version_no, file_location, change_note)
                             VALUES (:p, :v, :l, :n)"""),
                     {"p": pid, "v": vn, "l": loc, "n": clean(request.form.get("change_note"))})
    return act(go, f"/papers/{pid}", "Version added.")

@app.post("/papers/<int:pid>/versions/<int:vn>/update")
def version_update(pid, vn):
    def go(conn):
        r = conn.execute(text("""UPDATE paper_version SET file_location = :l, change_note = :n
                                 WHERE paper_id = :p AND version_no = :v"""),
                         {"l": req(request.form, "file_location"), "n": clean(request.form.get("change_note")),
                          "p": pid, "v": vn})
        if r.rowcount == 0:
            raise RuleError("Version not found.")
    return act(go, f"/papers/{pid}", "Version updated.")

@app.post("/papers/<int:pid>/versions/<int:vn>/delete")
def version_delete(pid, vn):
    def go(conn):
        n = conn.execute(text("SELECT COUNT(*) FROM paper_version WHERE paper_id = :p"), {"p": pid}).scalar_one()
        if n <= 1:
            raise RuleError("A paper must keep at least one version.")
        conn.execute(text("DELETE FROM paper_version WHERE paper_id = :p AND version_no = :v"), {"p": pid, "v": vn})
    return act(go, f"/papers/{pid}", "Version deleted.")

def review_fields(c, creating):
    return [dict(name="paper_id", label="Paper", kind="select", options=opts(
                c, "SELECT paper_id, paper_id || ': ' || title FROM paper ORDER BY paper_id")),
            dict(name="reviewer_id", label="Reviewer", kind="select", options=opts(
                c, """SELECT r.reviewer_id, r.reviewer_id || ': ' || u.given_name || ' ' || u.surname
                      FROM reviewer r JOIN app_user u ON u.user_id = r.reviewer_id ORDER BY r.reviewer_id""")),
            dict(name="overall_score", label="Overall score (1-5)", kind="number"),
            dict(name="recommendation", label="Recommendation", kind="select",
                 options=[("accept", "accept"), ("reject", "reject")]),
            dict(name="comments_for_authors", label="Comments for authors", kind="textarea"),
            dict(name="confidential_comments", label="Confidential comments (optional)", kind="textarea"),
            dict(name="review_submission_date", label="Submission date (blank = today)", kind="date")]

def review_values(c, rid):
    r = one(c, "SELECT * FROM review WHERE review_id = :r", r=rid)
    return dict(r) if r else None

def save_review(conn, f, rid):
    d = dict(p=req_int(f, "paper_id"), r=req_int(f, "reviewer_id"), s=req_int(f, "overall_score"),
             rec=req(f, "recommendation"), c=req(f, "comments_for_authors"),
             cc=clean(f.get("confidential_comments")),
             dt=clean(f.get("review_submission_date")) or date.today().isoformat())
    if one(conn, "SELECT 1 AS x FROM paper_author WHERE paper_id = :p AND author_id = :r", p=d["p"], r=d["r"]):
        raise RuleError("Self-review rejected: the reviewer is an author of this paper.")
    if not one(conn, """SELECT 1 AS x FROM paper p JOIN track t ON t.track_id = p.track_id
                        JOIN conference_reviewer cr ON cr.conference_id = t.conference_id
                        WHERE p.paper_id = :p AND cr.reviewer_id = :r""", p=d["p"], r=d["r"]):
        raise RuleError("The reviewer is not in the reviewer pool of this paper's conference.")
    if rid is None:
        conn.execute(text("""INSERT INTO review (paper_id, reviewer_id, overall_score, recommendation,
                             comments_for_authors, confidential_comments, review_submission_date)
                             VALUES (:p, :r, :s, :rec, :c, :cc, :dt)"""), d)
    else:
        res = conn.execute(text("""UPDATE review SET paper_id=:p, reviewer_id=:r, overall_score=:s, recommendation=:rec,
                                   comments_for_authors=:c, confidential_comments=:cc, review_submission_date=:dt
                                   WHERE review_id=:id"""), {**d, "id": rid})
        if res.rowcount == 0:
            raise RuleError("Review not found.")

@app.route("/reviews")
def reviews():
    return listing("Reviews", "/reviews", """
        SELECT rv.review_id AS id, rv.paper_id, p.title AS paper, rv.reviewer_id,
               u.given_name || ' ' || u.surname AS reviewer, rv.overall_score AS score, rv.recommendation,
               rv.review_submission_date AS submitted
        FROM review rv JOIN paper p ON p.paper_id = rv.paper_id JOIN app_user u ON u.user_id = rv.reviewer_id
        ORDER BY rv.review_id""")

@app.route("/reviews/new", methods=["GET", "POST"])
def review_new():
    return crud_form("New review", "/reviews", review_fields, save_review, review_values)

@app.route("/reviews/<int:rid>/edit", methods=["GET", "POST"])
def review_edit(rid):
    return crud_form(f"Edit review {rid}", "/reviews", review_fields, save_review, review_values, rid)

@app.post("/reviews/<int:rid>/delete")
def review_delete(rid):
    return crud_delete("/reviews", "review", "review_id", rid)

def session_fields(c, creating):
    return [dict(name="conference_id", label="Conference", kind="select", options=opts(
                c, "SELECT conference_id, acronym || ' - ' || name FROM conference ORDER BY conference_id")),
            dict(name="title", label="Title", kind="text"),
            dict(name="session_date", label="Date", kind="date"),
            dict(name="start_time", label="Start time", kind="time"),
            dict(name="end_time", label="End time", kind="time"),
            dict(name="room_label", label="Room", kind="text"),
            dict(name="chair_id", label="Chair (reviewer)", kind="select", options=opts(
                c, """SELECT r.reviewer_id, r.reviewer_id || ': ' || u.given_name || ' ' || u.surname
                      FROM reviewer r JOIN app_user u ON u.user_id = r.reviewer_id ORDER BY r.reviewer_id"""))]

def session_values(c, sid):
    s = one(c, "SELECT * FROM conference_session WHERE session_id = :s", s=sid)
    return dict(s) if s else None

def save_session(conn, f, sid):
    d = dict(c=req_int(f, "conference_id"), t=req(f, "title"), d=req(f, "session_date"),
             st=req(f, "start_time"), en=req(f, "end_time"), r=req(f, "room_label"), ch=req_int(f, "chair_id"))
    if not one(conn, "SELECT 1 AS x FROM conference_reviewer WHERE conference_id = :c AND reviewer_id = :ch",
               c=d["c"], ch=d["ch"]):
        raise RuleError("The chair must belong to the reviewer pool of the session's conference.")
    if sid is None:
        conn.execute(text("""INSERT INTO conference_session (conference_id, title, session_date, start_time, end_time,
                             room_label, chair_id) VALUES (:c, :t, :d, :st, :en, :r, :ch)"""), d)
        return
    res = conn.execute(text("""UPDATE conference_session SET conference_id=:c, title=:t, session_date=:d, start_time=:st,
                               end_time=:en, room_label=:r, chair_id=:ch WHERE session_id=:s"""), {**d, "s": sid})
    if res.rowcount == 0:
        raise RuleError("Session not found.")
    bad = q(conn, """SELECT p.paper_id FROM paper p JOIN track t ON t.track_id = p.track_id
                     WHERE p.session_id = :s AND (t.conference_id <> :c OR p.status <> 'accepted')""", s=sid, c=d["c"])
    if bad:
        raise RuleError("Invalid session change: scheduled paper(s) " + ", ".join(str(b["paper_id"]) for b in bad) +
                        " would no longer match this session's conference (or are not accepted).")

@app.route("/sessions")
def sessions():
    return listing("Sessions", "/sessions", """
        SELECT s.session_id AS id, c.acronym AS conference, s.title, s.session_date AS date, s.start_time AS start,
               s.end_time AS "end", s.room_label AS room, u.given_name || ' ' || u.surname AS chair,
               (SELECT COUNT(*) FROM paper p WHERE p.session_id = s.session_id) AS papers
        FROM conference_session s JOIN conference c ON c.conference_id = s.conference_id
        JOIN app_user u ON u.user_id = s.chair_id ORDER BY s.session_id""")

@app.route("/sessions/new", methods=["GET", "POST"])
def session_new():
    return crud_form("New session", "/sessions", session_fields, save_session, session_values)

@app.route("/sessions/<int:rid>/edit", methods=["GET", "POST"])
def session_edit(rid):
    return crud_form(f"Edit session {rid}", "/sessions", session_fields, save_session, session_values, rid)

@app.post("/sessions/<int:rid>/delete")
def session_delete(rid):
    return crud_delete("/sessions", "conference_session", "session_id", rid)

@app.route("/")
def index():
    with engine.connect() as c:
        counts = [(t, c.execute(text(f"SELECT COUNT(*) FROM {t}")).scalar_one())
                  for t in ["app_user", "paper", "paper_version", "review", "conference_session", "conference", "track"]]
    return render_template("index.html", counts=counts)

TEMPLATES = {
"base.html": """<!doctype html><meta charset="utf-8"><title>{{ title or 'Conference Manager' }}</title>
<style>body{font-family:sans-serif;margin:1.5rem;max-width:1150px}table{border-collapse:collapse}
td,th{border:1px solid #ccc;padding:4px 8px;vertical-align:top}.error{background:#fdd;padding:8px;margin:8px 0}
.ok{background:#dfd;padding:8px;margin:8px 0}label{display:block;margin:10px 0 2px}
input:not([type=checkbox]),select,textarea{width:440px}small{color:#666;display:block}form.inline{display:inline}</style>
<nav><b>Conference Manager</b> | <a href="/">Home</a> | <a href="/users">Users</a> | <a href="/papers">Papers</a> |
<a href="/reviews">Reviews</a> | <a href="/sessions">Sessions</a></nav>
{% for cat, msg in get_flashed_messages(with_categories=true) %}
<div class="{{ 'error' if cat == 'error' else 'ok' }}">{{ msg }}</div>{% endfor %}
{% block body %}{% endblock %}""",

"index.html": """{% extends "base.html" %}{% block body %}<h1>Research Conference Management</h1>
<p>Manage users, papers (authors, keywords, versions), reviews and sessions.</p>
<table><tr><th>Table</th><th>Rows</th></tr>{% for t, n in counts %}<tr><td>{{ t }}</td><td>{{ n }}</td></tr>{% endfor %}</table>
{% endblock %}""",

"list.html": """{% extends "base.html" %}{% block body %}<h1>{{ title }}</h1><p><a href="{{ base }}/new">+ New</a></p>
<table><tr>{% for h in headers %}<th>{{ h }}</th>{% endfor %}<th>Actions</th></tr>
{% for r in rows %}<tr>{% for c in r %}<td>{{ '' if c is none else c }}</td>{% endfor %}<td>
{% if detail %}<a href="{{ base }}/{{ r[0] }}">view</a> {% endif %}<a href="{{ base }}/{{ r[0] }}/edit">edit</a>
<form class="inline" method="post" action="{{ base }}/{{ r[0] }}/delete" onsubmit="return confirm('Delete?')">
<button>delete</button></form></td></tr>{% endfor %}</table>{% endblock %}""",

"form.html": """{% extends "base.html" %}{% block body %}<h1>{{ title }}</h1><form method="post">
{% for f in fields %}<label>{{ f.label }}</label>
{% if f.kind == 'select' %}<select name="{{ f.name }}">{% if f.blank %}<option value=""></option>{% endif %}
{% for v, l in f.options %}<option value="{{ v }}" {{ 'selected' if (values.get(f.name) | string) == (v | string) }}>{{ l }}</option>{% endfor %}</select>
{% elif f.kind == 'textarea' %}<textarea name="{{ f.name }}" rows="4">{{ values.get(f.name) or '' }}</textarea>
{% elif f.kind == 'checkbox' %}<input type="checkbox" name="{{ f.name }}" {{ 'checked' if values.get(f.name) }}>
{% else %}<input type="{{ f.kind }}" name="{{ f.name }}" value="{{ '' if values.get(f.name) is none else values.get(f.name, '') }}">{% endif %}
{% if f.help %}<small>{{ f.help }}</small>{% endif %}{% endfor %}
<p><button>Save</button> <a href="{{ cancel }}">Cancel</a></p></form>{% endblock %}""",

"paper.html": """{% extends "base.html" %}{% block body %}
<h1>Paper {{ p.paper_id }}: {{ p.title }}</h1>
<p><b>Status:</b> {{ p.status }} | <b>Conference/track:</b> {{ p.acronym }} / {{ p.track }} |
<b>Session:</b> {{ p.session_id or 'none' }} | <b>Submitted:</b> {{ p.submission_date }}</p>
<p>{{ p.abstract }}</p><p><b>Keywords:</b> {{ kws | join(', ') }}</p>
<p><a href="/papers/{{ p.paper_id }}/edit">Edit paper / authors / keywords</a></p>
<h2>Authors</h2><table><tr><th>#</th><th>User</th><th>Name</th><th>E-mail</th><th>Corresponding</th></tr>
{% for a in authors %}<tr><td>{{ a.author_position }}</td><td>{{ a.user_id }}</td><td>{{ a.name }}</td><td>{{ a.email }}</td>
<td>{{ 'yes' if a.is_corresponding else '' }}</td></tr>{% endfor %}</table>
<h2>Versions</h2><table><tr><th>No.</th><th>File location</th><th>Uploaded</th><th>Note</th><th></th></tr>
{% for v in versions %}<tr><form method="post" action="/papers/{{ p.paper_id }}/versions/{{ v.version_no }}/update">
<td>{{ v.version_no }}</td><td><input name="file_location" value="{{ v.file_location }}"></td><td>{{ v.uploaded_at }}</td>
<td><input name="change_note" value="{{ v.change_note or '' }}"></td><td><button>update</button>
<button formaction="/papers/{{ p.paper_id }}/versions/{{ v.version_no }}/delete">delete</button></td></form></tr>{% endfor %}</table>
<h3>Add version</h3><form method="post" action="/papers/{{ p.paper_id }}/versions">
<label>Version no. (blank = next)</label><input name="version_no" type="number">
<label>File location</label><input name="file_location"><label>Change note</label><input name="change_note">
<p><button>Add</button></p></form>
<h2>Reviews</h2><table><tr><th>ID</th><th>Reviewer</th><th>Score</th><th>Recommendation</th></tr>
{% for r in reviews %}<tr><td>{{ r.review_id }}</td><td>{{ r.reviewer }}</td><td>{{ r.overall_score }}</td><td>{{ r.recommendation }}</td></tr>{% endfor %}</table>
{% endblock %}""",
}
app.jinja_loader = DictLoader(TEMPLATES)

if __name__ == "__main__":
    app.run(debug=True, port=5000)