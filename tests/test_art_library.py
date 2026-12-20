"""Offline regressions for matching, separate artwork and the revision boundary."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import hashlib
import json
import shutil
import sys
import unittest

from PIL import Image

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import art_library as art
from studio import DESIGNS, normalize, materials, stage, patch, publish, read_json, pick, hero_file
from render_and_inspect import browser_batch


def sample(key):
    return deepcopy(DESIGNS[key]['sample'])


class LibraryTests(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder=Path(tmp.name).resolve()

    def test_pools_and_identity(self):
        slots=set(DESIGNS)-{'internal'}|{'press','team','steel','blue','sun','bridge','lecture'}
        self.assertEqual(slots,set(art.POOLS))
        self.assertEqual(363,sum(map(len,art.POOLS.values())))
        for role in slots:
            if role=='lecture':
                original=DESIGNS['faculty']['lecture_art']
            else:
                spec=sample(role) if role in DESIGNS else dict(sample('internal'),edition=role)
                b=normalize(spec)
                original=pick(b)['art']
                self.assertEqual(original,materials(self.folder,b)[0]['art'])
            keys=art.POOLS[role]
            self.assertTrue(5<=len(keys)<=10)
            digests=set()
            for k in keys+[art.key_of(original)]:
                file=hero_file(dict(art=art.resolve(k))).resolve(strict=True)
                self.assertTrue(file.is_relative_to(ROOT/'assets'))
                digests.add(hashlib.sha256(file.read_bytes()).digest())
            self.assertEqual(len(keys)+1,len(digests),role)
            self.assertFalse(art.ranked(role,'3:4',used=keys))
        self.assertEqual({v['file'] for v in art.PLATES.values()},
                         {p.name for p in (ROOT/'assets/plates').glob('*') if p.suffix in ('.svg','.png')})

    def test_retrieval(self):
        for query,key in [('团队讨论 不要建筑','sc02_07'), ('跨海大桥','sc01_04'),
                          ('同事讨论的照片','sc02_07'), ('伙伴','sc02_07')]:
            row=art.ranked('press','3:4',query)[0]
            self.assertEqual(row['id'],key)
            self.assertEqual(row['match'],'related' if query=='伙伴' else 'direct')
        self.assertEqual(art.ranked('lecture','3:4','落地窗 阶梯教室')[0]['id'],'sc05_13')
        self.assertEqual(art.ranked('press','3:4','蓝色科技')[0]['id'],'sc06_04')
        self.assertNotIn('sc02_07',[r['id'] for r in art.ranked('press','3:4','不要团队')])
        for q in ['潜水艇','海豚的照片','真实工厂产线','背景图']:
            self.assertTrue(all(r['match']=='fallback' for r in art.ranked('press','3:4',q)))
        with self.assertRaisesRegex(ValueError,'BAD_ART_QUERY'):art.ranked('press','3:4','../')
        for key in ['../test','volley',123,'sc01_01']:
            with self.assertRaisesRegex(ValueError,'INVALID_ART_ID'):
                materials(self.folder,normalize(dict(sample('internal'),art_id=key)))

    def test_indoor_venue_and_first_published_art(self):
        b=normalize(dict(sample('day'),place='南区篮球馆'))
        self.assertEqual(art.first_art(b)['art_id'],'court')
        row=dict(b,place='',rows=[['6月16日 18:30','决赛','南区篮球馆']])
        self.assertEqual(art.first_art(row)['art_id'],'court')
        with self.assertRaisesRegex(ValueError,'DUPLICATE_GAME_DATE'):
            normalize(dict(row,date='6月16日'))
        for extra in [dict(cover_image='a.jpg'),dict(art_id='eclipse'),dict(place='室外球场'),dict(mode='dynamic')]:
            spec=dict(b,**extra)
            self.assertEqual(art.first_art(spec),spec)
        with browser_batch() as browser:
            r=stage(self.folder,b,browser=browser)
            publish(self.folder,r['record'])
            choices=art.options(self.folder,1,preview=True,browser=browser)
            self.assertEqual(choices['original'],'court')
            self.assertEqual(len(choices['choices']),4)
            r=art.swap(self.folder,1,chosen=choices['choices'][1]['id'],browser=browser)
            publish(self.folder,r['record'])
            restored=art.swap(self.folder,2,original=True,browser=browser)
            self.assertEqual(restored['art_id'],'court')

    def test_protected(self):
        for extra in [dict(cover_image='x.jpg'),dict(mode='dynamic')]:
            b=dict(sample('day'),**extra)
            (self.folder/'brief.json').write_text(json.dumps(b))
            with self.assertRaisesRegex(ValueError,'PROTECTED_COVER'):art.options(self.folder)
            with self.assertRaisesRegex(ValueError,'ART_SOURCE_CONFLICT'):normalize(dict(b,art_id='eclipse'))
        for key,field in [('rewards','prizes'),('faculty','speakers')]:
            b=sample(key)
            b[field][0]['image']='prize.jpg'
            (self.folder/'brief.json').write_text(json.dumps(b))
            with self.assertRaisesRegex(ValueError,'ATTACHMENT_ONLY'):art.options(self.folder)

    def test_revisions(self):
        d=self.folder
        spec=dict(sample('internal'),edition='blue',qr='https://example.org/hello',phone='000 0000 0000')
        source=dict(required_text=[spec['title'],spec['date']])
        with browser_batch() as browser:
            r=stage(d,spec,source=source,browser=browser)
            first=publish(d,r['record'])
            old=r['layout']
            (d/'brief.json').write_text('{}')
            (d/'facts.json').write_text('{}')
            self.assertTrue(art.options(d,1,'水下潜艇')['fallback'])
            with self.assertRaisesRegex(ValueError,'NO_ART_MATCH'):art.swap(d,1,'水下潜艇')
            with self.assertRaisesRegex(ValueError,'LOCKED_DESIGN'):patch(d,dict(art_id='sc02_07'),1)
            with self.assertRaisesRegex(ValueError,'REFRESH_SOURCE_FACTS'):patch(d,dict(date='17日'),1,source)
            options=art.options(d,1,'跨海大桥',preview=True,browser=browser)
            self.assertTrue((d/options['sheet']).stat().st_size>1000)
            self.assertEqual(len(list(d.glob('candidate_v*.json'))),1)
            self.assertFalse(list(d.glob('proof_*')))
            self.assertEqual(read_json(d/'delivery.json'),first)
            r=art.swap(d,1,chosen=options['choices'][0]['id'],browser=browser)
            self.assertEqual(r['art_id'],'sc01_04')
            for field in ('facts','source','attachments','inset_sha256'):
                self.assertEqual(old[field],r['layout'][field])
            self.assertNotEqual(old['image_sha256'],r['layout']['image_sha256'])
            self.assertEqual(read_json(d/'delivery.json'),first)
            publish(d,r['record'])
            with self.assertRaisesRegex(ValueError,'STALE_REVISION'):art.swap(d,1)
            with self.assertRaisesRegex(ValueError,'SAME_ART'):art.swap(d,2,chosen='sc01_04')
            changed=patch(d,dict(phone='000 0000 0001'),2,source,browser)
            self.assertEqual(changed['art_id'],'sc01_04')
            publish(d,changed['record'])
            restored=art.swap(d,3,original=True,browser=browser)
            self.assertEqual(old['image_sha256'],restored['layout']['image_sha256'])
            self.assertEqual(restored['layout']['brief']['phone'],'000 0000 0001')
            publish(d,restored['record'])
            self.assertNotIn('sc01_04',[r['id'] for r in art.options(d,4)['choices']])
            self.assertTrue(all((d/f['path']).is_file() for f in first['exports']))

    def test_lecture_and_changed_photo(self):
        photo=self.folder/'person.jpg'
        shutil.copyfile(ROOT/'tests/eval_v2/fixtures/lecturer_square_office.jpg',photo)
        spec=dict(sample('faculty'),title='表达的力量',speakers=[dict(name='许宁',image=photo.name)])
        with browser_batch() as browser:
            r=stage(self.folder,spec,browser=browser)
            publish(self.folder,r['record'])
            s=art.swap(self.folder,1,'阶梯教室',browser=browser)
            self.assertEqual(r['layout']['attachments'],s['layout']['attachments'])
            self.assertEqual(s['art_id'],'sc05_13')
            Image.new('RGB',(400,400)).save(photo)
            with self.assertRaisesRegex(ValueError,'ATTACHMENT_CHANGED'):publish(self.folder,s['record'])
            with self.assertRaisesRegex(ValueError,'ATTACHMENT_CHANGED'):art.options(self.folder,1)


if __name__=='__main__':unittest.main()
