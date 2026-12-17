import json
import unittest
from io import BytesIO
from PIL import Image, ImageDraw
from photo_view import Jobs, parse_image, finish, Limit, LIMIT, PROMPT


def source(shift=0):
    im = Image.new('RGB', (600, 400), '#eee')
    d = ImageDraw.Draw(im)
    d.polygon([(100+shift,315),(100+shift,180),(270+shift,85),(420+shift,180),(420+shift,315)], fill='#888')
    d.rectangle((140+shift,220,190+shift,275),fill='#222')
    d.rectangle((262+shift,220,320+shift,315),fill='#222')
    f = BytesIO(); im.save(f,'PNG'); return f.getvalue()


class PhotoTest(unittest.TestCase):
    def test_neighbor_finish_does_not_authorize_a_redesign(self):
        self.assertIn('mapped neighbor masses', PROMPT)
        self.assertIn('softly out of focus', PROMPT)
        self.assertIn('do not alter the proposed house', PROMPT.lower())
        self.assertIn('No new buildings', PROMPT)

    def test_invalid_uploads(self):
        for data in [b'broken', b'x'*(LIMIT+1)]:
            with self.assertRaises(ValueError): parse_image(data)

    def test_provider_panorama_is_accepted_without_relaxing_upload_limits(self):
        for size in [(2170, 725), (725, 2170), (3072, 1024)]:
            with self.subTest(size=size):
                raw = BytesIO()
                Image.new('RGB', size).save(raw, 'PNG')
                data = raw.getvalue()
                self.assertEqual(parse_image(data, ('PNG','JPEG','WEBP')).size, size)
                with self.assertRaisesRegex(ValueError, 'dimensions'):
                    parse_image(data)
        for size in [(4097, 725), (3072, 3072)]:
            raw = BytesIO()
            Image.new('RGB', size).save(raw, 'PNG')
            with self.assertRaisesRegex(ValueError, 'dimensions'):
                parse_image(raw.getvalue(), ('PNG','JPEG','WEBP'))

    def test_aligned_does_not_retry(self):
        calls = []
        def edit(im, deadline, retry):
            calls.append(retry); return parse_image(source())
        _, score, warning = finish(parse_image(source()), edit)
        self.assertGreaterEqual(score, .8)
        self.assertFalse(warning)
        self.assertEqual(calls, [False])

    def test_drift_retries_once_and_warns(self):
        calls = []
        def edit(im, deadline, retry):
            calls.append(retry); return parse_image(source(65))
        _, score, warning = finish(parse_image(source()), edit)
        self.assertLess(score, .8)
        self.assertTrue(warning)
        self.assertEqual(calls, [False, True])

    def test_cache_and_budget(self):
        def edit(im, deadline, retry): return im
        jobs = Jobs(edit)
        first = jobs.submit(source(), 'a')
        jobs.pool.shutdown(wait=True)
        self.assertEqual(jobs.read(first)[0], 'ready')
        self.assertEqual(jobs.submit(source(), 'b'), first)
        for _ in range(5): jobs.admit('a')
        with self.assertRaises(Limit): jobs.admit('a')

    def test_upstream_error_not_returned(self):
        def edit(*args): raise TimeoutError('private credential detail')
        jobs = Jobs(edit)
        job = jobs.submit(source(), 'a')
        jobs.pool.shutdown(wait=True)
        self.assertEqual(jobs.read(job), ('failed', None))
