"""Download only City open-data case metadata; never fetch attachments."""
import argparse
import json
import subprocess
import time
from collections import Counter
from datetime import date, timedelta
from pathlib import Path
from urllib.parse import urlencode

API = 'https://data.austintexas.gov/resource/n8ck-xkda.json'
FIELDS = ('project_name,permit_number,folderrsn,applied_date,issued_date,status_current,'
          'sub_type,number_of_units,number_of_floors,total_new_add_footage,web_link')


def fetch(as_of):
    try:
        start = as_of.replace(year=as_of.year - 3)
    except ValueError:
        start = as_of.replace(year=as_of.year - 3, day=28)
    stop = as_of + timedelta(days=1)
    where = (f"applied_date >= '{start}T00:00:00' AND applied_date < '{stop}T00:00:00' "
             "AND permit_type='Plan Review' AND work_class='New' AND "
             "sub_type in ('R- 101 Single Family Houses','R- 103 Two Family Bldgs')")
    urls = []

    def query(**params):
        if urls:
            time.sleep(2)
        url = API + '?' + urlencode({'$'+k: v for k, v in {'where': where, **params}.items()})
        urls.append(url)
        return json.loads(subprocess.check_output(['/usr/bin/curl','-fsS','--max-time','60',url]))

    count = int(query(select='count(*) as n')[0]['n'])
    rows = []
    for offset in range(0, count, 2000):
        rows.extend(query(select=FIELDS, order='folderrsn', limit=2000, offset=offset))
    if len(rows) != count or len({r['folderrsn'] for r in rows}) != count:
        raise RuntimeError('Count or unique case IDs changed during pagination; no export written')
    return {'start':str(start),'as_of':str(as_of),'query_urls':urls,'count':count,
            'by_year':dict(sorted(Counter(r['applied_date'][:4] for r in rows).items())), 'cases':rows}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--as-of',type=date.fromisoformat,default=date.today())
    parser.add_argument('--out',type=Path,required=True)
    args = parser.parse_args()
    result = fetch(args.as_of)
    args.out.parent.mkdir(parents=True,exist_ok=True)
    args.out.write_text(json.dumps(result,indent=2)+'\n')
    print(result['count'],result['by_year'])
