import sys
from sqlalchemy import text
from database import BASE, create_schema, engine, seed

QUIET = "--quiet" in sys.argv

PHONE_USER_EMAIL, NEW_PHONE = "daniyar.kassymov@example.org", "+77773414141"
HOME_CITY, HOME_DAYS, OTHER_DAYS = "Almaty", 7, 3
AUTHOR_EMAIL = "madina.tolegenova@example.org"
EMPTY_SESSION_CITY = "Almaty"
SEARCH_PHRASE = "artificial intelligence"
SELECTED_PAPER_ID = 1
SELECTED_CONFERENCE_ID = 1
EXPERTISE_AREA, MIN_YEARS = "Distributed Systems", 3
TABLES = [
    "app_user", "author", "author_research_area", "reviewer", "reviewer_expertise",
    "conference", "conference_host", "conference_reviewer", "track", "conference_session",
    "paper", "paper_keyword", "paper_author", "paper_version", "review",
]

def print_table(cols, rows):
    data = [[("NULL" if v is None else str(v)) for v in r] for r in rows]
    widths = [max([len(c)] + [len(r[i]) for r in data]) for i, c in enumerate(cols)]
    line = " | ".join(c.ljust(w) for c, w in zip(cols, widths))
    print(line)
    print("-+-".join("-" * w for w in widths))
    for r in data:
        print(" | ".join(v.ljust(w) for v, w in zip(r, widths)))
    print(f"({len(rows)} row{'s' if len(rows) != 1 else ''})")

def show(conn, label, sql, params=None, allow_empty=False):
    params = params or {}
    print(f"\n--- {label} ---")
    print(sql.strip())
    print("params:", params)
    res = conn.execute(text(sql), params)
    rows = res.fetchall()
    print_table(list(res.keys()), rows)
    if not rows and not allow_empty:
        raise AssertionError(f"{label}: expected at least one row")
    return rows

def demo_mutation(title, before, stmt, params):
    print(f"\n{'=' * 80}\n{title}\n{'=' * 80}")
    with engine.connect() as conn:
        trans = conn.begin()
        try:
            for label, sql, p in before:
                show(conn, "BEFORE: " + label, sql, p)
            print("\n--- STATEMENT ---")
            print(stmt.strip())
            print("params:", params)
            result = conn.execute(text(stmt), params)
            print(f"rows affected: {result.rowcount}")
            assert result.rowcount > 0, "the statement must affect at least one row"
            for label, sql, p in before:
                show(conn, "AFTER: " + label, sql, p, allow_empty=True)
        finally:
            trans.rollback()
            print("\n(transaction rolled back: seed data unchanged)")

def heading(t):
    print(f"\n{'#' * 80}\n# {t}\n{'#' * 80}")

def task1_create():
    heading("TASK 1: CREATE statements (schema.sql)")
    if not QUIET:
        print((BASE / "schema.sql").read_text(encoding="utf-8"))
    create_schema()
    with engine.connect() as conn:
        sql = (
            "SELECT table_name, table_type "
            "FROM information_schema.tables "
            "WHERE table_schema = 'public' "
            "ORDER BY table_type, table_name"
        )
        show(conn, "Tables and views created", sql)

def task2_insert():
    heading("TASK 2: INSERT statements (seed.sql)")
    if not QUIET:
        print((BASE / "seed.sql").read_text(encoding="utf-8"))
    seed()
    print("\n--- Row count of every table ---")
    with engine.connect() as conn:
        rows = [
            (t, conn.execute(text(f"SELECT COUNT(*) FROM {t}")).scalar_one())
            for t in TABLES
        ]
    print_table(["table", "row_count"], rows)
    print("\nRestore the initial dataset at any time with:  python db.py reset")

