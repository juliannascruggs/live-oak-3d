# Revision 4: owner's walkthrough corrections (Dec 7 2026)

The owner walked the live model and dictated these corrections. They are the AUTHORITY: they override anything earlier, including our own guesses. Do every item. The current live code in app/ is the base. Ignore build/v3-pass3-src, which was rejected.

## Photos she named (from 900wliveoak.com, in site order)
- Photo 1 = `photos/site/site_img4.jpg` (carport/street view: gray wall inside the carport; rocks behind it)
- Photo 2 = `photos/site/site_img6.jpg` (entry side: overhangs, the window left of the front door, walkway grading, sconces)
- Photo 3 = `photos/site/site_img3.jpg` (more overhangs, the missing window, stucco vs siding on the ground floor)
- Photo 4 = `photos/site/site_img1.jpg` (white stucco fireplace mass over the gray brick, wood siding under the 2nd-floor stucco, sliders)
- `photos/site/site_doc0.png` = a floor-plan page from the site; use it too.
- Interior photos: `photos/mls/*` (kitchen 009/010/012/013, living 016/018/006, entry 015, bedrooms 020–032, baths 023/026/029/033/034, den 024/025, office 030).
The Floor Plan Graphics DXF/PDF remains the authority for walls, doors and stairs. Read the room layout off `source/*013877WithDimensions.pdf` and `app/fpg.png` (use the vision helper on crops).

## EXTERIOR
### Carport
1. The carport is NOT enclosed on the north side. Remove the big black panel there.
2. Remove the fence from the carport. The fence only continues the fence along the WEST side of the lot. What looks like a back fence in the carport is wrong: photo 1 shows rocks there.
3. The little blue wall on the north side of the carport: you made it long facing east. It should be long running north–south. Match the gray walls visible inside the carport in photo 1.
4. Add the missing little post at the NORTHWEST corner of the carport.
5. Remove the random post on the path from the carport to the front door.
6. Add the missing walkway (little sidewalk) from the carport up to the front door. Show the grade: the rocks sit relative to the walk as in photo 2, with the walk stepping up to the door.

### Facades
7. Add a window to the LEFT of the front door (photo 2).
8. Overhangs: there is an overhang ABOVE the black siding on the upper floor, AND another overhang BELOW the upper windows, above the lower siding (photos 2 and 3). Model both as projecting horizontal ledges/soffits.
9. Add one or two wall sconces on the first floor by the entry (photo 2).
10. Photo 3: fix the overhangs above the siding and the last door. Add the missing window there. Add the window to the left of the stucco piece.
11. Materials, the whole house:
   - The ENTIRE second floor is WHITE STUCCO, plus a little BLACK WOOD siding only on the inset areas. On the north, east and south sides those are the only upper-floor materials.
   - There is NO blue cinder block anywhere. Remove all blue. Some GRAY cinder block (brick) is on the west side of the house. Ground-floor areas that are stucco in the photos must be stucco (photo 3).
   - Photo 4: a WHITE STUCCO mass sits in front of the gray brick on the first floor. This is the FIREPLACE, and it projects out a little from the wall. A strip of WOOD siding sits just below the second-floor white stucco there.
12. Photo 4 geometry: the second floor OVERHANGS the first floor. Do NOT punch the first floor in. The wall with the sliding glass door is FLUSH with the gray wall. Only the fireplace stucco mass projects outward.

## INTERIOR (follow the FPG floor plan)
### Ground floor
13. Kitchen: remove the random walls in front of the cabinets. Place the cabinets and walls where the photos show them (009, 010, 012, 013). The island is in the wrong place; move it to match the photos.
14. Stairs: enter the front door and go right, and the staircase starts there on your LEFT. Going up, the remaining flight turns LEFT. Never put the stairs inside a bedroom. Follow the FPG stair drawing exactly on both floors.
15. Add the door into the ground-floor bedroom, and a door from that bedroom into its bathroom. Finish out that bathroom (shower, toilet, vanity; see 023/026/029/033). Add the closet in that bathroom.
16. Under the stairs: in the front door, turn right, then immediately left (before the stairs), then left again. That's a COAT CLOSET with a door, not an open gap. A POWDER BATHROOM is also right there (FPG shows the toilet and basin). Remove the doubled-up walls and the unreachable room.
17. Living room, left of the front door past the kitchen: add the FIREPLACE (low rectangular, dark wall, TV above; photos 016/006), the DESK, the window LEFT of the fireplace and the window LEFT of the sliding glass door. Add a SKYLIGHT above the desk.

### Second floor
18. Fix the floor plan of the second living room and the bedrooms to match FPG exactly.
19. Add doors into EVERY bedroom and EVERY bathroom, with door leaves at the FPG positions and swings.
20. Remove the wall in the middle of the primary bedroom. Remove the random wall blocking the hallway once you enter the primary bedroom.
21. Add the LAUNDRY CLOSET (FPG).
22. Primary bedroom: add the big blocky built-in (vision helper: look at 020/022/030/031 and the FPG plan), and the DESK.
23. Bathrooms upstairs: finish them out (tub, shower, toilet, vanity) at the FPG fixture positions.

## How to work
- To view images, use ONLY the vision helper: `cd ~/.hermes/hermes-agent && timeout 250 venv/bin/python -c "import asyncio,json;from tools.vision_tools import vision_analyze_tool;print(json.loads(asyncio.run(vision_analyze_tool('<abs path>','<question>')))['analysis'])"`. One image per call. Crop and zoom with pillow for detail. Always read the output.
- Before you code the interior, write `app/plan-rooms.md`: every room, wall, door (width, hinge side, swing), window, closet and fixture on both floors, read off the FPG plan with dimensions. Then build from that.
- QA: keep `app/qa/check.py` passing. Add checks that the stairs aren't in any bedroom, every bedroom and bath has a door, there's no blue material anywhere, the carport's north side is open, and the 2nd-floor exterior materials are only stucco plus black wood.
- Render, and save to `app/qa/v4/`: a ground-floor top-down cutaway, a 2nd-floor top-down cutaway, and views matched to photos 1–4. Put each side by side with its photo, and with the FPG plan for the cutaways. Use the vision helper to list every remaining mismatch, then fix and repeat. Do at least 3 passes.
- Write `app/qa/v4/checklist.md`: all 23 items, each marked DONE with evidence, or NOT DONE with the reason.
- Do not publish, git push or contact anyone. Disk is ~4 GB free.
