'use strict';
const test = require('node:test');
const assert = require('node:assert');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { spawnSync } = require('node:child_process');
const { scanProjects } = require('./project-scanner.js');

const SCRIPT = path.join(__dirname, 'project-scanner.js');

function put(root, rel, text) {
  const p = path.join(root, rel);
  fs.mkdirSync(path.dirname(p), { recursive: true });
  fs.writeFileSync(p, text);
}

function withFixture(fn) {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'scan-'));
  try {
    put(root, 'monocle-phone/bom/monocle-v1.bom.yaml', 'x: 1\n');
    put(root, 'other-with-bom/bom/b.bom.yaml', 'x: 1\n');
    put(root, 'other-with-bom/bom/a.bom.yaml', 'x: 1\n');
    put(root, 'no-bom/README.md', 'hi\n');
    put(root, 'empty-bom-dir/bom/notes.txt', 'hi\n');
    put(root, 'loose-file.txt', 'hi\n');
    return fn(root);
  } finally {
    fs.rmSync(root, { recursive: true, force: true });
  }
}

test('discovers repos with bom/*.bom.yaml and excludes the rest', () => {
  withFixture((root) => {
    assert.deepStrictEqual(scanProjects(root), {
      projects: [
        { repo: 'monocle-phone', bomFiles: ['monocle-v1.bom.yaml'] },
        { repo: 'other-with-bom', bomFiles: ['a.bom.yaml', 'b.bom.yaml'] },
      ],
    });
  });
});

test('a missing root throws', () => {
  assert.throws(() => scanProjects(path.join(os.tmpdir(), 'does-not-exist-scan-xyz')));
});

test('CLI prints JSON equal to scanProjects; missing root exits non-zero', () => {
  withFixture((root) => {
    const r = spawnSync(process.execPath, [SCRIPT, root], { encoding: 'utf8' });
    assert.strictEqual(r.status, 0);
    assert.deepStrictEqual(JSON.parse(r.stdout), scanProjects(root));
    const bad = spawnSync(process.execPath, [SCRIPT, path.join(root, 'nope')], { encoding: 'utf8' });
    assert.notStrictEqual(bad.status, 0);
    assert.match(bad.stderr, /project-scanner/);
  });
});
