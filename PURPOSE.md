# PURPOSE — Live Oak / House-to-3D (Ace Assistant topic 2448)

Julianna's own words, kept and added to and never rewritten away. Newest clarification at the bottom. Read all of it before every task in this thread.

## The purpose (Dec 6–7 2026)
1. **The product:** recreate anyone's real space in 3D, accurately and automatically, from what's already available (listing photos, floor plans, city permit plans, aerial). Then give ANY designer, on ANY computer, easy tools to redesign that space and "wow" their clients. Benchmark: at Art Basel a guy took 3 photos of Julianna, paid $40, and got back a very realistic 3D/video of her. Do that for architecture and design.
2. **Speed:** about 20 minutes per house, for a house twice the size of 900 W Live Oak. Fully automatic.
3. **No hand-holding:** the system must NOT need her feedback. "Don't waste my time just making the 3D model right." Her corrections are only worth giving if every one becomes a general rule plus an automatic check, so it's never needed again.
4. **Train yourself, at scale, 24/7:** learn from every house, not just hers. Training sources: MLS listing photos (thousands of homes, especially new builds), floor plans and permit plan sets in Austin Build + Connect, aerials. The system should keep getting smarter without her.
5. **End experience:** a website or app that's dead easy (iPad or desktop): move things around, swap materials from product links at true scale, add decks, kitchens and landscaping. Unreal Engine for full walkthroughs; Ace drives it, and she won't relearn Unreal.
6. **900 W Live Oak is the example and the test house,** not the goal. Her 23 corrections (BRIEF-v4.md) are its acceptance tests.
7. **This topic (2448) is the big job** for the coming stretch. Keep working it until it's amazing.

## How Ace must work here (from her corrections)
- Before every task: does this step move the TOOL forward, or am I hand-fixing one model? Hand-fixing one house is the wrong move unless it's directly a test case for the tool.
- Never send her a model to proofread. Send her what the tool did on its own: time taken, the score on the acceptance tests, what it learned.
- When she gives feedback: classify it into LESSONS.md, add an automatic check, fix the pipeline, re-run.
- Ask her only what no source can answer, and every answer becomes a rule.
- Measure everything: time per house, accuracy per check.

## Clarifications log (append; never delete)
- 2026-12-06: original 10-min voice memo (Unreal, CubiCasa or scans not needed, product links, roof deck, yard, website not an app).
- 2026-12-07 a.m.: Floor Plan Graphics as-built plan is the authority for what was built.
- 2026-12-07 p.m.: she's not here to fix one model. Build the automatic ~20-minute tool; feedback must train the system.
- 2026-12-07 evening: self-training at scale, 24/7, on all MLS and AB+C houses; Art Basel 3-photo benchmark; tools for any designer; a purpose-keeper process that re-anchors Ace BEFORE each task; a "Staying on task" topic to develop that.
- 2026-12-07 ~19:40: "You didn't fix the model at all. WTF" — progress must show up in the actual 3D model she sees. The tool's job is to produce a better model; internal scores without a visibly better model at her link don't count. Every working session ends with the tool-generated model published if it beats the current one.
- 2026-12-08 afternoon: hand-built/plan-parsed model judged "pretty fucking terrible" (stairs still wrong, stray lip on upper stucco, doors poking out of walls, half her corrections ignored; self-scores abysmal). "This is totally not the right path." Direction: capture the real house with an existing scanning tool — she has CubiCasa — and build from the scan. Scans are the ground truth; plan-guessing is not good enough to show her.
- 2026-12-08 evening: she'll scan with Polycam (free 7-day Business trial), inside AND outside, instead of CubiCasa.
- 2026-12-08 night: "The FloorPlan should have everything you needed and then the photos added to that and made it even better." Plan + photos is the method; the build quality was the failure, not the inputs. No scan needed from her.
- 2026-12-10 night: original elevation drawings are a required source; nothing in the model should be offset from what the elevations show.
- 2026-12-10 22:40: "You're not using enough of the photos. You need to remember to cross reference these — put this somewhere you can't forget. Huge miss: you left the house floating above the ground. You need accurate elevations. Put a system in place where there's a list of what needs to be right and you check it and confirm against many additional photos." → STANDING RULE: every publish runs the REQUIREMENTS CHECKLIST (CHECKLIST.md) against ALL listing/owner photos that show each item, not 4; grade/foundation/heights come from the permit elevation datums. Nothing is "done" or published while any checklist item fails or is unverified against at least 2 photos where 2 exist.
- 2026-12-11: "Map the outside photos to the inside and floorplan." Every exterior opening/feature is linked to its plan opening, the room behind it, and every exterior AND interior photo showing it; checks require agreement across all three.
- 2026-12-11 midday: "Look at your photos count the windows and doors... There is not window immediately to the left of the front door, but you put one there... If there are discrepancies between the floor plan and photos, use the photos. Your renders should never have rogue windows." → PHOTOS WIN over plan for opening existence/placement; every facade opening count and order must match the photos; no opening without photo or plan evidence.
- 2026-12-11: "stop inventing chain link fences that don't exist." → no site element without photo evidence (R36).
- 2026-12-11 afternoon: "You're terrible at viewing perspective. You're looking at pixels and trying to match images together. No. Look at the image and think about where things are supposed to be. Then put things in the right place in 3D. Remember: we're building a tool that needs to get better over time, not just making the pictures better." → Photos are READ into a structured description of the house (which wall, which floor, what is next to what, how far along between corners/landmarks), and the 3D is BUILT from that description by the pipeline, for any house. Pixel/side-by-side matching is only a final sanity check, never the method.
- 2026-12-11 ~14:00: "why do you continue to take forever on these, I keep telling you to give me the quick renders." → STANDING: send a quick render to the thread within minutes of every change, BEFORE any long check runs; long checks run after, never instead.
- 2026-12-11 ~14:20: "The two windows to the left of the door are wrong. Look at the fucking floor plan." / "Why do you refuse to build from the floorplan?" → The floor plan decides which windows/doors exist, where, and how wide. Photos only add appearance. (Supersedes the midday "use the photos" reading for existence.)
- 2026-12-11 ~14:35: "You know there's an end wall window and yet... You're putting it about 5 feet over. Figure out how you keep getting this wrong and solve it at the root." → Placement errors must be fixed at the cause: every photo gets a solved camera (from known plan corners), the plan/model openings are projected into it, and any offset is measured in feet on the wall, not guessed by eye.