def task3_update():
    heading("TASK 3: UPDATE statements")
    before_phone = [
        (
            "user row",
            "SELECT user_id, given_name, surname, email, phone_number FROM app_user WHERE email = :email",
            {"email": PHONE_USER_EMAIL},
        )
    ]
    update_phone_sql = "UPDATE app_user SET phone_number = :phone WHERE email = :email"
    demo_mutation(
        f"3.1 Update the phone number of {PHONE_USER_EMAIL} (identified by e-mail)",
        before_phone,
        update_phone_sql,
        {"phone": NEW_PHONE, "email": PHONE_USER_EMAIL},
    )

    before_deadlines = [
        (
            "conference review deadlines",
            "SELECT conference_id, acronym, city, review_deadline FROM conference ORDER BY conference_id",
            {},
        )
    ]
    update_deadlines_sql = """
        UPDATE conference
        SET review_deadline = review_deadline + CASE
            WHEN city = :home_city THEN CAST(:home_days AS INTEGER)
            ELSE CAST(:other_days AS INTEGER)
        END
    """
    demo_mutation(
        f"3.2 Extend review deadlines: +{HOME_DAYS} days for {HOME_CITY}, +{OTHER_DAYS} days otherwise (single UPDATE)",
        before_deadlines,
        update_deadlines_sql,
        {"home_city": HOME_CITY, "home_days": HOME_DAYS, "other_days": OTHER_DAYS},
    )

def task4_delete():
    heading("TASK 4: DELETE statements")

    counts_sql = """
        SELECT
            (SELECT COUNT(*) FROM paper) AS papers,
            (SELECT COUNT(*) FROM paper_author) AS authorships,
            (SELECT COUNT(*) FROM paper_keyword) AS keywords,
            (SELECT COUNT(*) FROM paper_version) AS versions,
            (SELECT COUNT(*) FROM review) AS reviews,
            (SELECT COUNT(*) FROM app_user) AS users,
            (SELECT COUNT(*) FROM track) AS tracks,
            (SELECT COUNT(*) FROM conference) AS conferences
    """
    withdrawn_by_author_sql = """
        SELECT p.paper_id, p.title, p.status
        FROM paper p
        JOIN paper_author pa ON pa.paper_id = p.paper_id AND pa.is_corresponding
        JOIN app_user u ON u.user_id = pa.author_id
        WHERE p.status = 'withdrawn' AND u.email = :email
        ORDER BY p.paper_id
    """
    delete_withdrawn_sql = """
        DELETE FROM paper
        WHERE status = 'withdrawn'
          AND paper_id IN (
              SELECT pa.paper_id
              FROM paper_author pa
              JOIN app_user u ON u.user_id = pa.author_id
              WHERE pa.is_corresponding AND u.email = :email
          )
    """
    demo_mutation(
        f"4.1 Delete withdrawn papers whose corresponding author is {AUTHOR_EMAIL} "
        "(children removed by ON DELETE CASCADE, one statement/transaction)",
        [
            ("withdrawn papers of this corresponding author", withdrawn_by_author_sql, {"email": AUTHOR_EMAIL}),
            ("row counts", counts_sql, {}),
        ],
        delete_withdrawn_sql,
        {"email": AUTHOR_EMAIL},
    )

    city_sessions_sql = """
        SELECT
            s.session_id,
            s.title,
            c.acronym,
            c.city,
            (SELECT COUNT(*) FROM paper p WHERE p.session_id = s.session_id) AS papers
        FROM conference_session s
        JOIN conference c ON c.conference_id = s.conference_id
        WHERE c.city = :city
        ORDER BY s.session_id
    """
    all_sessions_sql = "SELECT session_id, conference_id, title FROM conference_session ORDER BY 1"
    delete_empty_sessions_sql = """
        DELETE FROM conference_session s
        WHERE s.conference_id IN (SELECT conference_id FROM conference WHERE city = :city)
          AND NOT EXISTS (SELECT 1 FROM paper p WHERE p.session_id = s.session_id)
    """
    demo_mutation(
        f"4.2 Delete empty sessions of conferences held in {EMPTY_SESSION_CITY}",
        [
            ("sessions of conferences in this city with paper counts", city_sessions_sql, {"city": EMPTY_SESSION_CITY}),
            ("all sessions", all_sessions_sql, {}),
        ],
        delete_empty_sessions_sql,
        {"city": EMPTY_SESSION_CITY},
    )

