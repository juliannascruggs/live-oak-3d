import json
from homeharvest import scrape_property
out=[]
for z in ['78704','78703','78702','78745']:
    for lt in ['sold','for_sale']:
        try:
            kw=dict(past_days=1095) if lt=='sold' else {}
            df=scrape_property(location=z,listing_type=lt,**kw)
            out+=json.loads(df.to_json(orient='records',default_handler=str))
            print(z,lt,len(df),flush=True)
        except Exception as e: print(z,lt,'ERR',str(e)[:150],flush=True)
json.dump(out,open('listings_raw.json','w'))
