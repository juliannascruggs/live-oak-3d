"""Render a plan PDF and OCR it (macOS Vision, fallback rapidocr). Cached by file sha1.
Returns [{text, x0,y0,x1,y1}] in PDF-pixel coords (y down) at 300 dpi, plus page size."""
import hashlib, json, sys
from pathlib import Path
CACHE = Path(__file__).resolve().parent / 'cache'
DPI = 300

def _render(pdf, png):
    import pymupdf
    d = pymupdf.open(pdf); d[0].get_pixmap(dpi=DPI).save(png); return d[0].rect

def _vision(png):
    import Quartz, Vision
    from Foundation import NSURL
    url = NSURL.fileURLWithPath_(str(png))
    src = Quartz.CGImageSourceCreateWithURL(url, None)
    img = Quartz.CGImageSourceCreateImageAtIndex(src, 0, None)
    W, H = Quartz.CGImageGetWidth(img), Quartz.CGImageGetHeight(img)
    req = Vision.VNRecognizeTextRequest.alloc().init()
    req.setRecognitionLevel_(0); req.setUsesLanguageCorrection_(False)
    h = Vision.VNImageRequestHandler.alloc().initWithCGImage_options_(img, None)
    h.performRequests_error_([req], None)
    out = []
    for r in req.results():
        c = r.topCandidates_(1)[0]; b = r.boundingBox()
        out.append(dict(text=str(c.string()), conf=float(c.confidence()),
                        x0=b.origin.x*W, x1=(b.origin.x+b.size.width)*W,
                        y0=(1-b.origin.y-b.size.height)*H, y1=(1-b.origin.y)*H))
    return out, W, H

def _rapid(png):
    from rapidocr_onnxruntime import RapidOCR
    from PIL import Image
    W, H = Image.open(png).size
    res, _ = RapidOCR()(str(png)); out = []
    for box, t, c in res or []:
        xs = [p[0] for p in box]; ys = [p[1] for p in box]
        out.append(dict(text=t, conf=float(c), x0=min(xs), x1=max(xs), y0=min(ys), y1=max(ys)))
    return out, W, H

def ocr_pdf(pdf):
    pdf = Path(pdf); sha = hashlib.sha1(pdf.read_bytes()).hexdigest()
    cf = CACHE / f'{sha}.ocr.json'
    if cf.exists(): return json.loads(cf.read_text())
    png = CACHE / f'{sha}.300.png'; _render(str(pdf), str(png))
    try: items, W, H = _vision(png); eng = 'vision'
    except Exception as e:
        print('vision failed', e, file=sys.stderr); items, W, H = _rapid(png); eng = 'rapidocr'
    d = dict(sha1=sha, engine=eng, W=W, H=H, items=items)
    cf.write_text(json.dumps(d)); return d

if __name__ == '__main__':
    d = ocr_pdf(sys.argv[1]); print(d['engine'], d['W'], d['H'], len(d['items']))
    for i in d['items']: print(round(i['x0']), round(i['y0']), round(i['x1']), round(i['y1']), repr(i['text']), round(i['conf'], 2))
