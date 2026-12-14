"""Loopback product lookup for the static Design Studio. No accounts or purchases."""
import argparse
import html
import json
import re
import sys
from datetime import date
from hashlib import sha256
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, quote, urlsplit
from urllib.request import Request, HTTPRedirectHandler, build_opener
from xml.etree import ElementTree
from concurrent.futures import ThreadPoolExecutor

from product_fetch import ProductHTML, extract, products

ROOT = Path(__file__).resolve().parent
CACHE = ROOT / 'cache/products'
RETAILERS = ('abt.com','ajmadison.com','bestbuy.com','homedepot.com','lowes.com','build.com','flooranddecor.com','llflooring.com','subzero-wolf.com','superarbor.io')
ALLOWED = RETAILERS + ('media.superarbor.io','www.bing.com')
GRAIN = {
 'HD-LWD7575-003':'lyon-valley-msi-engineered-hardwood-hd-lwd7575-003-c3_1000_b101c01c-f27e-4c91-8eec-2fbfafdcd72c.jpg',
 'HD-LWD7575-004':'beverly-mill-msi-engineered-hardwood-hd-lwd7575-004-c3_1000_ca0189a2-d814-4339-b4f8-6428354f36f3.jpg',
}

def domain(url, domains=ALLOWED):
    try:
        p = urlsplit(url)
        if p.scheme!='https' or p.username is not None or p.password is not None or p.port not in (443,None): return None
        return next((d for d in domains if p.hostname == d or p.hostname.endswith('.'+d)),None)
    except (ValueError,AttributeError): return None

class RetailRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if domain(req.full_url)!=domain(newurl): raise ValueError('Redirect left source domain')
        return super().redirect_request(req,fp,code,msg,headers,newurl)

def retrieve(url, limit=4_000_000, ttl=86400):
    if not domain(url): raise ValueError('Source is not supported')
    CACHE.mkdir(parents=True,exist_ok=True)
    cache = CACHE / (sha256(url.encode()).hexdigest()+'.response')
    import time
    if cache.exists() and time.time()-cache.stat().st_mtime < ttl:
        return cache.read_bytes(), date.fromtimestamp(cache.stat().st_mtime).isoformat()
    with build_opener(RetailRedirect()).open(Request(url,headers={'User-Agent':'Mozilla/5.0 (compatible; DesignStudio/1.0)'}), timeout=5) as r:
        body=r.read(limit+1)
        if len(body)>limit: raise ValueError('Response too large')
    cache.write_bytes(body)
    return body,date.today().isoformat()

def lookup(url):
    retailer=domain(url, RETAILERS)
    if not retailer: raise ValueError('Use a supported retailer or manufacturer product page')
    body, checked=retrieve(url)
    page=body.decode('utf-8',errors='replace')
    doc=ProductHTML();doc.feed(page)
    product=next(products(doc.ld),{})
    data=extract(page,url)
    if not data['title'] or re.search(r'access denied|just a moment|page not found',data['title'],re.I): raise ValueError('The retailer did not return a product page')
    brand=product.get('brand',''); brand=brand.get('name','') if isinstance(brand,dict) else brand
    offer=product.get('offers',{}); offer=offer[0] if isinstance(offer,list) and offer else offer
    offer=offer if isinstance(offer,dict) else {}
    price=offer.get('price'); currency=offer.get('priceCurrency')
    if retailer=='subzero-wolf.com' and not price:
        found=re.search(r'MSRP\s*\$\s*([\d,]+)',html.unescape(' '.join(doc.text)))
        if found: price=found[1]; currency='USD'
    try: price=float(str(price).replace(',',''))
    except (ValueError,TypeError): price=None
    if not (price and price>0 and currency=='USD'): price=None
    image=data.pop('image'); name=data.pop('title')
    # Do not infer pack coverage or dimensions from category/search pages.
    if not product and not (retailer=='subzero-wolf.com' and '/products/' in page and price): raise ValueError('No verified product record was provided by this page')
    is_floor=bool(re.search(r'hardwood|flooring|plank',name,re.I)); unit=None if is_floor else 'ea'
    coverage=None
    if is_floor:
        found=re.search(r'(\d+(?:\.\d+)?)\s*(?:sq\.?\s*ft\.?|square feet)\s*/\s*(?:case|box)',name,re.I)
        if found: coverage=float(found[1])
    # Structured offer prices do not reliably identify floor case vs sq ft.
    return {**data,'name':name,'brand':brand if isinstance(brand,str) else '', 'retailer':retailer,'url':url,
            'price':price if unit else None,'currency':currency if unit else None,'unit':unit,'coverage':coverage,
            'images':[image] if image and image.startswith('https://') else [],'checked_at':checked,'kind':'reference'}

