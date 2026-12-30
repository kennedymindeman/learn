# Course page flow (#168)

Tested commit: e85ed56fcf302a486b3e98383924439d59bdfdae. The commit after it only adds this folder.

Data: synthetic. A temporary database and results folder, with `course-progress` in the results store's file format. The course's own page was a stand-in, so nothing was saved to the live one.

Setup: macOS 27.0.1, Playwright 1.65.3 with Chromium. The script starts the real `learn serve` on port 8797 and stops it at the end.

```sh
uv run .pr-assets/issue-168/flow.py . .pr-assets/issue-168/shots
```

Steps, each at 390x844, 320x640 and 1280x800, in dark and light:

1. With one lesson finished and steps done today and yesterday, open `/course/page`. It shows "Chart design", "1 of 3 lessons finished", Continue and "2-day streak." Nothing scrolls sideways, and Continue is at least 44 px tall. `shots/phone-dark.png`, `shots/phone-light.png`, `shots/desktop-dark.png`, `shots/desktop-light.png`.
2. Tap Continue. The browser opens the course's address.
3. Mark the course finished, then press Back. The page reads the file again: "No course right now", with Chart design under Finished. `shots/phone-dark-finished.png`.
4. Run `learn pause-cards` with today's date, then `--off`. `GET /today` gives the date, then null, with the server still running.

```text
not started: {'course': {'title': 'Chart design', 'lessons_done': 0, 'lessons_total': 3, 'path': '/course/page'}}
finished: {'course': None}
cards_paused_until: 2026-12-29
cards_paused_until: None
flow ok
```

Result: every step showed what it should, with no page errors.
Screenshot: .pr-assets/issue-168/shots/phone-dark-finished.png

Not tested: iPhone Safari, and progress saved by the published course page.
