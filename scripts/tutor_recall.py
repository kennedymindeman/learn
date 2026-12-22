"""Later recall after browser reviews with a tutor question.

    LEARN_DB=/path/to/learn.db uv run python scripts/tutor_recall.py

Compare scheduled misses with and without a completed Ask tutor exchange.
The data cannot show who saw the question or whether tutoring caused a change.
Count the very next scheduled answer only if at least 24 hours passed, the
version is still current and there was no recorded help on the submitted step.
"""

import sqlite3
from contextlib import closing

from learn import lessons, store

# Pair before filtering. A hinted or failed next review rules out the pair
# even when the learner got it right on a later review. Use client[0] because
# the browser adds revealed_at after submitting a normal unaided answer.
PAIRS = """
WITH scheduled AS (
    SELECT a.id, lead(a.id) OVER (PARTITION BY a.card_id ORDER BY a.id) AS next_id
    FROM attempts a JOIN steps s ON s.id = a.step_id
    WHERE s.lesson_id IS NULL AND s.retry = 0
)
SELECT max(c.reply IS NOT NULL) AS replied, n.*
FROM scheduled p
JOIN attempts m ON m.id = p.id
JOIN attempts n ON n.id = p.next_id AND n.card_version = m.card_version
JOIN cards k ON k.id = n.card_id AND k.version = n.card_version
JOIN review_logs r ON r.id = m.review_log_id AND r.origin = 'review'
JOIN review_logs t ON t.id = n.review_log_id AND t.origin = 'review'
LEFT JOIN confusions c ON c.attempt_id = m.id AND c.mode = 'ask'
    AND c.created_at < n.received_at
WHERE m.device = 'web' AND m.tutor_question IS NOT NULL
    AND m.grade_status = 'done' AND n.grade_status = 'done'
    AND m.final = m.proposed AND n.final = n.proposed
    AND m.final IN (1, 2) AND n.final BETWEEN 1 AND 4
    AND m.overridden_at IS NULL AND n.overridden_at IS NULL
    AND m.other_reading IS NULL AND n.other_reading IS NULL
    AND (m.probe IS NULL OR m.probe_result = 'wrong') AND n.probe IS NULL
    AND julianday(n.received_at) - julianday(m.received_at) >= 1
    AND coalesce(json_extract(n.client, '$[0].hints'), 0) = 0
    AND json_extract(n.client, '$[0].revealed_at') IS NULL
    AND NOT EXISTS (
        SELECT 1 FROM confusions WHERE step_id = n.step_id AND attempt_id IS NULL
    )
GROUP BY m.id
HAVING count(c.id) = 0 OR max(c.reply IS NOT NULL)
"""


def report(conn):
    results = {"Tutor replied": [], "No tutor request": []}
    for review in conn.execute(PAIRS):
        card = store.get_card(conn, review["card_id"])
        group = "Tutor replied" if review["replied"] else "No tutor request"
        results[group].append(lessons._tutor_grade(conn, card, review) == "passed")
    print("Tutor use on the initial scheduled attempt, excluding retries")
    print(
        "Next scheduled review at least 24 hours later, no recorded help on that step"
    )
    for group, outcomes in results.items():
        print(f"{group}   {sum(outcomes)} correct out of {len(outcomes)}")
    print("These counts cannot show whether tutoring caused a difference.")


if __name__ == "__main__":
    uri = store.db_path().resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as db:
        db.row_factory = sqlite3.Row
        report(db)
