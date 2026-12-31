# Progress log

## 2026-12-30
Done: first whole pipeline (capture, counting, filter, fingerprints, submit, server, AI rating code). Tests use made-up data and a stand-in AI.
Next: record one real session and compare the timeline with what actually happened.
Untested: real AI rating, a real submission of your own work, long recordings, suspend and resume.

Same day: rating now uses an open model through Ollama (tested on the AI PC with qwen3.6:35b-a3b on two made-up exchanges: 12 to 15 s each, 32k context). `adduser` saves the config.
First real test: hands-on work was missing. Added it to the local timeline; submitting it is still to do.
Timed session: 10.5 min by hand, 13.2 tracked. Cause: AFK with Claude in front counted as reading. Fixed, pause now 30 s. Check on a new session.
Second timed session: 30 s off, with some Firefox research that is not counted at all (1.5 min). Recorder later crashed when a mouse disappeared; fixed. Next: decide how browser research counts.
Added research pages: browser titles matched to project words inside KWin (user chose reading titles). Matching code tested in KWin; not yet tried with real Firefox pages.
Moved matching out of KWin into core.categorize so it works on any system; KDE only reports the front app and title (session bus, not the system log).
Third timed session: 2:41 by stopwatch, 0 counted; browser pages did not match the few project words. Added `check` to see why.
Removed browser tracking (user's call: matching missed too much). Browser time is not counted.
Website and tracker merged into one server (sign-in, token, real home, project, profile and review pages). Tested locally; not deployed yet.
