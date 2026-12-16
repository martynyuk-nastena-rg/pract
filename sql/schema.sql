PRAGMA foreign_keys = ON;
CREATE TABLE project (
 id INTEGER PRIMARY KEY, title TEXT NOT NULL UNIQUE
);
CREATE TABLE episode (
 id INTEGER PRIMARY KEY, project_id INTEGER NOT NULL REFERENCES project(id),
 number INTEGER NOT NULL CHECK(number > 0), title TEXT NOT NULL,
 UNIQUE(project_id, number)
);
CREATE TABLE member (
 id INTEGER PRIMARY KEY, name TEXT NOT NULL,
 role TEXT NOT NULL CHECK(role IN ('artist','reviewer','coordinator'))
);
CREATE TABLE task (
 id INTEGER PRIMARY KEY, episode_id INTEGER NOT NULL REFERENCES episode(id),
 assignee_id INTEGER NOT NULL REFERENCES member(id), title TEXT NOT NULL,
 status TEXT NOT NULL DEFAULT 'todo'
 CHECK(status IN ('todo','in_progress','review','approved','rework'))
);
CREATE TABLE dependency (
 task_id INTEGER NOT NULL REFERENCES task(id),
 predecessor_id INTEGER NOT NULL REFERENCES task(id),
 PRIMARY KEY(task_id,predecessor_id), CHECK(task_id <> predecessor_id)
);
CREATE TABLE asset (
 id INTEGER PRIMARY KEY, project_id INTEGER NOT NULL REFERENCES project(id),
 code TEXT NOT NULL, kind TEXT NOT NULL, UNIQUE(project_id,code)
);
CREATE TABLE asset_version (
 id INTEGER PRIMARY KEY, asset_id INTEGER NOT NULL REFERENCES asset(id),
 number INTEGER NOT NULL CHECK(number > 0),
 status TEXT NOT NULL CHECK(status IN ('review','approved','rejected')),
 uri TEXT NOT NULL, author_id INTEGER NOT NULL REFERENCES member(id),
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 UNIQUE(asset_id,number)
);
CREATE TABLE task_input (
 task_id INTEGER NOT NULL REFERENCES task(id),
 version_id INTEGER NOT NULL REFERENCES asset_version(id),
 PRIMARY KEY(task_id,version_id)
);
CREATE TABLE review (
 id INTEGER PRIMARY KEY, version_id INTEGER NOT NULL REFERENCES asset_version(id),
 reviewer_id INTEGER NOT NULL REFERENCES member(id),
 decision TEXT NOT NULL CHECK(decision IN ('approved','rejected')),
 comment TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX task_episode_status ON task(episode_id,status);
CREATE INDEX dependency_predecessor ON dependency(predecessor_id);
CREATE INDEX version_current ON asset_version(asset_id,status,number DESC);
CREATE VIEW current_approved_version AS
 SELECT v.* FROM asset_version v WHERE v.status='approved' AND NOT EXISTS (
 SELECT 1 FROM asset_version newer WHERE newer.asset_id=v.asset_id
 AND newer.status='approved' AND newer.number>v.number);
CREATE TRIGGER approved_input BEFORE INSERT ON task_input
WHEN (SELECT status FROM asset_version WHERE id=NEW.version_id) <> 'approved'
BEGIN SELECT RAISE(ABORT,'input version must be approved'); END;
CREATE TRIGGER immutable_approved BEFORE UPDATE ON asset_version
WHEN OLD.status='approved'
BEGIN SELECT RAISE(ABORT,'approved version is immutable'); END;
CREATE TRIGGER keep_approved BEFORE DELETE ON asset_version
WHEN OLD.status='approved'
BEGIN SELECT RAISE(ABORT,'approved version cannot be deleted'); END;
