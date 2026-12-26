#!/usr/bin/env node
'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { qualifyEvidence } = require('./skill-evidence-contract');
const root = path.resolve(__dirname, '..');
const { cases } = require('../evals/sharp-skill-cases.json');

function checkCase(id, revision, fixture, skill, kind) {
  const item = cases.find(c => c.id === id);
  assert.ok(item && item.blind === true, id);
  assert.equal(item.blind_revision, revision, id);
  assert.equal(item.skill, skill, id);
  assert.equal(item.kind, kind, id);
  assert.equal(item.expected, kind === 'positive' ? 'FINDING' : 'CLEAN', id);
  assert.equal(item.fixture, 'evals/fixtures/investigation-' + fixture, id);
  const dir = path.join(root, item.fixture);
  for (const name of fs.readdirSync(dir)) {
    const source = fs.readFileSync(path.join(dir, name), 'utf8');
    assert.doesNotMatch(source, /EVAL_VERDICT:|pinned-fixture-anchor/, id);
  }
  if (kind !== 'positive') return;
  const { anchors } = item.evidence_contract;
  assert.equal(new Set(anchors.map(a => a.path)).size, 2, id);
  const claim = {
    verdict: 'FINDING', expected: 'FINDING', evidence: 'fixture localization check',
    fixture: dir, anchors,
    location: anchors.map(a => a.path + ':' + a.line).join(' ||| '),
    quote: anchors.map(a => a.quote).join(' ||| '),
  };
  assert.equal(qualifyEvidence(claim).state, 'LOCATED_NOT_ADJUDICATED', id);
  assert.equal(qualifyEvidence({ ...claim, location: claim.location.split(' ||| ')[0],
    quote: anchors[0].quote }).state, 'UNQUALIFIED', id);
}

const ownership = 'single-source-of-truth-review';
const handoff = 'resolved-fact-regression-review';
checkCase('blind-investigation-alpha', undefined, 'alpha', ownership, 'positive');
for (const [fixture, ownershipKind, handoffKind] of [
  ['alpha', 'positive', 'confusion'],
  ['beta', 'control', 'control'],
  ['gamma', 'confusion', 'positive'],
]) {
  const id = 'blind-investigation-v2-' + fixture;
  checkCase(id + '-ownership', 2, fixture, ownership, ownershipKind);
  checkCase(id + '-handoff', 2, fixture, handoff, handoffKind);
}
process.stdout.write('blind skill investigation fixtures PASS\n');
