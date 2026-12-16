// Builds an AEO summary Word doc from a JSON spec. Brand-agnostic: all content lives in the spec.
// Usage: node build_summary.js spec.json out.docx
// Spec: { title, subtitle, font?, sections: [{ h1, blocks: [{h2}|{p}|{bullets:[]}|{numbered:[]}|{table:{cols:[{h,w}],rows:[[...]]}}] }] }
// Style is deliberately plain: black headings, prose first, tables only for row-by-row comparisons.
const fs = require('fs');
const { Document, Packer, Paragraph, TextRun, Table, TableRow, TableCell, WidthType, ShadingType,
  AlignmentType, LevelFormat, BorderStyle, HeadingLevel } = require('docx');

const spec = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const FONT = spec.font || 'Arial', W = 9360, SIZE = 22;

const runs = (t, size = SIZE) => String(t).split(/(\*\*[^*]+\*\*)/).filter(Boolean).map(s => s.startsWith('**')
  ? new TextRun({ text: s.slice(2, -2), bold: true, font: FONT, size })
  : new TextRun({ text: s, font: FONT, size }));
const p = (t) => new Paragraph({ children: runs(t), spacing: { after: 140, line: 288 } });
const li = (t, ref) => new Paragraph({ children: runs(t), numbering: { reference: ref, level: 0 }, spacing: { after: 90, line: 288 } });
const h = (t, lvl) => new Paragraph({ heading: lvl, children: [new TextRun({ text: t, font: FONT })] });

function table(cols, rows) {
  const widths = cols.map(c => Math.round(W * c.w));
  widths[widths.length - 1] = W - widths.slice(0, -1).reduce((a, b) => a + b, 0);
  const line = { style: BorderStyle.SINGLE, size: 4, color: 'BFBFBF' };
  const none = { style: BorderStyle.NONE, size: 0, color: 'FFFFFF' };
  const cell = (t, i, head) => new TableCell({
    width: { size: widths[i], type: WidthType.DXA },
    borders: { top: head ? line : none, bottom: line, left: none, right: none },
    shading: head ? { type: ShadingType.CLEAR, fill: 'F2F2F2', color: 'auto' } : undefined,
    margins: { top: 50, bottom: 50, left: 80, right: 80 },
    children: [new Paragraph({ children: [new TextRun({ text: String(t), bold: head, font: FONT, size: 19 })] })],
  });
  return new Table({
    width: { size: W, type: WidthType.DXA }, columnWidths: widths,
    rows: [new TableRow({ tableHeader: true, children: cols.map((c, i) => cell(c.h, i, true)) }),
      ...rows.map(r => new TableRow({ cantSplit: true, children: r.map((t, i) => cell(t, i, false)) }))],
  });
}

const children = [
  new Paragraph({ children: [new TextRun({ text: spec.title, font: FONT, size: 36, bold: true })], spacing: { after: 40 } }),
  new Paragraph({ children: [new TextRun({ text: spec.subtitle || '', font: FONT, size: 20, color: '595959' })], spacing: { after: 280 } }),
];
let refs = 0; const numbering = { config: [] };
const addRef = (bullet) => {
  const ref = 'l' + (refs++);
  numbering.config.push({ reference: ref, levels: [{ level: 0, format: bullet ? LevelFormat.BULLET : LevelFormat.DECIMAL, text: bullet ? '•' : '%1.', alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 500, hanging: 280 } } } }] });
  return ref;
};
for (const s of spec.sections) {
  if (s.h1) children.push(h(s.h1, HeadingLevel.HEADING_1));
  for (const b of s.blocks || []) {
    if (b.h2) children.push(h(b.h2, HeadingLevel.HEADING_2));
    if (b.p) children.push(p(b.p));
    if (b.bullets) { const r = addRef(true); b.bullets.forEach(x => children.push(li(x, r))); }
    if (b.numbered) { const r = addRef(false); b.numbered.forEach(x => children.push(li(x, r))); }
    if (b.table) { children.push(table(b.table.cols, b.table.rows)); children.push(new Paragraph({ children: [], spacing: { after: 160 } })); }
  }
}

const doc = new Document({
  styles: {
    default: { document: { run: { font: FONT, size: SIZE } } },
    paragraphStyles: [
      { id: 'Heading1', name: 'Heading 1', basedOn: 'Normal', next: 'Normal', quickFormat: true, run: { font: FONT, size: 28, bold: true, color: '000000' }, paragraph: { spacing: { before: 360, after: 120 }, keepNext: true, outlineLevel: 0 } },
      { id: 'Heading2', name: 'Heading 2', basedOn: 'Normal', next: 'Normal', quickFormat: true, run: { font: FONT, size: 23, bold: true, color: '000000' }, paragraph: { spacing: { before: 240, after: 80 }, keepNext: true, outlineLevel: 1 } },
    ],
  },
  numbering,
  sections: [{ properties: { page: { size: { width: 12240, height: 15840 }, margin: { top: 1440, bottom: 1440, left: 1440, right: 1440 } } }, children }],
});
Packer.toBuffer(doc).then(b => { fs.writeFileSync(process.argv[3], b); console.log('wrote', process.argv[3]); });
