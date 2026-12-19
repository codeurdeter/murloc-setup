"""Offline unit tests for the router; no provider calls."""
import tempfile, unittest, subprocess
from unittest.mock import patch
from pathlib import Path
import ai_router as a

class RouterTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.data=Path(self.temp.name)
        self.patches=[patch.object(a,"DATA",self.data),patch.object(a,"DB",self.data/"test.sqlite3"),patch.object(a,"executable",side_effect=lambda n:n+".exe")]
        for p in self.patches:p.start()
    def tearDown(self):
        for p in reversed(self.patches):p.stop()
        self.temp.cleanup()
    def test_submit_cancel_continue(self):
        r=a.submit("test",agent="codex",mode="manual")
        self.assertEqual(r["state"],"queued")
        self.assertEqual(a.stop(r["id"])["state"],"cancelled")
        child=a.follow(r["id"],"again",agent="codex")
        self.assertEqual(child["parent"],r["id"])
    def test_quota_routing(self):
        self.assertEqual(a.choose("question",False),"codex")
        a.meta("agy_usage",{"time":a.time.time(),"groups":[{"name":"Gemini Models","buckets":[{"remaining_fraction":.5}]}]})
        self.assertEqual(a.choose("question",False),"agy")
        self.assertEqual(a.choose("build",True),"codex")
        self.assertEqual(a.agy_model(),"gemini-4-carbon-medium")
        a.meta("agy_usage",{"time":a.time.time(),"groups":[{"name":"Gemini Models","buckets":[{"remaining_fraction":0}]}]})
        self.assertIsNone(a.agy_model())
    def test_invalid_inputs(self):
        for kw in ({"prompt":""},{"prompt":"x","mode":"manual"},{"prompt":"x","writes":True},{"prompt":"x","agent":"unknown"}):
            with self.assertRaises(ValueError):a.submit(**kw)
        with self.assertRaises(ValueError):a.row("../bad")
    def test_dashboard_escape(self):
        r=a.submit("test",agent="codex")
        a.update(r["id"],result="<script>alert(1)</script>")
        self.assertIn("&lt;script&gt;",a.dashboard())
        self.assertNotIn("<script>",a.dashboard())
    def test_worktree(self):
        root=self.data/"repo";root.mkdir()
        def git(*args):
            subprocess.run(["git","-C",str(root),*args],check=True,capture_output=True)
        git("init");git("config","user.email","test@example.invalid");git("config","user.name","Router test")
        (root/"a.txt").write_text("committed")
        git("add","a.txt");git("commit","-m","test")
        (root/"a.txt").write_text("uncommitted")
        w=Path(a.workspace_for({"id":"test","workspace":"","writes":1,"project":str(root)}))
        self.assertEqual((w/"a.txt").read_text(),"committed")
        (w/"a.txt").write_text("agent")
        self.assertEqual((root/"a.txt").read_text(),"uncommitted")
        git("worktree","remove","--force",str(w))

if __name__=="__main__":unittest.main()
