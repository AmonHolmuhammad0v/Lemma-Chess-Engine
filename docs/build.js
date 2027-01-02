// Lemma, шахматный движок. Copyright (C) 2026 deserve
// SPDX-License-Identifier: GPL-3.0-or-later
// Свободная программа БЕЗ КАКИХ-ЛИБО ГАРАНТИЙ. Условия - в файле LICENSE.
// Сборка PDF:  npm i katex playwright && node docs/build.js [lemma-math | lemma-paper | lemma-article | lemma-article-en]
const fs = require('fs'), path = require('path');
const katex = require('katex'), { chromium } = require('playwright');
const kdir = path.dirname(require.resolve('katex/dist/katex.min.css'));
const name = process.argv[2] || 'lemma-math';
let src = fs.readFileSync(path.join(__dirname, name + '.src.html'), 'utf8');
if (name === 'lemma-paper' || name.startsWith('lemma-article')) {  // рисунки и таблица турнира считаются из data/
  const read = f => JSON.parse(fs.readFileSync(path.join(__dirname, f), 'utf8'));
  const figs = JSON.parse(require('child_process').execFileSync('python3', [path.join(__dirname, 'figures.py'), name.endsWith('-en') ? 'en' : 'ru'], { maxBuffer: 1e8 }));
  Object.assign(figs, read('paper.tournament.json'));
  for (let i = 0; i < 2; i++) src = src.replace(/\{\{(\w+)\}\}/g, (m, k) => figs[k] ?? m);
}
const tex = (s, displayMode) => katex.renderToString(s, { displayMode, strict: 'ignore' });
src = src.replace(/\$\$([\s\S]+?)\$\$/g, (_, s) => tex(s, true)).replace(/\$([^$]+?)\$([.,;:)]*)/g, (_, s, z) => z && s.length < 30 ? `<span style="white-space:nowrap">${tex(s, false)}${z}</span>` : tex(s, false) + z);  // знак не отрывается от формулы
const html = `<!DOCTYPE html><html lang="${name.endsWith('-en') ? 'en' : 'ru'}"><meta charset="utf-8"><title>${(src.match(/<h1>(.*?)<\/h1>/) || [, name])[1]}</title>
<link rel="stylesheet" href="file://${kdir}/katex.min.css"><style>
body{font:10.7pt/1.42 "Liberation Serif","Times New Roman",serif;color:#1a1a1a;margin:0}
h1{font-size:21pt;line-height:1.2;margin:0 0 4pt}.sub{color:#555;margin:0 0 14pt}
h2{font-size:15pt;margin:20pt 0 6pt;break-after:avoid}h3{font-size:12pt;margin:12pt 0 4pt;break-after:avoid}
p{margin:6pt 0;orphans:3;widows:3}ul,ol{margin:4pt 0;padding-left:20pt}li{margin:3pt 0}
.thm,.chk,.box{padding:7pt 11pt;margin:9pt 0;break-inside:avoid}
.thm{background:#eef3fa}.chk{background:#f3f6ee}.box{border:1px solid #999}
table{border-collapse:collapse;margin:8pt 0;font-size:10pt;break-inside:avoid}
th,td{padding:3pt 9pt;border-bottom:1px solid #ccc;text-align:left}th{border-bottom:1.2px solid #444}
.num td:not(:first-child){font-variant-numeric:tabular-nums}
caption{caption-side:top;text-align:left;font-size:9.5pt;color:#444;padding:0 0 3pt;break-after:avoid}
code,pre{font-family:"Liberation Mono",monospace;font-size:9pt}pre{background:#f4f4f4;padding:8pt;break-inside:avoid}
figure{margin:10pt 0;break-inside:avoid}figure svg{width:100%;max-width:150mm;display:block;margin:0 auto}figcaption{font-size:9.5pt;color:#444;margin-top:4pt}.refs{font-size:9.5pt}
.katex-display{break-inside:avoid;padding-top:5pt}.katex-display+p,p:has(>.katex .mfrac){padding-top:5pt;margin-top:3pt}
.katex{font-size:1.06em}.katex .cyrillic_fallback{font-family:"Liberation Serif",serif}
</style><body>${src}</body></html>`;
(async () => {
  const tmp = path.join(__dirname, '.math.tmp.html');
  fs.writeFileSync(tmp, html);
  const b = await chromium.launch(), p = await b.newPage();
  await p.goto('file://' + tmp);
  await p.evaluate(() => document.fonts.ready);
  await p.pdf({ path: path.join(__dirname, name + '.pdf'), format: 'A4', displayHeaderFooter: true, headerTemplate: '<span></span>',
    footerTemplate: '<div style="font-size:8px;width:100%;text-align:center"><span class="pageNumber"></span></div>',
    printBackground: true, margin: { top: '16mm', bottom: '16mm', left: '20mm', right: '20mm' } });
  await b.close();
  fs.unlinkSync(tmp);
})();
