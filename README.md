# CSCI 341 Assignment 3: Research Conference and Paper Review Management System
 
**Team:** <<Name 1 (ID)>>, <<Name 2 (ID)>>, <<Name 3 (ID)>>
**Deployed application:** <<URL>> (also in `links.txt`)  |  **Video:** <<Google Drive link>> (also in `links.txt`)
 
## 1. Software versions
 
| Software | Version |
|---|---|
| PostgreSQL | <<run `psql --version`>> |
| Python | 3.8 (any 3.8+ works) |
| Flask / SQLAlchemy / psycopg2-binary / gunicorn | <<see `requirements.txt`; run `pip freeze` for exact versions>> |
 
Install the dependencies with `pip install -r requirements.txt`.
 
## 2. Files
 
| File | Part | Purpose |
|---|---|---|
| `schema.sql` | 1 | All tables, keys, constraints, and the view `accepted_paper_schedule` |
| `seed.sql` | 1 | Fictional sample data |
| `db.py` | 1, 2, 3 | Database connection, `reset`/`schema`/`seed` commands |
| `part2_queries.py` | 2 | Tasks 1 to 8 with SQLAlchemy |
| `app.py` | 3 | Flask web application (CRUD and the two required checks) |
| `requirements.txt`, `Procfile` | 3 | Dependencies and start command (`gunicorn app:app`) |
| `dump.sql` | 1 | `pg_dump` export of schema, seed data, and the view (no triggers are used) |
 
If your copies have different file names, use those names in the commands below.
 
## 3. Restoring the database
 
```bash
createdb conference_db                                   # once, on an empty server
export DATABASE_URL="postgresql://USER:PASSWORD@localhost:5432/conference_db"
python3 db.py reset                                      # drops everything, recreates schema, loads seed data
```
 
- `python3 db.py reset` is the repeatable way to restore the **initial dataset** at any time, including after web demos.
- Alternative from the dump: `psql "$DATABASE_URL" < dump.sql` (on an empty database).
- For a hosted database, use its external connection string and add `?sslmode=require` (Render also needed `&channel_binding=disable` for us).
## 4. Running
 
**Part 2** (executes tasks 1 to 8; each mutation runs in a transaction that is rolled back, so every task sees the original seed data):
```bash
python3 part2_queries.py            # prints task numbers, SQL, bound parameters, results
python3 part2_queries.py --quiet    # same, without echoing schema.sql and seed.sql
```
 
**Part 3** (locally):
```bash
export DATABASE_URL="..."
python3 app.py                      # http://127.0.0.1:5000
```
Production: `gunicorn app:app` with `DATABASE_URL` and `SECRET_KEY` set as environment variables. No login is required.
 
## 5. Schema, keys, and deletion actions
 
(PK = primary key, FK = foreign key)
 
| Table | PK | Foreign keys (delete action) | Other constraints |
|---|---|---|---|
| `app_user` | `user_id` | | `email` UNIQUE, NOT NULL columns |
| `author` | `author_id` | `author_id` → `app_user` (CASCADE) | `orcid` UNIQUE, format CHECK |
| `author_research_area` | (`author_id`, `area_label`) | `author` (CASCADE) | |
| `reviewer` | `reviewer_id` | → `app_user` (CASCADE) | `years_experience` CHECK ≥ 0 |
| `reviewer_expertise` | (`reviewer_id`, `area_label`) | `reviewer` (CASCADE) | |
| `conference` | `conference_id` | | `acronym` UNIQUE; CHECK `end_date >= start_date` |
| `conference_host` | (`conference_id`, `host_name`) | `conference` (CASCADE) | |
| `conference_reviewer` | (`conference_id`, `reviewer_id`) | `conference` (CASCADE), `reviewer` (CASCADE) | reviewer pool |
| `track` | `track_id` | `conference` (CASCADE), `coordinator_id` → `reviewer` (RESTRICT) | UNIQUE (`conference_id`, `name`) |
| `conference_session` | `session_id` | `conference` (CASCADE), `chair_id` → `reviewer` (RESTRICT) | CHECK `end_time > start_time` |
| `paper` | `paper_id` | `track` (RESTRICT), `session_id` → `conference_session` (SET NULL, optional) | `status` CHECK (5 values) |
| `paper_keyword` | (`paper_id`, `keyword`) | `paper` (CASCADE) | |
| `paper_author` | (`paper_id`, `author_id`) | `paper` (CASCADE), `author` (RESTRICT) | UNIQUE (`paper_id`, `author_position`); CHECK position > 0; partial unique index: one corresponding author per paper |
| `paper_version` | (`paper_id`, `version_no`) | `paper` (CASCADE) | CHECK `version_no > 0` (gaps allowed; highest number = current) |
| `review` | `review_id` | `paper` (CASCADE), `reviewer` (RESTRICT) | UNIQUE (`paper_id`, `reviewer_id`); CHECK score 1 to 5; CHECK recommendation in (accept, reject); all columns except `confidential_comments` are NOT NULL (completed reviews only) |
 
