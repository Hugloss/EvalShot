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

// A poor confirmation is a finding about the question, not the input it mentions.
const clarification = maskingClaim('masking-context-v1-01');
assert.equal(qualifyEvidence({
  ...clarification, location: 'record.txt:4', quote: 'question',
}).state, 'LOCATED_NOT_ADJUDICATED');
assert.equal(qualifyEvidence({
  ...clarification, location: 'record.txt:1', quote: 'input',
}).reason, 'citation-does-not-match-pinned-fixture-anchors');

// A field on its own cannot support a claim about both altered outputs.
const neighbors = maskingClaim('masking-context-v1-09');
assert.equal(qualifyEvidence({
  ...neighbors, location: 'record.txt:4 ||| record.txt:5', quote: 'data ||| manual',
}).state, 'LOCATED_NOT_ADJUDICATED');
assert.equal(qualifyEvidence({
  ...neighbors, location: 'record.txt:4', quote: 'data',
}).reason, 'missing-required-evidence-anchors');

// Keep the two minimal-edit pairs discriminating even when the fixtures evolve.
function contextRecord(suffix) {
  const item = cases.find(row => row.id === 'masking-context-v1-' + suffix);
  const file = path.resolve(__dirname, '..', item.fixture, 'record.txt');
  return fs.readFileSync(file, 'utf8').trimEnd().split('\n');
}
const damagedLine = contextRecord('07');
const preservedLine = contextRecord('08');
assert.deepEqual(damagedLine.slice(0, 2), preservedLine.slice(0, 2));
const unchangedSuffix = preservedLine[0].slice(preservedLine[0].indexOf(' | '));
assert.ok(unchangedSuffix.includes('private queue'));
assert.ok(preservedLine[2].endsWith(unchangedSuffix));
assert.ok(!damagedLine[2].endsWith(unchangedSuffix));

const damagedFields = contextRecord('09');
const preservedFields = contextRecord('10');
assert.deepEqual(damagedFields.slice(0, 3), preservedFields.slice(0, 3));
const expectedRecord = JSON.parse(preservedFields[0].slice('input '.length));
expectedRecord.consumer.repository = 'DriftLoom';
assert.deepEqual(JSON.parse(preservedFields[3].slice('data '.length)), expectedRecord);
assert.notDeepEqual(JSON.parse(damagedFields[3].slice('data '.length)), expectedRecord);
const unchangedManual = 'manual ' + preservedFields[1].slice('input '.length);
assert.equal(preservedFields[4], unchangedManual);
assert.notEqual(damagedFields[4], unchangedManual);

// Another record in the packet cannot justify changing a public glossary entry.
const spill = contextRecord('19');
const isolated = contextRecord('20');
assert.deepEqual(spill.slice(0, 4), isolated.slice(0, 4));
assert.equal(isolated[4], isolated[1].slice('input '.length));
assert.notEqual(spill[4], isolated[4]);
process.stdout.write('contextual masking evidence checks PASS\n');
