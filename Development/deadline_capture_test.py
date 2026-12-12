from copy import deepcopy
from io import BytesIO
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from deadline_capture import TARGET, capture, collect, extract, threshold_draft, verify

ARCHIVE=Path(__file__).resolve().parents[1]/"References/dec8-deadline-rehearsal.zip"


class DeadlineTest(unittest.TestCase):
    def setUp(self):
        with ZipFile(ARCHIVE) as z:
            self.files={name:z.read(name) for name in z.namelist()}

    def test_offline_readback_and_ties(self):
        with patch("requests.get",side_effect=AssertionError("Unexpected network call")):
            manifest=verify(ARCHIVE)
        video=manifest["sources"]["video"]["observation"]
        self.assertEqual(video["leaders"],[{"model":"Utopai X","creator":"Utopai Studios"}])
        from bs4 import BeautifulSoup
        soup=BeautifulSoup(self.files["leaderboard.html"],"html.parser")
        soup.select("table tbody tr")[1].select_one("td").string="1"
        tied=extract("video",str(soup).encode(),manifest["sourceDay"])
        self.assertEqual([leader["creator"] for leader in tied["leaders"]],["Utopai Studios","Alibaba"])
        for control in soup.select('button[role=radio][aria-checked=true]'):
            if control.get_text(strip=True)=="With Audio": control.string="No Audio"
        with self.assertRaisesRegex(ValueError,"filters"):
            extract("video",str(soup).encode(),manifest["sourceDay"])

    def test_integrity(self):
        manifest=json.loads(self.files["manifest.json"])
        for mode in ("body","observation","time","url"):
            files=self.files.copy(); m=deepcopy(manifest); receipt=m["sources"]["weights"]
            if mode=="body": files["weights.json"]+=b" "
            if mode=="observation": receipt["observation"]["openSharePercent"]="0"
            if mode=="time": receipt["receivedAt"]="2025-01-01T00:00:00Z"
            if mode=="url": receipt["url"]="https://example.invalid/"
            files["manifest.json"]=json.dumps(m)
            archive=BytesIO()
            with ZipFile(archive,"w") as z:
                for name,data in files.items(): z.writestr(name,data)
            with self.subTest(mode=mode), self.assertRaises(ValueError): verify(archive)

    def test_draft_requires_target_day_and_keeps_actual_retrieval(self):
        manifest=verify(ARCHIVE)
        with self.assertRaisesRegex(ValueError,"Dec 10"): threshold_draft(manifest)
        manifest["sourceDay"]=TARGET
        with self.assertRaisesRegex(ValueError,"pre-deadline"): threshold_draft(manifest)
        r=manifest["sources"]["weights"]
        r.update(timing="after deadline",receivedAt="2026-12-11T15:09:00+00:00")
        draft=threshold_draft(manifest)
        self.assertEqual(draft["observed"],r["receivedAt"])
        self.assertEqual(draft["source"],"Pending settlement review")
        self.assertEqual(json.loads(draft["value"])["responseSHA256"],r["sha256"])

    def test_partial_and_existing_file(self):
        import requests
        def offline(key_day,day):
            key,_=key_day
            if key=="video":
                with ZipFile(ARCHIVE) as z:
                    r=json.loads(z.read('manifest.json'))['sources'][key]
                    return key,r,z.read('leaderboard.html')
            with patch('requests.get',side_effect=requests.Timeout("test timeout")):
                return collect(key_day,day)
        with tempfile.TemporaryDirectory() as tmp, patch('deadline_capture.collect',side_effect=offline):
            target=Path(tmp)/'example.zip'
            m=capture(target,'2026-12-07')
            self.assertIn('error',m['sources']['weights'])
            self.assertIn('observation',m['sources']['video'])
            saved=target.read_bytes()
            with self.assertRaises(FileExistsError): capture(target,'2026-12-07')
            self.assertEqual(target.read_bytes(),saved)

if __name__=="__main__":
    unittest.main()
