import sqlite3
from contextlib import closing

from src.config import DB_PATH


def _run(sql, args=()):
    with closing(sqlite3.connect(DB_PATH)) as c, c:
        c.execute("CREATE TABLE IF NOT EXISTS interviews(candidate_id INT, job_id INT, score REAL,"
                  " transcript TEXT, PRIMARY KEY(candidate_id, job_id))")
        c.execute("CREATE TABLE IF NOT EXISTS feedback(user_id INT PRIMARY KEY, rating INT)")
        return c.execute(sql, args).fetchall()


def save_interview(cid, job_id, score, transcript):
    _run("INSERT OR REPLACE INTO interviews VALUES(?,?,?,?)", (cid, job_id, score, transcript))


def interviews(job_id):
    return {r[0]: (r[1], r[2]) for r in _run("SELECT candidate_id, score, transcript FROM interviews WHERE job_id=?", (job_id,))}


def save_feedback(user_id, rating):
    _run("INSERT OR REPLACE INTO feedback VALUES(?,?)", (user_id, rating))


def satisfaction():
    avg, n = _run("SELECT AVG(rating), COUNT(*) FROM feedback")[0]
    return (avg or 0) * 20, n
