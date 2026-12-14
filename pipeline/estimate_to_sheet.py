"""Convert an exported estimate CSV or its JSON grid to a cached XLSX.

Usage: uv run --with xlsxwriter python pipeline/estimate_to_sheet.py input.csv output.xlsx
"""
import argparse
import csv
import json
import math
from pathlib import Path

import xlsxwriter

NUMERIC = frozenset('CEFGILMORSTV')
COLUMNS = 'ABCDEFGHIJKLMNOPQRSTUV'


def export(source, destination):
    if source.suffix.lower() == '.json':
        grid = json.loads(source.read_text())
    else:
        with source.open(encoding='utf-8-sig', newline='') as stream:
            grid = list(csv.reader(stream))
    if not grid or any(len(row) != len(COLUMNS) for row in grid):
        raise ValueError('Expected a 22-column Estimate grid.')
    with xlsxwriter.Workbook(destination, {'strings_to_urls': False, 'strings_to_formulas': False}) as workbook:
        sheet = workbook.add_worksheet('Estimate')
        money = workbook.add_format({'num_format': '$#,##0.00'})
        sheet.freeze_panes(0, 1)
        sheet.set_column('A:A', 42)
        sheet.set_column('B:V', 17)
        sheet.write_row(0, 0, grid[0])
        end = len(grid)
        totals = {c: 0 for c in 'LRST'}
        for n, row in enumerate(grid[1:], 2):
            formulas = {'G':f'IF(F{n}>0,ROUNDUP(ROUND(C{n}*(1+E{n}/100)/F{n},10),0),C{n}*(1+E{n}/100))', 'L':f'ROUND(G{n}*I{n},2)', 'R':f'ROUND(M{n}*O{n},2)', 'S':f'ROUND(L{n}*V{n}/100,2)', 'T':f'ROUND(SUM(L{n},R{n},S{n}),2)'}
            for index, (c, value) in enumerate(zip(COLUMNS, row)):
                if value in ('', None):
                    continue
                if c not in NUMERIC:
                    sheet.write_string(n-1, index, str(value))
                    continue
                value = float(value)
                if not math.isfinite(value):
                    raise ValueError(f'Nonfinite value in {c}{n}.')
                if c in formulas:
                    sheet.write_formula(n-1, index, '='+formulas[c], money if c in totals else None, value)
                else:
                    sheet.write_number(n-1, index, value, money if c in 'IO' else None)
                if c in totals:
                    totals[c] += value
        sheet.write_string(end, 0, 'Known subtotal')
        if end > 1:
            sheet.autofilter(f'A1:V{end}')
            for c, value in totals.items():
                sheet.write_formula(f'{c}{end+1}', f'=ROUND(SUM({c}2:{c}{end}),2)', money, round(value, 2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path)
    parser.add_argument('destination', type=Path)
    args = parser.parse_args()
    export(args.source, args.destination)
