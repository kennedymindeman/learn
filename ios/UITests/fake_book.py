"""The book fake_serve.py seeds for FlowTests' reading tests.

Two sections, the copy numbered by volume (Vol. I has 7 chapters here), stored the way
books.import_book stores a book but without its check against a source text. Prose holds
{ch:N} tokens, rendered in that numbering. Recall is free text only: a passed section's
multiple-choice recall cards would turn up in FlowTests' reviews.
"""

from learn import reading, session, store

# What the fake Whisper hears for the spoken recall answer (its prompt mentions knighthood).
HEARD = (
    "He was in trade in Meryton and was knighted for an address to the King as mayor."
)

# Guess questions: (prompt, answer, options or None for typed, the guess seeded or None).
SECTIONS = [
    {
        "from": 1,
        "to": 7,
        "summary": "The Bennets meet Bingley and Darcy ({ch:1} to {ch:7}).",
        "preview": [
            (
                "How would you guess Mr. Bennet talks to his wife?",
                "With teasing and dry sarcasm",
                [
                    "With teasing and dry sarcasm",
                    "With patient, careful explanations",
                    "Rarely at all; he is afraid of her",
                    "With open anger",
                ],
                "With teasing and dry sarcasm",
            ),
            (
                "By the end of the first public ball, what does the neighbourhood think of Mr. Bingley?",
                "Amiable, lively and unreserved",
                [
                    "Proud and hard to please",
                    "Too shy to dance",
                    "Amiable, lively and unreserved",
                    "Handsome, but cold to everyone he meets",
                ],
                "Too shy to dance",
            ),
            (
                "Mrs. Bennet hears that Netherfield Park is let at last. What does she want her husband to do first?",
                "Call on Mr. Bingley as soon as he arrives, so the daughters can be introduced to him.",
                None,
                "Invite him to dinner",
            ),
        ],
        "recall": [
            (
                "How did Sir William Lucas get his knighthood?",
                "He had been in trade in Meryton and was knighted after presenting an address to the King while he was mayor.",
            ),
            (
                "By the end of {ch:6}, what about Elizabeth has Darcy started to notice?",
                "Her fine eyes: her face is made uncommonly intelligent by the beautiful expression of her dark eyes.",
            ),
        ],
        "quotes": [
            {
                "id": "truth",
                "ch": 1,
                "start": "It is a truth universally acknowledged,",
                "rest": "that a single man in possession of a good fortune, must be in want of a wife.",
                "who": [
                    "The narrator, in the novel's opening sentence",
                    "Mrs. Bennet, to her husband, about Netherfield",
                    "Charlotte Lucas, to Elizabeth, about marriage",
                ],
                "why": "It sets the ironic tone: the universal truth is what mothers like Mrs. Bennet want to believe.",
            },
            {
                "id": "tolerable",
                "ch": 3,
                "start": "She is tolerable:",
                "rest": "but not handsome enough to tempt me.",
                "who": [
                    "Darcy, to Bingley at the Meryton assembly",
                    "Bingley, to Darcy, about Jane",
                    "Mr. Collins, to Elizabeth at Longbourn",
                ],
                "why": "Elizabeth overhears it, and her dislike of Darcy starts here: his pride, and her wounded vanity.",
            },
        ],
        "concepts": [
            (
                "Pride versus vanity",
                "Mary Bennet draws a distinction between pride and vanity. What is it?",
                "Pride is what you think of yourself; vanity is what you want others to think of you.",
            )
        ],
    },
    {
        "from": 8,
        "to": 12,
        "summary": "Jane falls ill at Netherfield ({ch:8} to {ch:12}).",
        "preview": [
            (
                "Jane rides to Netherfield in the rain. Guess what happens next.",
                "She catches a cold and has to stay there",
                [
                    "Bingley sends her home at once",
                    "She catches a cold and has to stay there",
                    "She meets an officer on the road",
                ],
                None,
            ),
            (
                "Elizabeth walks three miles to see Jane. How do you guess the Bingley sisters react?",
                "They are shocked by her muddy petticoat and mock her once she has gone.",
                None,
                None,
            ),
        ],
        "recall": [
            (
                "Why does Elizabeth come to Netherfield?",
                "To nurse Jane, who fell ill after riding there in the rain.",
            )
        ],
        "quotes": [],
        "concepts": [],
    },
]

