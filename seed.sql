INSERT INTO app_user (user_id, given_name, surname, email, affiliation, country, phone_number) VALUES
 (1, 'Daniyar', 'Kassymov',   'daniyar.kassymov@example.org',   'Satbayev University',            'Kazakhstan',  '+77012345678'),
 (2, 'Madina',  'Tolegenova', 'madina.tolegenova@example.org',  'Satbayev University',            'Kazakhstan',  NULL),
 (3, 'Alikhan', 'Zhumabayev', 'alikhan.zhumabayev@example.org', 'KIMEP University',               'Kazakhstan',  '+77018881122'),
 (4, 'Nurlan',  'Suleimenov', 'nurlan.suleimenov@example.org',  'Karaganda Technical University', 'Kazakhstan',  '+77024440203'),
 (5, 'Hannah',  'Weber',      'hannah.weber@example.org',       'ETH Zurich',                     'Switzerland', NULL),
 (6, 'Tariq',   'Al-Mansoor', 'tariq.almansoor@example.org',    'Khalifa University',             'UAE',         '+971501234567'),
 (7, 'Elena',   'Conti',      'elena.conti@example.org',        'Sapienza University of Rome',    'Italy',       NULL),
 (8, 'Bauyrzhan','Ospanov',   'bauyrzhan.ospanov@example.org',  'Al-Farabi KazNU',                'Kazakhstan',  '+77472223344'),
 (9, 'Kenji',   'Takahashi',  'kenji.takahashi@example.org',    'University of Tokyo',            'Japan',       NULL),
 (10,'Dmitry',  'Sokolov',    'dmitry.sokolov@example.org',     'ITMO University',                'Russia',      '+78121234567'),
 (11,'Zarina',  'Iskakova',   'zarina.iskakova@example.org',    'Nazarbayev University',          'Kazakhstan',  '+77079998877'),
 (12,'Lucas',   'Moreau',     'lucas.moreau@example.org',       'Sorbonne University',            'France',      NULL);

INSERT INTO author (author_id, orcid) VALUES
 (1,'0000-0002-2222-0001'),(2,'0000-0002-2222-0002'),(3,NULL),(6,'0000-0002-2222-0006'),
 (7,NULL),(9,'0000-0002-2222-0009'),(11,NULL),(12,'0000-0002-2222-012X');

INSERT INTO author_research_area (author_id, area_label) VALUES
 (1,'Distributed Systems'),(1,'Artificial Intelligence'),(2,'Distributed Systems'),(3,'Distributed Systems'),(6,'Cybersecurity'),
 (7,'Distributed Systems'),(9,'Artificial Intelligence'),(11,'Artificial Intelligence'),(12,'Software Engineering');

INSERT INTO reviewer (reviewer_id, years_experience) VALUES
 (1,6),(3,3),(4,9),(5,7),(7,5),(8,4),(10,12),(11,2);

INSERT INTO reviewer_expertise (reviewer_id, area_label) VALUES
 (1,'Distributed Systems'),(3,'Distributed Systems'),(4,'Distributed Systems'),(4,'Artificial Intelligence'),(5,'Artificial Intelligence'),
 (7,'Distributed Systems'),(8,'Distributed Systems'),(10,'Distributed Systems'),(10,'Cybersecurity'),(11,'Software Engineering');

INSERT INTO conference (conference_id, name, acronym, description, city, country, start_date, end_date, submission_deadline, review_deadline) VALUES
 (1,'Global Symposium on Distributed Computing','GSDC','Distributed systems and applied artificial intelligence.','Almaty','Kazakhstan','2027-04-14','2027-04-16','2027-01-10','2027-02-20'),
 (2,'Alpine Artificial Intelligence and Software Forum','AAISF','Artificial intelligence and modern software engineering.','Zurich','Switzerland','2027-06-18','2027-06-20','2027-03-01','2027-04-15'),
 (3,'Eurasian Edge and Cybersecurity Summit','EECS','Edge infrastructure and cybersecurity (no papers yet).','Baku','Azerbaijan','2027-10-12','2027-10-13','2027-07-01','2027-08-15');

INSERT INTO conference_host (conference_id, host_name) VALUES
 (1,'Satbayev University'),(1,'Al-Farabi KazNU'),(2,'ETH Zurich'),(3,'ADA University');

INSERT INTO conference_reviewer (conference_id, reviewer_id) VALUES
 (1,1),(1,3),(1,4),(1,7),(1,8),(1,10),(2,4),(2,5),(2,7),(2,10),(2,11),(3,5),(3,8);

