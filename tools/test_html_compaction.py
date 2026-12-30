"""Fast regression checks for optional tags and the actual browser search contract."""
from pathlib import Path
import json
import re
import subprocess
import unittest
from html_compaction import compact_optional_tags, compact_search_terms

ROOT=Path(__file__).resolve().parents[1]

class CompactionTests(unittest.TestCase):
    def test_unambiguous_ampersands(self):
        for source, expected in (
            ('<title>Food &amp; water</title>', '<title>Food & water</title>'),
            ('<a title="A &amp; B">C &amp; D</a>', '<a title="A & B">C & D</a>'),
            ('<p>&amp;copy; &amp;#65; &amp;amp; &amp;X &amp;</p>', None),
            ('<a href="?a=2&amp;b=3">link</a>', '<a href="?a=2&b=3">link</a>'),
            ('<a href="?a=2&amp;copy=3">link</a>', None),
            ("<a title=O&#x27;Brien>O&#x27;Brien</a>", "<a title=O&#x27;Brien>O'Brien</a>"),
            ("<!doctype html>\n<html lang=en>", "<!doctype html><html lang=en>"),
            ('<script>x="a &amp; b"</script><!-- &amp; -->', None),
            ("<li>9 am at Agency&#x27;s deadline</li>", None),
            ('<title-x><script>var x="A &amp; B";</script></title-x>', None),
            ("<a title='x&#x27; <script>dummy</script>'>text</a>", None),
            ('<textarea>a &amp; b</textarea><noscript>a &amp; b</noscript>', None),
            ('<svg><title>A &amp; B</title></svg>', None),
        ):
            with self.subTest(source=source):
                result = compact_optional_tags(source)
                self.assertEqual(result, expected or source)
                self.assertEqual(compact_optional_tags(result), result)

    def test_optional_boundaries(self):
        cases=[
            ('<select><option>a</option><option>b</option></select>', '<select><option>a<option>b</select>'),
            ('<select><optgroup label=x><option>a</option></optgroup><optgroup label=y><option>b</option></optgroup></select>', '<select><optgroup label=x><option>a</optgroup><optgroup label=y><option>b</optgroup></select>'),
            ('<table><thead><tr><th>a</th><th>b</th></tr></thead><tbody><tr><td>c</td><td>d</td></tr></tbody></table>', '<table><thead><tr><th>a<th>b<tbody><tr><td>c<td>d</table>'),
            ('<head><meta charset=utf-8></head><body>x</body></html>', '<meta charset=utf-8><body>x'),
            ('<section><p>x</p></section>', '<section><p>x</section>'),
            ('<p>x</p><aside>y</aside>', '<p>x<aside>y</aside>'),
            ('<details><summary>x</summary><p>y</p></details>', '<details><summary>x</summary><p>y</details>'),
        ]
        for source,expected in cases:
            with self.subTest(source=source):
                self.assertEqual(compact_optional_tags(source),expected)
                self.assertEqual(compact_optional_tags(expected),expected)

    def test_required_boundaries_and_protected_content(self):
        unchanged=[
            '<select><option>a</option> <option>b</option></select>',
            '<table><tr><td>a</td><!--gap--><td>b</td></tr></table>',
            '<head> <meta charset=utf-8></head>\n<body>x</body></html>\n',
            '<head id=kept><meta charset=utf-8></head>\n<body>x',
            '<p>x</p><a href=x>y</a>',
            '<a><p>x</p></a><x-panel><p>y</p></x-panel>',
            '<script>const x="</style></option><option>x</option>";</script>',
            '<script>"</option><option>x</option>"',
            '<style>x{content:"</option><option>x</option>"}</style>',
            '<textarea></option><option>x</option></textarea>',
            '<title></option><option>x</option></title>',
            '<noscript><p>x</p></noscript>',
            '<!--</option><option>x</option>-->',
            '<!--</option><option>x</option>',
            '<plaintext></option><option>x</option>',
            '<svg><option>x</option><option>y</option></svg>',
            '<math><option>x</option><option>y</option></math>',
            '<?question </option><option>x</option> ?>',
            '<!unknown </option><option>x</option> >',
        ]
        for source in unchanged:
            with self.subTest(source=source):
                # Other optional table endings may still compact around comments.
                if source.startswith('<table>'):
                    result=compact_optional_tags(source)
                    self.assertIn('<td>a</td><!--gap--><td>b',result)
                elif source.startswith('<select>'):
                    self.assertEqual(compact_optional_tags(source),'<select><option>a</option> <option>b</select>')
                else:self.assertEqual(compact_optional_tags(source),source)
        source='<body>x</body></html><!--tail-->'
        self.assertEqual(compact_optional_tags(source),source)

    def test_search_index_and_actual_app_contract(self):
        samples=['the other weather the','a aa a aaa 1 12 123','foo,foo!foo:foobar','ABC abc A/B','x-y x_y x.y','001 01 1 0012',"Café Café cafe\u0301 cafe\u0301",'Σ σ ς Σ','İstanbul İstanbul','Ａ Ａ 𝐀 𝐀','a\u00a0b a\u00a0b','&quot; &quot; a/b a/b',"d'été d'été",'', 'a\tb\na\r\nb\f\va']
        self.assertEqual(compact_search_terms('the other weather the'),'other weather')
        self.assertEqual(compact_search_terms('Café Café cafe\u0301 cafe\u0301'),'Café cafe\u0301')
        values=[]
        for value in samples:
            after=compact_search_terms(value)
            self.assertEqual(compact_search_terms(after),after)
            values.append({'before':value,'after':after})
        js=r"""
const fs=require('node:fs'),assert=require('node:assert/strict');
const p=JSON.parse(fs.readFileSync(0,'utf8')),source=fs.readFileSync(p.appPath,'utf8');
const foldLine=source.match(/^  const fold = .*;$/m)?.[0],wordsLine=source.match(/^  const words = .*;$/m)?.[0];
assert(foldLine&&wordsLine,'Search folding contract changed');
assert(source.includes("fold(card.textContent+' '+card.dataset.search)"));
assert(source.includes('terms.every(term=>searchText.get(card).includes(term))'));
assert(source.includes('terms.every(term=>fold(entry.dataset.search).includes(term))'));
const {fold,words}=new Function(foldLine+'\n'+wordsLine+'\nreturn {fold,words};')();
const runs=v=>[...new Set(fold(v).match(/[\p{L}\p{N}]+/gu)||[])];
for(const x of p.values){
  const before=fold(x.before),after=fold(x.after);
  assert(runs(x.before).every(term=>after.includes(term)));
  assert(runs(x.after).every(term=>before.includes(term)));
  for(const q of [x.before,x.after,'no-match-987654321',"Café d'été",'Σ σ ς K Kelvin Ａ 𝐀','water water','a/b','İstanbul']){
    const terms=words(q);assert.equal(terms.every(t=>before.includes(t)),terms.every(t=>after.includes(t)));
  }
}
"""
        subprocess.run(['node','-e',js],input=json.dumps({'appPath':str(ROOT/'assets/participation.js'),'values':values},ensure_ascii=False),text=True,encoding='utf-8',capture_output=True,check=True)
        consumers=[]
        for p in [ROOT/'styles.css',*(ROOT/'assets').glob('*.css'),*(ROOT/'assets').glob('*.js')]:
            for line in p.read_text(encoding='utf-8').splitlines():
                if 'data-search' in line or 'dataset.search' in line:consumers.append((p.name,line))
        self.assertEqual(len(consumers),2)
        self.assertTrue(all(name=='participation.js' for name,line in consumers))
        self.assertTrue(any('fold(entry.dataset.search).includes(term)' in line for name,line in consumers))
        self.assertTrue(any("fold(card.textContent+' '+card.dataset.search)" in line for name,line in consumers))

if __name__=='__main__':unittest.main()
