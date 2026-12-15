#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.13"
# dependencies = ["shapely", "pymupdf", "numpy"]
# ///
"""Rebuild a saved editor scene from an existing live-intake directory."""
import argparse
import json
from pathlib import Path
from time import perf_counter
from city_plans import write_json
from scene_bundle import editor_bundle
from scene_permits import register_site, place_floors
from scene_pipeline import stamp


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('intake',type=Path)
    cli.add_argument('output',type=Path)
    args=cli.parse_args()
    intake=args.intake.resolve()
    topo=json.loads((intake/'topo.json').read_text())
    city=intake/'city'
    report=json.loads((city/'report.json').read_text())
    if topo['status']!='ready' or topo['address']!=report['normalized'] or report['source_type']!='austin_build_connect' or not report.get('portal',{}).get('inventory_complete') or report.get('selected',{}).get('match')!='exact_street' or not report['selected']['status_current'].lower().startswith(('approved','closed','final')):
        cli.error('Existing live-intake artifacts do not verify the same address and approved permit')
    start=perf_counter()
    site=register_site(topo,(report,city),intake)
    site.update(address=topo['address'],generated_at=stamp(),seconds=round(perf_counter()-start,3),freshness='previous live intake')
    write_json(intake/'lot-snapshot-site.json',site)
    if site['status']=='blocked':
        print(site['reason'])
        return 2
    start=perf_counter()
    placement=place_floors(topo,site,intake)
    placement.update(seconds=round(perf_counter()-start,3),generated_at=stamp())
    write_json(intake/'lot-snapshot-placement.json',placement)
    print(placement['status'],placement['reason'],site['parcel_fit_max_ft'],site['seconds'],placement['seconds'])
    bundle=editor_bundle(topo,site,placement)
    if not bundle:
        return 2
    args.output.mkdir(parents=True,exist_ok=True)
    for name,data in bundle.items():
        write_json(args.output/f'{name}.json',data)
    return 0


if __name__=='__main__':
    raise SystemExit(main())
