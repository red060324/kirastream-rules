from pathlib import Path
from tempfile import TemporaryDirectory
import shutil
import unittest
from rules import build, check, encode, prepare, read, remove_rules, semantic


class CandidateTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)/'root'
        self.root.mkdir()
        (self.root/'scripts').mkdir()
        self.up = self.root.parent/'up'
        self.up.mkdir()
        (self.root/'LICENSE.upstream').write_text('license')
        (self.up/'LICENSE').write_text('license')
        self.rule = dict(name='A',version='1.0',baseURL='https://example.org',
                         searchList='li',searchResult='a',chapterResult='a',searchURL='search')
        self.track = dict(name='A',version='1.0',accepted=semantic(self.rule),
                          local=semantic(self.rule),upstream='a'*40,lastUpdate=1)
        (self.root/'A.json').write_bytes(encode(self.rule))
        (self.root/'scripts/tracked.json').write_bytes(encode([self.track]))
        (self.root/'index.json').write_bytes(build(self.root,[self.track],{}))
        self.base = self.root.parent/'base'
        shutil.copytree(self.root,self.base)

    def sync(self, rules, extra=None):
        (self.up/'index.json').write_bytes(encode(rules))
        for row in rules:
            (self.up/(row['name']+'.json')).write_bytes(encode(row))
        return prepare(self.root,self.up,'b'*40,2,extra or ["A"])

    def test_repeat(self):
        newer = dict(self.rule,version='1.10')
        self.assertEqual(self.sync([newer]),['A'])
        expected = (self.root/'index.json').read_bytes()
        self.assertEqual(self.sync([dict(reversed(list(newer.items())))]),[])
        self.assertEqual((self.root/'index.json').read_bytes(),expected)
        check(self.root)
        with self.assertRaises(ValueError):
            check(self.root,self.base)

    def test_conflicts(self):
        for rules in [[],[self.rule,self.rule],[dict(self.rule,version='0.1')],
                      [dict(self.rule,searchURL='new')],[dict(self.rule,version='2',chapterResult='')],
                      [dict(self.rule,version='2',searchMode='unknown')]]:
            with self.assertRaises(ValueError):
                self.sync(rules)
            self.assertEqual(read(self.root/'A.json'),self.rule)
        (self.up/'LICENSE').write_text('changed')
        with self.assertRaises(ValueError):
            self.sync([self.rule])

    def test_expansion_requires_evidence(self):
        rows=[self.rule]+[dict(self.rule,name=x,baseURL='https://'+x+'.example.org') for x in 'BC']
        self.assertEqual(self.sync(rows,['B','C']), ['B','C'])
        self.assertEqual([v['name'] for v in read(self.root/'index.json')],list('ABC'))
        with self.assertRaises(ValueError):
            check(self.root,self.base)
        (self.root/'evidence').mkdir()
        for rule in rows[1:]:
            proof = {k:'fixture' for k in 'date region client authorization search empty episode route firstFrame'.split()}
            proof.update(digest=semantic(rule),upstream='b'*40)
            (self.root/'evidence'/(rule['name']+'.json')).write_bytes(encode(proof))
        check(self.root,self.base)

    def test_only_explicit_files_change(self):
        extra = dict(self.rule, name="B", baseURL="https://b.example.org")
        self.assertEqual(self.sync([dict(self.rule,version="2"),extra],["B"]),["B"])
        self.assertEqual(read(self.root/"A.json"),self.rule)
        with self.assertRaises(ValueError):
            prepare(self.root,self.up,"b"*40,2,[])
        with self.assertRaises(ValueError):
            check(self.root,self.base)

    def test_challenge_flag_does_not_determine_validity(self):
        for enabled, name in [(True,"B"), (False,"C")]:
            challenge = dict(enabled=enabled,captchaScript="opaque data")
            new = dict(self.rule,name=name,antiCrawlerConfig=challenge)
            self.assertEqual(self.sync([self.rule,new],[name]),[name])
            self.assertEqual(read(self.root/(name+".json")),new)
        invalid = dict(self.rule,name="D",chapterResult="",antiCrawlerConfig=dict(enabled=True))
        with self.assertRaises(ValueError):
            self.sync([self.rule,invalid],["D"])
        self.assertFalse((self.root/"D.json").exists())

    def test_review_is_bound_to_the_submitted_file(self):
        newer = dict(self.rule, version="2")
        self.sync([newer])
        (self.root/"evidence").mkdir()
        (self.root/"evidence/A.json").write_bytes(encode(dict(digest=semantic(self.rule),upstream="a"*40)))
        with self.assertRaisesRegex(ValueError,"obsolete evidence"):
            check(self.root,self.base)

    def test_duplicate_site_or_incomplete_evidence_stays_out(self):
        duplicate = dict(self.rule, name="B", baseURL=self.rule["baseURL"] + "/")
        candidate = dict(self.rule, name="C", baseURL="https://c.example.org")
        self.sync([self.rule, duplicate, candidate], ["B", "C"])
        with self.assertRaisesRegex(ValueError, "duplicate site"):
            check(self.root, self.base)
        self.assertEqual(len(read(self.base/"index.json")), 1)

    def test_each_required_observation_is_bound_to_the_change(self):
        newer = dict(self.rule, version="2")
        self.sync([newer])
        (self.root/"evidence").mkdir()
        proof = {k: "fixture" for k in "date region client authorization search empty episode route firstFrame".split()}
        proof.update(digest=semantic(newer), upstream="b"*40)
        for field in ("authorization", "search", "empty", "firstFrame"):
            (self.root/"evidence/A.json").write_bytes(encode({**proof, field:""}))
            with self.assertRaisesRegex(ValueError, "missing " + field):
                check(self.root,self.base)
            self.assertEqual(read(self.base/"A.json"), self.rule)

    def test_removal_requires_evidence_and_preserves_order(self):
        self.assertEqual(remove_rules(self.root, ["A"]), ["A"])
        self.assertFalse((self.root/"A.json").exists())
        check(self.root)
        with self.assertRaises(ValueError):
            check(self.root, self.base)
        (self.root/"evidence").mkdir()
        (self.root/"evidence/A.json").write_bytes(encode(dict(
            action="remove",
            digest=semantic(self.rule),
            date="2026-12-22",
            region="CN",
            client="probe",
            authorization="maintainer approved",
            reason="connection reset",
        )))
        check(self.root, self.base)
