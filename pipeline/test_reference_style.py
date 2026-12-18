import unittest
from reference_style import parse_read, read_style, validate_public_addresses, photo_style
from test_photo_view import source
import base64

VALID = dict(cladding='limestone', roof='metal', frames='black', trim='cedar', palette=[{'name':'Sand','hex':'#cab396'},{'name':'Ink','hex':'#252525'},{'name':'Cream','hex':'#faf8ed'}], roofCharacter='low shed', landscape='native grasses', mood='warm-minimal')

class ReferenceTest(unittest.TestCase):
    def test_valid_read_and_malformed_output(self):
        self.assertEqual(parse_read(VALID),VALID)
        for changes in [{'frames':'unknown'}, {'palette':[]}, {'mood':'<script>'}, {'other':3}]:
            with self.assertRaises(ValueError): parse_read({**VALID, **changes})

    def test_private_and_mixed_dns_refused(self):
        for addresses in [['127.0.0.1'], ['169.254.169.254'], ['8.8.8.8','::1']]:
            with self.assertRaises(ValueError): validate_public_addresses(addresses)
        self.assertEqual(validate_public_addresses(['8.8.8.8']),['8.8.8.8'])

    def test_clean_pixels_and_no_raw_retention(self):
        def vision(images):
            self.assertEqual(len(images),2)
            self.assertTrue(all(i.startswith('data:image/jpeg;base64,') for i in images))
            return VALID
        image=base64.b64encode(source()).decode()
        self.assertEqual(read_style([{'image':image},{'image':image}],vision),VALID)
        with self.assertRaises(ValueError): read_style([{'image':'bad'}],vision)
        with self.assertRaises(ValueError): read_style([{'image':image}]*4,vision)

    def test_native_phone_heif_is_sanitized_to_jpeg(self):
        from io import BytesIO
        from PIL import Image
        from pillow_heif import from_pillow
        from reference_style import clean_image
        original=Image.new('RGB',(1600,1200),'#ccbbaa')
        heif=BytesIO()
        from_pillow(original).save(heif,quality=80)
        result=clean_image(heif.getvalue())
        self.assertTrue(result.startswith('data:image/jpeg;base64,'))
        with Image.open(BytesIO(base64.b64decode(result.split(',')[1]))) as decoded:
            self.assertEqual(decoded.size,(1024,768))
            self.assertEqual(decoded.format,'JPEG')

    def test_photo_hints_are_allowlisted(self):
        self.assertIn('cedar',photo_style('stack~limestone~metal~black~cedar~cab396~252525~faf8ed~warm-minimal~low shed~native grasses'))
        with self.assertRaises(ValueError): photo_style('stack~fetch this')