Multivalued attributes (research areas, expertise, hosts, keywords) are in separate tables, never comma-separated fields.
Removing a conference deletes only its tracks, sessions, hosts, and pool rows. It never deletes users or reviewers, and is rejected while papers exist in its tracks.
 
## 6. Required application checks (`app.py`)
 
1. **No self-review:** `check_no_self_review()` runs after every change of a paper's authors (`save_paper`), and `save_review()` rejects a review whose reviewer is an author of the paper. Both run inside the transaction, so a violation rolls everything back.
2. **Session assignment:** `check_session_assignment()` runs on every paper save (status, track, or session change): the paper must be `accepted`, and its track's conference must equal the session's conference. `save_session()` re-checks scheduled papers when a session's conference changes. A violating change is rejected with a message.
All writes use one transaction per operation (`engine.begin()`); failures roll back and show a clear error message (unique, foreign-key, CHECK, NOT NULL violations are translated).
 
## 7. Optional business rules
 
**Enforced by the application:**
- Every user has an author profile, a reviewer profile, or both (user form).
- A paper has at least one author and exactly one corresponding author, who must be one of the authors (paper form; the database also prevents two corresponding authors).
- A paper is created with a first version, and its last remaining version cannot be deleted.
- A review's reviewer must be in the reviewer pool of the paper's conference.
- A session's chair must be in the reviewer pool of the session's conference.
**Not enforced automatically (hold in the sample data and are documented only):**
- Track coordinators belong to their conference's reviewer pool (tracks are read-only in the web application and loaded by the seed script).
- Every paper must have at least one version or author at the database level (no triggers; only the web forms check this).
- Review deadlines and submission deadlines are not compared with review or submission dates.
## 8. Design assumptions
 
- Reference schema from Appendix A with these additions: unique conference acronym, unique track name per conference, ORCID format check, and a partial unique index for the corresponding author.
- Deleting a session unschedules its papers (`session_id` becomes NULL) rather than deleting them.
- Deleting a user, reviewer, track, or author that is still referenced is rejected (RESTRICT) rather than cascaded.
- File locations are stored as text; no files are uploaded. No authentication is used.
- Sample data are fictional. **Substitutions:** <<describe your seed differences from the assignment text, e.g. "user 1 is Daniyar Kassymov (used instead of Arman Armanov in task 3.1); user 2 is Madina Tolegenova (instead of Amina Aminova in task 4.1); conference 1 is in Almaty (instead of Astana) so both branches of task 3.2 and the empty-session deletion in 4.2 are exercised">>.
- No material changes to the Assignment 1 model other than those above.
## 9. Query parameter values (Part 2)
 
| Task | Parameter values |
|---|---|
| 3.1 | e-mail `daniyar.kassymov@example.org`, new phone `+77773414141` |
| 3.2 | city `Almaty` gets +7 days, every other city +3 days |
| 4.1 | corresponding author e-mail `madina.tolegenova@example.org` (withdrawn papers 8 and 9) |
| 4.2 | city `Almaty` (empty session 3) |
| 5.2 | phrase `artificial intelligence` (case-insensitive; matches papers 1, 3, 6, 10) |
| 5.3 | paper 1 (versions 1, 2, 4) |
| 5.4 | conference 1, expertise `Distributed Systems`, minimum 3 years |
 
6.1 to 8 take no parameters. Seed data cover the required cases: 12 users (author-only, reviewer-only, both), 13 papers in all 5 statuses, 16 versions, 18 reviews, an empty track, a conference without papers, reviewers with no reviews, accepted papers with and without sessions, and varied review counts for task 6.4.
 
## 10. Demonstration scenarios for the web application
 
| Scenario | Input | Expected result |
|---|---|---|
| Valid create | Reviews → New: paper 7, reviewer 8, score 4 | saved |
| Valid session assignment | Edit paper 4 (accepted): session 3 | saved |
| Self-review rejected | Reviews → New: paper 1, reviewer 3 (author of paper 1) | rejected |
| Self-review via author change | Edit paper 2: authors `7,1` (user 1 already reviewed it) | rejected |
| Invalid session: not accepted | Edit paper 7 (submitted): session 2 | rejected |
| Invalid session: other conference | Edit paper 10 (conference 2): session 1 | rejected |
| Duplicate review / bad score | paper 1 + reviewer 4 again; score 9 | rejected by constraints |
 
Other CRUD: create and edit a user with author and reviewer profiles; add, edit, and delete paper versions, keywords, and authors; create, edit, and delete sessions.
 
## 11. Incomplete or non-working requirements
 
<<None known. Edit this line if anything does not work.>>
 
