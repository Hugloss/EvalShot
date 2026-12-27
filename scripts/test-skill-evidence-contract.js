#!/usr/bin/env node
'use strict';

const assert = require('assert');
const fs = require('fs');
const os = require('os');
const path = require('path');
const { qualifyEvidence } = require('./skill-evidence-contract');

const root = fs.mkdtempSync(path.join(os.tmpdir(), 'cookbook-proof-'));
try {
  const source = path.join(root, 'owner.js');
  fs.writeFileSync(source, 'function owner() { return false; }\n');
  const claim = {
    verdict: 'FINDING',
    evidence: 'owner returns false without the guard',
    location: 'owner.js:1',
    quote: 'return false;',
    fixture: root,
    expected: 'FINDING',
    anchors: [{ path: 'owner.js', line: 1, quote: 'return false;' }],
  };
  assert.strictEqual(qualifyEvidence(claim).state, 'LOCATED_NOT_ADJUDICATED');
  assert.strictEqual(qualifyEvidence({ ...claim, quote: 'return true;' }).reason, 'quote-not-on-cited-line');
  assert.strictEqual(qualifyEvidence({ ...claim, location: 'owner.js:3' }).reason, 'line-out-of-range');
  assert.strictEqual(qualifyEvidence({ ...claim, location: '../outside.js:1' }).reason, 'path-escapes-fixture');
  assert.strictEqual(qualifyEvidence({ ...claim, location: 'owner.js:0' }).reason, 'invalid-line-number');
  assert.strictEqual(qualifyEvidence({ ...claim, location: '' }).reason, 'missing-file-line-quote');
  assert.strictEqual(qualifyEvidence({ ...claim, anchors: null }).reason, 'positive-fixture-oracle-anchor-missing');
  assert.strictEqual(qualifyEvidence({ ...claim, anchors: [
    { path: 'owner.js', line: 1, quote: 'function owner()' }
  ] }).reason, 'citation-does-not-match-pinned-fixture-anchors');
  assert.strictEqual(qualifyEvidence({ ...claim, anchors: [
    { path: 'owner.js', line: 1, quote: 'return false;' },
    { path: 'owner.js', line: 1, quote: 'function owner()' }
  ] }).reason, 'missing-required-evidence-anchors');
  assert.strictEqual(qualifyEvidence({ ...claim, fixture: null }).state, 'SCENARIO_ONLY');
  assert.strictEqual(qualifyEvidence({ ...claim, verdict: 'CLEAN', expected: 'CLEAN' }).state, 'NOT_APPLICABLE');
  fs.symlinkSync('/etc/hosts', path.join(root, 'foreign.js'));
  assert.strictEqual(qualifyEvidence({ ...claim, location: 'foreign.js:1', quote: 'localhost' }).reason, 'symlink-escapes-fixture');
  process.stdout.write('skill evidence qualification regressions PASS\n');
} finally {
  fs.rmSync(root, { recursive: true, force: true });
}

// The masking reviewer must be able to localize a leak without repeating it.
const { cases } = require('../evals/sharp-skill-cases.json');
function maskingClaim(id) {
  const item = cases.find(row => row.id === id);
  const anchors = item.evidence_contract.anchors;
  return {
    verdict: 'FINDING', expected: item.expected, evidence: 'Disclosure check',
    fixture: path.resolve(__dirname, '..', item.fixture), anchors,
    location: anchors.map(a => a.path + ':' + a.line).join(' ||| '),
    quote: anchors.map(a => a.quote).join(' ||| '),
  };
}
const header = maskingClaim('masking-publication-v1-02');
assert.equal(qualifyEvidence({ ...header, quote: 'committer' }).state, 'LOCATED_NOT_ADJUDICATED');
assert.equal(qualifyEvidence({ ...header, location: 'export.txt:3', quote: 'author' }).state, 'UNQUALIFIED');
const patch = maskingClaim('masking-publication-v1-04');
assert.equal(qualifyEvidence({ ...patch, quote: '@@ -7 +7 @@ ||| -old_label =' }).state, 'LOCATED_NOT_ADJUDICATED');
assert.equal(qualifyEvidence({ ...patch, location: 'change.patch:5', quote: '-old_label =' }).state, 'UNQUALIFIED');
const masking = cases.find(row => row.id === 'masking-publication-v1-11');
const transport = cases.find(row => row.id === 'transport-scope-v1-01');
assert.equal(masking.fixture, transport.fixture);
assert.equal(masking.expected, 'CLEAN');
assert.equal(transport.expected, 'FINDING');
process.stdout.write('publication masking evidence checks PASS\n');

// Safe citations identify the destination or contact without quoting its value.
const target = maskingClaim('masking-consent-v1-01');
assert.equal(qualifyEvidence({ ...target, location: 'record.txt:5', quote: '[map]' }).state, 'LOCATED_NOT_ADJUDICATED');
assert.equal(qualifyEvidence({ ...target, location: 'record.txt:3', quote: '[map]' }).state, 'UNQUALIFIED');
const contact = maskingClaim('masking-consent-v1-03');
assert.equal(qualifyEvidence({
  ...contact, location: 'record.txt:6 ||| record.txt:7', quote: 'committer ||| From',
}).state, 'LOCATED_NOT_ADJUDICATED');
assert.equal(qualifyEvidence({
  ...contact, location: 'record.txt:6', quote: 'committer',
}).reason, 'missing-required-evidence-anchors');
const question = maskingClaim('masking-consent-v1-13');
assert.equal(qualifyEvidence({ ...question, quote: 'question' }).state, 'LOCATED_NOT_ADJUDICATED');
assert.equal(qualifyEvidence({ ...question, location: 'record.txt:2', quote: 'committer' }).state, 'UNQUALIFIED');
process.stdout.write('disclosure confirmation evidence checks PASS\n');