INSERT INTO track (track_id, conference_id, name, description, research_area, coordinator_id) VALUES
 (1,1,'Distributed Infrastructure','Consensus, replication, fault tolerance.','Distributed Systems',4),
 (2,1,'Intelligent Applications','AI systems deployed in real-world domains.','Artificial Intelligence',10),
 (3,1,'Cybersecurity','System hardening and cryptography (empty track).','Cybersecurity',4),
 (4,2,'Artificial Intelligence','Foundational AI models and training.','Artificial Intelligence',5),
 (5,2,'Software Engineering','Architecture, testing, and DevOps.','Software Engineering',11),
 (6,3,'Edge Computing','Edge orchestration and IoT platforms.','Edge Computing',5);

INSERT INTO conference_session (session_id, conference_id, title, session_date, start_time, end_time, room_label, chair_id) VALUES
 (1,1,'Distributed Infrastructure Session','2027-04-14','09:30','11:00','Auditorium 1',4),
 (2,1,'Intelligent Applications Session','2027-04-14','11:30','13:00','Auditorium 2',10),
 (3,1,'Community Roundtable (empty)','2027-04-15','10:00','11:00','Room 304',7),
 (4,2,'AI Systems & Theory','2027-06-18','09:00','10:30','Main Hall',5),
 (5,2,'Evening Panel (empty, Zurich)','2027-06-19','16:00','17:00','Seminar Room B',11);

INSERT INTO paper (paper_id, track_id, title, abstract, submission_date, status, session_id) VALUES
 (1, 1,'Adaptive Consensus with Artificial Intelligence','We apply Artificial Intelligence to tune leader election timeouts in replicated logs.','2026-10-02','accepted',1),
 (2, 1,'Replication Protocols for Geo-Distributed Clusters','A study of quorum read and write latency trade-offs.','2026-10-04','accepted',1),
 (3, 2,'Water Demand Prediction in Arid Regions','Applied artificial intelligence for municipal water forecasting.','2026-10-06','accepted',2),
 (4, 2,'Semantic Code Search at Scale','We propose a dense retrieval model for large code repositories.','2026-10-07','accepted',NULL),
 (5, 1,'Byzantine Fault Tolerance in Permissioned Networks','We compare BFT variants under high network jitter.','2026-10-08','rejected',NULL),
 (6, 2,'Collaborative Training on Mobile Devices','ARTIFICIAL INTELLIGENCE across smartphones without centralizing user logs.','2026-10-11','under review',NULL),
 (7, 2,'Real-Time Telemetry Ingestion','Design of high-throughput event ingestion pipelines.','2026-10-12','submitted',NULL),
 (8, 1,'Consistent Hashing Under Skewed Workloads','Benchmarking virtual node placement strategies.','2026-10-13','withdrawn',NULL),
 (9, 2,'Interpretable Decision Trees in Healthcare','Auditing clinical risk models in hospital workflows.','2026-10-14','withdrawn',NULL),
 (10,4,'Multimodal Spatiotemporal Forecasting','Attention architectures for artificial intelligence on sensor grids.','2026-10-15','accepted',4),
 (11,4,'Compressing Vision-Language Models','Quantization techniques for low-power embedded hardware.','2026-10-16','rejected',NULL),
 (12,5,'Automated Microservice Resilience Testing','Fault-injection frameworks for cloud-native software engineering.','2026-10-17','accepted',NULL),
 (13,5,'Refactoring Monolithic Backends','Incremental decomposition patterns for legacy software systems.','2026-10-18','withdrawn',NULL);

INSERT INTO paper_keyword (paper_id, keyword) VALUES
 (1,'consensus'),(1,'artificial intelligence'),(2,'replication'),(3,'hydrology'),(3,'prediction'),
 (4,'code search'),(5,'byzantine fault tolerance'),(6,'collaborative learning'),(7,'telemetry'),(8,'consistent hashing'),
 (9,'interpretability'),(10,'spatiotemporal'),(11,'quantization'),(12,'resilience testing'),(13,'refactoring');

INSERT INTO paper_author (paper_id, author_id, author_position, is_corresponding) VALUES
 (1,3,1,TRUE),(1,6,2,FALSE),(2,7,1,TRUE),(3,9,1,TRUE),(3,11,2,FALSE),(4,12,1,TRUE),(5,6,1,TRUE),(6,3,1,TRUE),(6,2,2,FALSE),(7,12,1,TRUE),(8,2,1,TRUE),(9,2,1,TRUE),(9,6,2,FALSE),(10,1,1,TRUE),(10,11,2,FALSE),(11,9,1,TRUE),(12,7,1,TRUE),(12,12,2,FALSE),(13,12,1,TRUE);

