"""Read and corroborate explicit stair specifications; no geometry from notes alone."""
import re

FLOOR = re.compile(r'(\d+) TREADS AT (\d+)" EACH, VERIFY\s+(\d+) RISERS AT \+/- (\d+\.\d+)" = (\d+) (\d+)/(\d+)" TOTAL RISE')
SECTION = re.compile(r'(\d+) RISERS AT (\d+\.\d+)"\s+AT (\d+) (\d+)/(\d+)" TOTAL RISE')


def reconcile_notes(lower, upper, section):
    notes = [set(FLOOR.findall(text)) for text in (lower, upper)]
    corroboration = set(SECTION.findall(section))
    if notes[0] != notes[1] or len(notes[0]) != 1 or len(corroboration) != 1:
        return None
    t, pitch, r, riser, whole, num, den = next(iter(notes[0]))
    if (r,riser,whole,num,den) != next(iter(corroboration)) or not 0 < int(num) < int(den):
        return None
    rise = int(whole)+int(num)/int(den)
    if int(t)+1 != int(r) or not 6 <= rise/int(r) <= 7.75 or abs(int(r)*float(riser)-rise)>.5:
        return None
    return int(t),int(r),int(pitch),rise


def audit(doc, pages):
    if len(pages)!=2:
        return None
    lower,upper = [doc[p-1].get_text() for p in pages]
    if not FLOOR.search(lower) or not FLOOR.search(upper):
        return None
    matches = [(p.number+1, n) for p in doc if p.number+1 not in pages
               and (n:=reconcile_notes(lower,upper,p.get_text()))]
    if len(matches)!=1:
        return {'status':'UNRESOLVED','reason':'No unique corroborating section'}
    section,(treads,risers,pitch,rise)=matches[0]
    return dict(status='RISE_VERIFIED', treads=treads, risers=risers, tread_inches=pitch,
                rise_inches=rise, floor_pages=pages, section_page=section,
                next='Verify complete directional run and upper opening in registered geometry')
