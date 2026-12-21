'use strict';
// bomforge project scanner (FF-6/6a).
// Lists every repo directly under a root that has at least one bom/*.bom.yaml file.
// One scan per call: no registry, no timers, no watchers, nothing is stored.
// The caller (initial load or a project-list refresh) simply runs it again.

const fs = require('node:fs');
const path = require('node:path');

const DEFAULT_ROOT = '/media/model-cache/github';
const BOM_SUFFIX = '.bom.yaml';

function listBomFiles(repoDir) {
  let entries;
  try {
    entries = fs.readdirSync(path.join(repoDir, 'bom'), { withFileTypes: true });
  } catch (err) {
    return [];
  }
  return entries
    .filter((e) => e.isFile() && e.name.endsWith(BOM_SUFFIX))
    .map((e) => e.name)
    .sort();
}

function scanProjects(root = DEFAULT_ROOT) {
  let entries;
  try {
    entries = fs.readdirSync(root, { withFileTypes: true });
  } catch (err) {
    throw new Error(`cannot read scan root ${root}: ${err.code || err.message}`);
  }
  const projects = [];
  for (const entry of entries) {
    if (!entry.isDirectory()) continue;
    const bomFiles = listBomFiles(path.join(root, entry.name));
    if (bomFiles.length > 0) projects.push({ repo: entry.name, bomFiles });
  }
  projects.sort((a, b) => (a.repo < b.repo ? -1 : a.repo > b.repo ? 1 : 0));
  return { projects };
}

module.exports = { scanProjects, DEFAULT_ROOT };

if (require.main === module) {
  const root = process.argv[2] || DEFAULT_ROOT;
  try {
    process.stdout.write(JSON.stringify(scanProjects(root), null, 2) + '\n');
  } catch (err) {
    process.stderr.write(`project-scanner: ${err.message}\n`);
    process.exitCode = 1;
  }
}