def task5_simple():
    heading("TASK 5: Simple queries")
    with engine.connect() as conn:
        accepted_sql = """
            SELECT
                p.paper_id,
                p.title,
                u.given_name || ' ' || u.surname AS corresponding_author,
                u.email,
                t.name AS track_name,
                c.conference_id,
                c.acronym
            FROM paper p
            JOIN paper_author pa ON pa.paper_id = p.paper_id AND pa.is_corresponding
            JOIN app_user u ON u.user_id = pa.author_id
            JOIN track t ON t.track_id = p.track_id
            JOIN conference c ON c.conference_id = t.conference_id
            WHERE p.status = 'accepted'
            ORDER BY p.paper_id
        """
        show(conn, "5.1 Accepted papers with corresponding author, track and conference", accepted_sql)

        abstract_search_sql = "SELECT paper_id, title FROM paper WHERE abstract ILIKE :pattern ORDER BY paper_id"
        show(
            conn,
            f"5.2 Papers whose abstract contains '{SEARCH_PHRASE}' (case-insensitive)",
            abstract_search_sql,
            {"pattern": f"%{SEARCH_PHRASE}%"},
        )

        versions_sql = """
            SELECT version_no, file_location, uploaded_at
            FROM paper_version
            WHERE paper_id = :paper_id
            ORDER BY version_no DESC
        """
        show(conn, "5.3 Versions of a selected paper, newest first", versions_sql, {"paper_id": SELECTED_PAPER_ID})

        pool_reviewers_sql = """
            SELECT DISTINCT u.user_id, u.given_name || ' ' || u.surname AS full_name, u.email
            FROM conference_reviewer cr
            JOIN reviewer r ON r.reviewer_id = cr.reviewer_id
            JOIN app_user u ON u.user_id = r.reviewer_id
            JOIN reviewer_expertise e ON e.reviewer_id = r.reviewer_id
            WHERE cr.conference_id = :conf AND e.area_label = :area AND r.years_experience >= :min_years
            ORDER BY u.user_id
        """
        show(
            conn,
            f"5.4 Reviewers in conference {SELECTED_CONFERENCE_ID} pool with {EXPERTISE_AREA} expertise and >= {MIN_YEARS} years",
            pool_reviewers_sql,
            {"conf": SELECTED_CONFERENCE_ID, "area": EXPERTISE_AREA, "min_years": MIN_YEARS},
        )