def retailer_search(query):
    body,checked=retrieve('https://superarbor.io/search/suggest.json?resources%5Btype%5D=product&resources%5Blimit%5D=4&q='+quote(query),ttl=21600)
    rows=json.loads(body)['resources']['results']['products']
    result=[]
    for p in rows:
        path=urlsplit(p.get('url','')).path
        if not re.fullmatch(r'/products/[a-z0-9-]+',path): continue
        label=p.get('title','')
        result.append({'kind':'reference','name':label,'brand':p.get('vendor',''),'retailer':'Super Arbor',
                       'url':'https://superarbor.io'+path,'checked_at':checked,'price':None,
                       'images':[p['image']] if domain(p.get('image'), ('media.superarbor.io',)) else []})
    return result

def search(query):
    if re.search(r'\b(?:hardwood|flooring|planks?|oak|walnut)\b',query,re.I):
        try:
            records=retailer_search(query)
            if records: return records
        except (OSError, ValueError, KeyError, TypeError): pass

    rss,_=retrieve('https://www.bing.com/search?format=rss&q='+quote(f'{query} product specs price'),ttl=21600)
    links=[]
    for item in ElementTree.fromstring(rss).findall('.//item/link'):
        u=item.text
        if u and domain(u, RETAILERS):
            path=urlsplit(u).path
            if not path or path=='/' or re.search(r'^/(?:c|b|search)/',path): continue
            if u not in links: links.append(u)
        if len(links)>=4: break
    def safe(u):
        try: return lookup(u)
        except Exception: return None
    with ThreadPoolExecutor(max_workers=4) as pool:
        return [r for r in pool.map(safe,links) if r]

class Handler(BaseHTTPRequestHandler):
    def emit(self,status,body,kind='application/json; charset=utf-8'):
        if isinstance(body,dict): body=json.dumps(body).encode()
        self.send_response(status);self.send_header('Content-Type',kind)
        origin=self.headers.get('Origin','')
        if origin=='https://juliannascruggs.github.io' or re.fullmatch(r'http://(?:127\.0\.0\.1|localhost)(?::\d+)?',origin):
            self.send_header('Access-Control-Allow-Origin',origin)
            self.send_header('Vary','Origin')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)

    def do_GET(self):
        if self.headers.get('Host','').split(':')[0] not in ('127.0.0.1','localhost'):
            return self.emit(403,{'error':'Local service only'})
        u=urlsplit(self.path); q=parse_qs(u.query)
        try:
            if u.path=='/health': return self.emit(200,{'ok':True})
            if u.path=='/search' and 0<len(query:=q.get('q',[''])[0].strip())<=180:
                return self.emit(200,{'products':search(query)})
            if u.path=='/product' and 0<len(url:=q.get('url',[''])[0])<=1500:
                return self.emit(200,{'product':lookup(url)})
            if u.path=='/photo' and (photo:=q.get('url',[''])[0]):
                host=urlsplit(photo).hostname
                if host not in ('content.abt.com','www.subzero-wolf.com','media.superarbor.io') or not re.search(r'\.(?:jpg|avif)$',urlsplit(photo).path,re.I):
                    return self.emit(400,{'error':'Unsupported product photo'})
                data,_=retrieve(photo,limit=2_000_000,ttl=30*86400)
                if not data.startswith(b'\xff\xd8\xff'): raise ValueError('Invalid product photo')
                return self.emit(200,data,'image/jpeg')
            if u.path=='/grain' and (file:=GRAIN.get(q.get('id',[''])[0])):
                data,_=retrieve('https://media.superarbor.io/files/'+file,ttl=60*86400)
                if not data.startswith(b'\xff\xd8\xff'): raise ValueError('Invalid product photo')
                return self.emit(200,data,'image/jpeg')
            return self.emit(400,{'error':'Unsupported request'})
        except (ValueError,OSError,ElementTree.ParseError) as e:
            print(type(e).__name__, file=sys.stderr)
            return self.emit(502,{'error':'The retailer or search provider did not supply usable data'})

def main():
    p=argparse.ArgumentParser();p.add_argument('--port',type=int,default=8767);args=p.parse_args()
    with ThreadingHTTPServer(('127.0.0.1',args.port),Handler) as server: server.serve_forever()

if __name__=='__main__': main()