# Joining mid-book needs a section past the two the first move passes.
JOIN = [
    *SECTIONS,
    {
        "from": 13,
        "to": 17,
        "summary": "Mr. Collins arrives ({ch:13} to {ch:17}).",
        "preview": [
            (
                "Mr. Bennet reads out a letter from a cousin he has never met. Guess what the cousin wants.",
                "To make peace, and to marry one of the daughters.",
                None,
                None,
            )
        ],
        "recall": [
            (
                "Who is Mr. Collins?",
                "Mr. Bennet's cousin, a clergyman, who will inherit Longbourn.",
            )
        ],
        "quotes": [],
        "concepts": [],
    },
]


def add(conn, sections):
    """The book's rows and cards; returns (book id, section ids)."""
    now = store.now().isoformat()
    with conn:
        book = conn.execute(
            "INSERT INTO books (slug, title, author, source_url, numbering, volumes, created_at) VALUES (?,?,?,?,?,?,?)",
            (
                "pride-and-prejudice",
                "Pride and Prejudice",
                "Jane Austen",
                "https://www.gutenberg.org/ebooks/1342",
                "volumes",
                "[7, 5, 5]",
                now,
            ),
        ).lastrowid
        ids = [
            conn.execute(
                "INSERT INTO book_sections (book_id, key, idx, first_ch, last_ch, summary) VALUES (?,?,?,?,?,?)",
                (book, f"s{i + 1}", i, s["from"], s["to"], s["summary"]),
            ).lastrowid
            for i, s in enumerate(sections)
        ]

    def card(
        sid, item, role, ch, prompt, answer, kind="free", options=None, why="", key=None
    ):
        cid = store.add_card(
            conn,
            prompt,
            answer,
            "Pride and Prejudice",
            kind=kind,
            options=options,
            explanation=why,
        )
        with conn:
            conn.execute(
                "INSERT INTO book_cards VALUES (?,?,?,?,?,?)",
                (cid, sid, item, role, ch, key),
            )

    for sid, s in zip(ids, sections):
        for j, (q, answer, options, _) in enumerate(s["preview"]):
            kind = "mc" if options else "free"
            card(sid, f"preview-{j}", "preview", s["from"], q, answer, kind, options)
        for j, (q, answer) in enumerate(s["recall"]):
            card(sid, f"recall-{j}", "recall", s["to"], q, answer)
        for q in s["quotes"]:
            line, ch, key = f"“{q['start']} {q['rest']}”", q["ch"], q["id"]
            card(sid, f"line_finish-{key}", "line_finish", ch,
                 f"Finish the line: “{q['start']} …”", f"…{q['rest']}", key=key)  # fmt: skip
            card(sid, f"line_who-{key}", "line_who", ch, f"Who says it, and when? {line}",
                 q["who"][0], "mc", sorted(q["who"]), key=key)  # fmt: skip
            card(sid, f"line_why-{key}", "line_why", ch, f"Why does this line matter? {line}",
                 q["why"], key=key)  # fmt: skip
        for title, q, answer in s["concepts"]:
            card(sid, f"concept-{title}", "concept", s["to"], q, answer, why=title)
    return book, ids


def seed(conn):
    """Read up to Vol. I, ch. 6, the first section's guesses made before reading it."""
    book, ids = add(conn, SECTIONS)
    guesses = {q: g for q, _, _, g in SECTIONS[0]["preview"]}
    sid = session.start(conn, section=ids[0])
    while step := session.next_step(conn, sid):
        session.submit(conn, sid, step["step_id"], guesses[step["prompt"]])
    session.end(conn, sid)
    reading.move_bookmark(conn, book, 6)
