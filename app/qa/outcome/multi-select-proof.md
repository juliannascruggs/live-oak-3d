# Live selection proof — 2026-12-17

- Live RED: protected payload `70627b5c4419ff6e0c536b07d03f13c01c14717191fcc035d7d22e3225fa3bc5`. Walk accepted the two-face selection, but Push out was hidden for that fixture. Source also independently blocked toolbar edits in Walk even where the buttons rendered.
- Live GREEN: selection fix `2cae093`; matrix below uses the later integrated source `3b8d741`, with shell SHA256 `196d1e324f6a08088b73ae603af871cad951b6c77d5621511dcf794d40539375` and editor SHA256 `1b83fbd12145c27fb27c920aa8ac83aa06fa4bc71910253f23e8d968c1a99eb9`. Browser logged in through the normal form and verified the digest on reload. QA fixtures were confined to disposable browser storage.

| Camera | Desktop Chromium | iPad-sized WebKit |
|---|---|---|
| Walk | 63 passing checks | 59 passing checks |
| Orbit | 62 passing checks | 58 passing checks |
| Top-down 3D | 50 passing checks | Incomplete: double-tap selected the object instead of its top face; downstream rows didn't run |
| Plan | 3D controls excluded; state retained on return | Same |

Walk/Orbit cover one face, two parallel faces, three nonparallel faces, face + object, one object, and two objects. Top-down desktop covers the same set except nonparallel faces. The action rows check the two buttons, bracket shortcut, Tell Ace push, desktop face grip, finish, move, lift, resize, duplicate, rotate and delete. Successful rows check saved edit state, camera position and one History step with Undo/Redo. Incompatible rows check the visible explanation and unchanged state. Desktop arrows, WASD and drag-look passed with faces selected on the immediately preceding integrated payload `2fbb6d34aa2ad2e80f1188c7c7af2fb5a975b4919b224744a2e26df1c836348d`.

## Not proven

This is saved-operation / state evidence from real clicks, not an independent mesh measurement to 1/16 in. It also does not cover physical iPad, touch handle drags, or all direct move/lift gesture variants. The matrix is not fully green.

Reproduce: `QA_PLAYWRIGHT=/path/to/playwright EXPECT_EDITOR=<served-editor-digest> node app/qa/outcome/multi-select-actions.cjs https://designease.org/`. Use `DEVICE=ipad MODE='Top-down 3D'` for the outstanding row or `DEVICE=desktop SMOKE=1 NAV=1` for Walk navigation.
