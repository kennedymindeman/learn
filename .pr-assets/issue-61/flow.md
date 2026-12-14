# Flow: a close answer gets one follow-up (`learn review`, issue #61)

Tested commit: 0c8961a. Data: synthetic. A temporary database with one due review card, and the
test suite's fake model (`tests/conftest.py` FakeLLM): no real model was called.

Driver: `~/.cache/agent-builds/agent-issue-61/drive_probe.py`, run from the worktree with `uv run`.
It runs `learn review` the way the terminal does (`cli.main(["review"])`), takes the URL it opens,
and drives that page in Chromium at 390 x 844.

Steps:

1. The review card asks "Why does a type -> item ID -> setting folder tree fight you when you want
   peak value for every item at one setting?". The card has two idea units.
2. Typed a close answer: "close: you walk each directory, collect the data at the bottom, and
   regroup it". Clicked Check answer.
3. The grade came back close with "the tree fixes one grouping order" missing. The page showed
   "One quick follow-up first" and the question "Is peak value per item type easy or hard in that
   tree?". The reference answer, the grade, the units and the grade buttons were hidden. Next was
   disabled. Screenshot: `probe-open.png`.
4. Answered "right: easy, it already groups by type". Clicked Answer.
5. The page showed "Graded good. Your follow-up showed "the tree fixes one grouping order", so
   every idea is there." Both units were marked Has, and the follow-up and the reply were listed
   under them. The reference answer showed. Next was enabled. Screenshot: `probe-right.png`
   (final screenshot).
6. Clicked Next. The page said "Nothing more to do right now." The attempt in the database had
   probe_result "right" and final grade 3 (Good).

The wrong reply, the lost reply with resync, and the no-follow-up cases run in
`tests/test_lesson_page.py::test_a_close_answer_gets_one_follow_up_in_the_browser` and the
session tests.
