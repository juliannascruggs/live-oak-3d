import pymupdf

from native_label_ink import false_label_pairs


def test_underline_must_match_native_text_and_not_have_an_independent_face():
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((100,100), 'BATH', fontsize=6)
    label = page.get_text('dict')['blocks'][0]['lines'][0]
    x0, _, x1, _ = label['bbox']
    page.draw_rect(pymupdf.Rect(x0,100.2,x1,100.4), color=None, fill=(0,0,0))
    page.draw_line((x0,94),(x1,94),width=.5)
    w = dict(id='paired',src='pdf:p1:pairs',a=[x0/9,-97.2/9],b=[x1/9,-97.2/9],t=6.4/9)
    assert false_label_pairs(page,[w],9,(0,0),set()) == {'paired'}
    page.draw_line((x0,100.4),(x1,100.4),width=.7)
    assert false_label_pairs(page,[w],9,(0,0),set()) == set()
