import tempfile,unittest
from pathlib import Path
from tell_ace_inbox import Inbox

class TellAce(unittest.TestCase):
 def test_duplicate_not_forwarded_twice(self):
  with tempfile.TemporaryDirectory() as d:
   notices=[]; box=Inbox(Path(d)/'requests.jsonl',lambda row: notices.append(row) or 2449)
   msg={'id':'98ac5aaf-7675-4599-a496-de08b4bdd920','text':'Delivery check','selected':'Kitchen island','scene':'900-w-live-oak-st'}
   self.assertEqual(box.receive(msg,'127.0.0.1'),2449)
   self.assertEqual(box.receive(msg,'127.0.0.1'),2449)
   self.assertEqual(len(notices),1);self.assertEqual(len(box.path.read_text().splitlines()),1)
