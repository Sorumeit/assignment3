DROP VIEW IF EXISTS accepted_paper_schedule;
DROP TABLE IF EXISTS review, paper_version, paper_keyword, paper_author, paper,
    conference_session, track, conference_reviewer, conference_host, conference,
    reviewer_expertise, reviewer, author_research_area, author, app_user CASCADE;

CREATE TABLE app_user (
    user_id SERIAL PRIMARY KEY,
    given_name VARCHAR(60) NOT NULL,
    surname VARCHAR(60) NOT NULL,
    email VARCHAR(120) NOT NULL UNIQUE,
    affiliation VARCHAR(150) NOT NULL,
    country VARCHAR(60) NOT NULL,
    phone_number VARCHAR(30)
);

CREATE TABLE author (
    author_id INTEGER PRIMARY KEY REFERENCES app_user(user_id) ON DELETE CASCADE,
    orcid VARCHAR(19) UNIQUE
        CHECK (orcid IS NULL OR orcid ~ '^[0-9]{4}-[0-9]{4}-[0-9]{4}-[0-9]{3}[0-9X]$')
);

CREATE TABLE author_research_area (
    author_id INTEGER NOT NULL REFERENCES author(author_id) ON DELETE CASCADE,
    area_label VARCHAR(80) NOT NULL,
    PRIMARY KEY (author_id, area_label)
);

CREATE TABLE reviewer (
    reviewer_id INTEGER PRIMARY KEY REFERENCES app_user(user_id) ON DELETE CASCADE,
    years_experience INTEGER NOT NULL CHECK (years_experience >= 0)
);

CREATE TABLE reviewer_expertise (
    reviewer_id INTEGER NOT NULL REFERENCES reviewer(reviewer_id) ON DELETE CASCADE,
    area_label VARCHAR(80) NOT NULL,
    PRIMARY KEY (reviewer_id, area_label)
);

CREATE TABLE conference (
    conference_id SERIAL PRIMARY KEY,
    name VARCHAR(200) NOT NULL,
    acronym VARCHAR(20) NOT NULL UNIQUE,
    description TEXT NOT NULL,
    city VARCHAR(80) NOT NULL,
    country VARCHAR(60) NOT NULL,
    start_date DATE NOT NULL,
    end_date DATE NOT NULL,
    submission_deadline DATE NOT NULL,
    review_deadline DATE NOT NULL,
    CONSTRAINT ck_conference_dates CHECK (end_date >= start_date)
);

CREATE TABLE conference_host (
    conference_id INTEGER NOT NULL REFERENCES conference(conference_id) ON DELETE CASCADE,
    host_name VARCHAR(150) NOT NULL,
    PRIMARY KEY (conference_id, host_name)
);

CREATE TABLE conference_reviewer (
    conference_id INTEGER NOT NULL REFERENCES conference(conference_id) ON DELETE CASCADE,
    reviewer_id INTEGER NOT NULL REFERENCES reviewer(reviewer_id) ON DELETE CASCADE,
    PRIMARY KEY (conference_id, reviewer_id)
);

CREATE TABLE track (
    track_id SERIAL PRIMARY KEY,
    conference_id INTEGER NOT NULL REFERENCES conference(conference_id) ON DELETE CASCADE,
    name VARCHAR(120) NOT NULL,
    description TEXT NOT NULL,
    research_area VARCHAR(80) NOT NULL,
    coordinator_id INTEGER NOT NULL REFERENCES reviewer(reviewer_id) ON DELETE RESTRICT,
    UNIQUE (conference_id, name)
);

CREATE TABLE conference_session (
    session_id SERIAL PRIMARY KEY,
    conference_id INTEGER NOT NULL REFERENCES conference(conference_id) ON DELETE CASCADE,
    title VARCHAR(200) NOT NULL,
    session_date DATE NOT NULL,
    start_time TIME NOT NULL,
    end_time TIME NOT NULL,
    room_label VARCHAR(40) NOT NULL,
    chair_id INTEGER NOT NULL REFERENCES reviewer(reviewer_id) ON DELETE RESTRICT,
    CONSTRAINT ck_session_times CHECK (end_time > start_time)
);

CREATE TABLE paper (
    paper_id SERIAL PRIMARY KEY,
    track_id INTEGER NOT NULL REFERENCES track(track_id) ON DELETE RESTRICT,
    title VARCHAR(250) NOT NULL,
    abstract TEXT NOT NULL,
    submission_date DATE NOT NULL,
    status VARCHAR(20) NOT NULL
        CHECK (status IN ('submitted', 'under review', 'accepted', 'rejected', 'withdrawn')),
    session_id INTEGER REFERENCES conference_session(session_id) ON DELETE SET NULL
);

CREATE TABLE paper_keyword (
    paper_id INTEGER NOT NULL REFERENCES paper(paper_id) ON DELETE CASCADE,
    keyword VARCHAR(60) NOT NULL,
    PRIMARY KEY (paper_id, keyword)
);

CREATE TABLE paper_author (
    paper_id INTEGER NOT NULL REFERENCES paper(paper_id) ON DELETE CASCADE,
    author_id INTEGER NOT NULL REFERENCES author(author_id) ON DELETE RESTRICT,
    author_position INTEGER NOT NULL CHECK (author_position > 0),
    is_corresponding BOOLEAN NOT NULL DEFAULT FALSE,
    PRIMARY KEY (paper_id, author_id),
    UNIQUE (paper_id, author_position)
);

CREATE UNIQUE INDEX uq_one_corresponding_author
    ON paper_author(paper_id) WHERE is_corresponding;

CREATE TABLE paper_version (
    paper_id INTEGER NOT NULL REFERENCES paper(paper_id) ON DELETE CASCADE,
    version_no INTEGER NOT NULL CHECK (version_no > 0),
    file_location VARCHAR(300) NOT NULL,
    uploaded_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    change_note TEXT,
    PRIMARY KEY (paper_id, version_no)
);

CREATE TABLE review (
    review_id SERIAL PRIMARY KEY,
    paper_id INTEGER NOT NULL REFERENCES paper(paper_id) ON DELETE CASCADE,
    reviewer_id INTEGER NOT NULL REFERENCES reviewer(reviewer_id) ON DELETE RESTRICT,
    overall_score INTEGER NOT NULL CHECK (overall_score BETWEEN 1 AND 5),
    recommendation VARCHAR(10) NOT NULL CHECK (recommendation IN ('accept', 'reject')),
    comments_for_authors TEXT NOT NULL,
    confidential_comments TEXT,
    review_submission_date DATE NOT NULL DEFAULT CURRENT_DATE,
    UNIQUE (paper_id, reviewer_id)
);

CREATE VIEW accepted_paper_schedule AS
SELECT p.paper_id,
    p.title AS paper_title,
    c.conference_id,
    c.acronym,
    t.name AS track_name,
    s.session_id,
    s.title AS session_title,
    s.session_date,
    s.start_time,
    s.end_time,
    s.room_label,
    cu.given_name || ' ' || cu.surname AS chair_name,
    au.given_name || ' ' || au.surname AS corresponding_author_name,
    au.email AS corresponding_author_email
FROM paper p
JOIN track t ON t.track_id = p.track_id
JOIN conference_session s ON s.session_id = p.session_id
JOIN conference c ON c.conference_id = s.conference_id
JOIN app_user cu ON cu.user_id = s.chair_id
JOIN paper_author pa ON pa.paper_id = p.paper_id AND pa.is_corresponding
JOIN app_user au ON au.user_id = pa.author_id;