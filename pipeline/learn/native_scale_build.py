"""Run the native floor parser with the private, witness-based scale reader."""
import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import parse_plan_pdf as parser
from native_scale import check, printed_prior


def build(pdf, outdir, pages, datums):
    # The public parser is unchanged. Wrap its scale hook before any geometry
    # is generated so walls, doors, room polygons and stairs use the same units.
    legacy = parser.measured_plan_scale
    original_sheet_info = parser.sheet_info
    reports = {}

    def read_sheet(page):
        info = original_sheet_info(page)
        if page.number+1 not in pages:
            return info
        from floor_viewports import split_viewports
        if split_viewports(page):
            return info  # Each viewport is verified on its own below.
        prior = printed_prior(page, info['scale'] if info['scale_src'] else None)
        evidence = check(page, prior or 18., prior is not None)
        reports[page.number+1] = evidence
        if evidence['status'] == 'PASS':
            return info | {'scale': evidence['pt_per_ft'], 'scale_src': 'native witnessed dimensions'}
        return info

    def measured(page, nominal):
        from floor_viewports import Viewport, split_viewports
        evidence = reports.get(page.number+1)
        if isinstance(page, Viewport):
            level = next(level for level, _, view in split_viewports(page.page) if view.rect == page.rect)
            evidence = reports[f'{page.number+1}:{level}'] = check(page, nominal, True)
        if evidence and evidence['status']=='PASS':
            return evidence['pt_per_ft'], {}
        return legacy(page, nominal)

    from native_stair_review import REVIEWS, assemble
    from round import read, dump, sha
    reviewed = sha(Path(pdf)) in REVIEWS
    original_shift = parser.shift_floor
    original_swing = parser.swing_jambs
    offsets = []
    if len(pages) == 2:
        import pymupdf
        from native_stair_notes import audit
        with pymupdf.open(pdf) as doc:
            notes = audit(doc, sorted(pages))
        # A full stair specification identifies the native CAD family whose
        # arcs terminate at finish faces inset from the structural jamb caps.
        if notes and notes['status'] == 'RISE_VERIFIED':
            def finish_swing(rect, h, v, ppf, *, finish_offset=False):
                return (original_swing(rect, h, v, ppf) or
                        original_swing(rect, h, v, ppf, finish_offset=True))
            parser.swing_jambs = finish_swing

    def record_shift(floor, x, y):
        offsets.append((x, y))
        return original_shift(floor, x, y)

    parser.sheet_info, parser.measured_plan_scale = read_sheet, measured
    parser.shift_floor = record_shift
    try:
        parser.main(pdf, outdir, pages, datums)
        model = Path(outdir)/'house.json'
        if model.is_file() and len(pages)==2 and all(reports.get(p, {}).get('status')=='PASS' for p in pages):
            import pymupdf
            from native_stair_notes import audit as audit_stair_notes
            with pymupdf.open(pdf) as doc:
                notes = audit_stair_notes(doc, sorted(pages))
            if notes is not None:
                dump(Path(outdir)/'native-stair-notes.json', notes)
                if notes['status'] == 'RISE_VERIFIED' and not reviewed:
                    from noted_straight import compile_straight
                    with pymupdf.open(pdf) as doc:
                        preview = compile_straight(doc, read(model), offsets, notes)
                    if preview is not None:
                        dump(Path(outdir)/'whole-house-preview.json', preview | {'source_sha256': sha(Path(pdf))})
        if reviewed and model.is_file():
            import pymupdf
            with pymupdf.open(pdf) as doc:
                preview, audit = assemble(doc, pdf, read(model), offsets)
            dump(Path(outdir)/'native-stair-review.json', audit)
            if preview is not None:
                dump(Path(outdir)/'whole-house-preview.json', preview)
    finally:
        parser.sheet_info, parser.measured_plan_scale = original_sheet_info, legacy
        parser.shift_floor = original_shift
        parser.swing_jambs = original_swing
        from json import dumps
        (Path(outdir)/'native-scale.json').write_text(dumps(reports, indent=2)+'\n')


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('pdf')
    cli.add_argument('outdir')
    cli.add_argument('--pages', required=True)
    cli.add_argument('--datums', default='')
    args = cli.parse_args()
    build(args.pdf, args.outdir, {int(p) for p in args.pages.split(',')},
          [int(p) for p in args.datums.split(',') if p])


if __name__ == '__main__':
    main()