def task6_complex():
    heading("TASK 6: Complex queries")
    with engine.connect() as conn:
        track_stats_sql = """
            SELECT
                t.track_id,
                t.name,
                t.conference_id,
                COUNT(DISTINCT p.paper_id) AS paper_count,
                COUNT(DISTINCT pa.author_id) AS author_count
            FROM track t
            LEFT JOIN paper p ON p.track_id = t.track_id
            LEFT JOIN paper_author pa ON pa.paper_id = p.paper_id
            GROUP BY t.track_id, t.name, t.conference_id
            ORDER BY t.track_id
        """
        show(conn, "6.1 Per track: distinct papers and distinct authors (empty tracks give 0)", track_stats_sql)

        reviewer_stats_sql = """
            SELECT
                r.reviewer_id,
                u.given_name || ' ' || u.surname AS full_name,
                COUNT(rv.review_id) AS review_count,
                ROUND(AVG(rv.overall_score), 2) AS avg_score
            FROM reviewer r
            JOIN app_user u ON u.user_id = r.reviewer_id
            LEFT JOIN review rv ON rv.reviewer_id = r.reviewer_id
            GROUP BY r.reviewer_id, u.given_name, u.surname
            ORDER BY r.reviewer_id
        """
        show(conn, "6.2 Per reviewer: completed reviews and average score (NULL if none)", reviewer_stats_sql)

        conf_stats_sql = """
            SELECT
                c.conference_id,
                c.acronym,
                COUNT(p.paper_id) AS total_papers,
                COUNT(p.paper_id) FILTER (WHERE p.status = 'accepted') AS accepted_papers,
                (
                    SELECT ROUND(AVG(rv.overall_score), 2)
                    FROM review rv
                    JOIN paper p2 ON p2.paper_id = rv.paper_id
                    JOIN track t2 ON t2.track_id = p2.track_id
                    WHERE t2.conference_id = c.conference_id
                ) AS avg_review_score
            FROM conference c
            LEFT JOIN track t ON t.conference_id = c.conference_id
            LEFT JOIN paper p ON p.track_id = t.track_id
            GROUP BY c.conference_id, c.acronym
            ORDER BY c.conference_id
        """
        show(conn, "6.3 Per conference: paper counts and average review score", conf_stats_sql)

        above_avg_reviewers_sql = """
            WITH counts AS (
                SELECT r.reviewer_id, COUNT(rv.review_id) AS review_count
                FROM reviewer r
                LEFT JOIN review rv ON rv.reviewer_id = r.reviewer_id
                GROUP BY r.reviewer_id
            ),
            overall AS (
                SELECT AVG(review_count) AS avg_reviews FROM counts
            )
            SELECT
                c.reviewer_id,
                u.given_name || ' ' || u.surname AS full_name,
                c.review_count,
                ROUND(o.avg_reviews, 2) AS overall_average
            FROM counts c
            CROSS JOIN overall o
            JOIN app_user u ON u.user_id = c.reviewer_id
            WHERE c.review_count > o.avg_reviews
            ORDER BY c.review_count DESC, c.reviewer_id
        """
        show(conn, "6.4 Reviewers with more reviews than the average reviewer (zero-review reviewers included)", above_avg_reviewers_sql)

def task7_derived():
    heading("TASK 7: Derived attribute (acceptance rate)")
    with engine.connect() as conn:
        acceptance_rate_sql = """
            SELECT
                c.conference_id,
                c.acronym,
                COUNT(p.paper_id) FILTER (WHERE p.status = 'accepted') AS accepted_count,
                COUNT(p.paper_id) FILTER (WHERE p.status = 'rejected') AS rejected_count,
                ROUND( 100.0 * COUNT(p.paper_id) FILTER (WHERE p.status = 'accepted') / NULLIF(COUNT(p.paper_id) FILTER (WHERE p.status IN ('accepted', 'rejected')), 0), 2) AS acceptance_rate
            FROM conference c
            LEFT JOIN track t ON t.conference_id = c.conference_id
            LEFT JOIN paper p ON p.track_id = t.track_id
            GROUP BY c.conference_id, c.acronym
            ORDER BY c.conference_id
        """
        show(conn, "7 Acceptance rate per conference (NULL when no accepted/rejected papers)", acceptance_rate_sql)

def task8_view():
    heading("TASK 8: View accepted_paper_schedule")
    with engine.connect() as conn:
        view_def_sql = "SELECT pg_get_viewdef('accepted_paper_schedule'::regclass, true) AS definition"
        show(conn, "8 View definition (created in schema.sql; stored as a query, not a table)", view_def_sql)

        schedule_sql = """
            SELECT *
            FROM accepted_paper_schedule
            ORDER BY conference_id, session_date, start_time, session_id, paper_id
        """
        show(conn, "8 Query the view", schedule_sql)


if __name__ == "__main__":
    task1_create()
    task2_insert()
    task3_update()
    task4_delete()
    task5_simple()
    task6_complex()
    task7_derived()
    task8_view()
    print("\nAll Part 2 tasks completed.")