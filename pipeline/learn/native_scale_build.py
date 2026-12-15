"""Run the native floor parser with the private, witness-based scale reader."""
import argparse
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import parse_plan_pdf as parser
from native_scale import check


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
        evidence = check(page, info['scale'] or 18., bool(info['scale_src']))
        reports[page.number+1] = evidence
        if evidence['status'] == 'PASS':
            return info | {'scale': evidence['pt_per_ft'], 'scale_src': 'native witnessed dimensions'}
        return info

    def measured(page, nominal):
        evidence = reports.get(page.number+1)
        if evidence and evidence['status']=='PASS':
            return evidence['pt_per_ft'], {}
        return legacy(page, nominal)

    parser.sheet_info, parser.measured_plan_scale = read_sheet, measured
    try:
        parser.main(pdf, outdir, pages, datums)
    finally:
        parser.sheet_info, parser.measured_plan_scale = original_sheet_info, legacy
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
