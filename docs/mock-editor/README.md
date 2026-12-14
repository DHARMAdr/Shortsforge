# ShortsForge layout mock

Open `index.html` in any browser (no install, no server). It is a prototype of the editor layout only; it edits no
video and does not touch the real editor. `page.html` is the same page without the outer HTML wrapper (used for
publishing). Tested with a Playwright script (28 checks: panel dividers by mouse/keyboard, lock, reset, tracks,
clip drag, Settings X/Esc/outside click, feedback report Copy/Copy All/Clear/JSON/Markdown, reload persistence).
Download buttons use the Claude "downloads" capability in the published page and a normal download link when you open the file yourself;
so the report text box below the buttons can be selected and copied instead.