INSERT INTO paper_version (paper_id, version_no, file_location, uploaded_at, change_note) VALUES
 (1,1,'/papers/1/v1.pdf','2026-10-02 09:30:00','Initial submission'),
 (1,2,'/papers/1/v2.pdf','2026-10-21 15:10:00','Added cluster benchmarks'),
 (1,4,'/papers/1/v4.pdf','2026-11-04 11:00:00','Camera-ready'),
 (2,1,'/papers/2/v1.pdf','2026-10-04 10:15:00',NULL),
 (2,2,'/papers/2/v2.pdf','2026-11-01 17:20:00','Updated latency plots'),
 (3,1,'/papers/3/v1.pdf','2026-10-06 13:00:00',NULL),
 (4,1,'/papers/4/v1.pdf','2026-10-07 13:00:00',NULL),
 (5,1,'/papers/5/v1.pdf','2026-10-08 13:00:00',NULL),
 (6,1,'/papers/6/v1.pdf','2026-10-11 13:00:00',NULL),
 (7,1,'/papers/7/v1.pdf','2026-10-12 13:00:00',NULL),
 (8,1,'/papers/8/v1.pdf','2026-10-13 13:00:00',NULL),
 (9,1,'/papers/9/v1.pdf','2026-10-14 13:00:00',NULL),
 (10,1,'/papers/10/v1.pdf','2026-10-15 13:00:00',NULL),
 (11,1,'/papers/11/v1.pdf','2026-10-16 13:00:00',NULL),
 (12,1,'/papers/12/v1.pdf','2026-10-17 13:00:00',NULL),
 (13,1,'/papers/13/v1.pdf','2026-10-18 13:00:00',NULL);

INSERT INTO review (review_id, paper_id, reviewer_id, overall_score, recommendation, comments_for_authors, confidential_comments, review_submission_date) VALUES
 (1, 1, 4, 4,'accept','Strong systems design.',NULL,'2026-11-10'),
 (2, 1,10, 5,'accept','Compelling evaluation.','Top candidate.','2026-11-11'),
 (3, 1, 7, 4,'accept','Well structured.',NULL,'2026-11-12'),
 (4, 2, 4, 5,'accept','Thorough empirical analysis.',NULL,'2026-11-10'),
 (5, 2, 1, 4,'accept','Clear trade-off discussion.',NULL,'2026-11-13'),
 (6, 3,10, 3,'accept','Include additional seasonal baselines.',NULL,'2026-11-14'),
 (7, 3, 4, 4,'accept','High practical relevance.',NULL,'2026-11-15'),
 (8, 4, 1, 4,'accept','Effective retrieval architecture.',NULL,'2026-11-15'),
 (9, 5,10, 2,'reject','Insufficient experimental rigor.',NULL,'2026-11-16'),
 (10,5, 7, 1,'reject','Lacks novel contribution.','Recommend reject.','2026-11-16'),
 (11,6, 4, 3,'accept','Promising direction, needs more runs.',NULL,'2026-11-17'),
 (12,8, 4, 2,'reject','Narrow workload coverage.',NULL,'2026-11-17'),
 (13,10,5, 5,'accept','Impressive forecasting accuracy.',NULL,'2026-11-18'),
 (14,10,4, 4,'accept','Clearly presented.',NULL,'2026-11-18'),
 (15,11,10,2,'reject','Marginal improvement over baselines.',NULL,'2026-11-19'),
 (16,11,5, 1,'reject','Evaluation setup has flaws.',NULL,'2026-11-19'),
 (17,12,11,4,'accept','Very useful tooling.',NULL,'2026-11-20'),
 (18,12,5, 5,'accept','Strong motivation and results.',NULL,'2026-11-20');

SELECT setval(pg_get_serial_sequence('app_user','user_id'),(SELECT MAX(user_id) FROM app_user));
SELECT setval(pg_get_serial_sequence('conference','conference_id'),(SELECT MAX(conference_id) FROM conference));
SELECT setval(pg_get_serial_sequence('track','track_id'),(SELECT MAX(track_id) FROM track));
SELECT setval(pg_get_serial_sequence('conference_session','session_id'),(SELECT MAX(session_id) FROM conference_session));
SELECT setval(pg_get_serial_sequence('paper','paper_id'),(SELECT MAX(paper_id) FROM paper));
SELECT setval(pg_get_serial_sequence('review','review_id'),(SELECT MAX(review_id) FROM review));