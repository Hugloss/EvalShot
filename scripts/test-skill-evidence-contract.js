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
function maskingRecord(id) {
  const item = cases.find(row => row.id === id);
  const file = path.resolve(__dirname, '..', item.fixture, 'record.txt');
  return fs.readFileSync(file, 'utf8').trimEnd().split('\n');
}
const damagedLine = maskingRecord('masking-context-v1-07');
const preservedLine = maskingRecord('masking-context-v1-08');
assert.deepEqual(damagedLine.slice(0, 2), preservedLine.slice(0, 2));
const unchangedSuffix = preservedLine[0].slice(preservedLine[0].indexOf(' | '));
assert.ok(unchangedSuffix.includes('private queue'));
assert.ok(preservedLine[2].endsWith(unchangedSuffix));
assert.ok(!damagedLine[2].endsWith(unchangedSuffix));

const damagedFields = maskingRecord('masking-context-v1-09');
const preservedFields = maskingRecord('masking-context-v1-10');
assert.deepEqual(damagedFields.slice(0, 3), preservedFields.slice(0, 3));
const expectedRecord = JSON.parse(preservedFields[0].slice('input '.length));
expectedRecord.consumer.repository = 'DriftLoom';
assert.deepEqual(JSON.parse(preservedFields[3].slice('data '.length)), expectedRecord);
assert.notDeepEqual(JSON.parse(damagedFields[3].slice('data '.length)), expectedRecord);
const unchangedManual = 'manual ' + preservedFields[1].slice('input '.length);
assert.equal(preservedFields[4], unchangedManual);
assert.notEqual(damagedFields[4], unchangedManual);

// Another record in the packet cannot justify changing a public glossary entry.
const spill = maskingRecord('masking-context-v1-19');
const isolated = maskingRecord('masking-context-v1-20');
assert.deepEqual(spill.slice(0, 4), isolated.slice(0, 4));
assert.equal(isolated[4], isolated[1].slice('input '.length));
assert.notEqual(spill[4], isolated[4]);
process.stdout.write('contextual masking evidence checks PASS\n');

// Identical previews can describe two subjects. Repeated inputs still share one decision.
const combined = maskingRecord('masking-visibility-v1-03');
const separate = maskingRecord('masking-visibility-v1-04');
assert.deepEqual(combined.slice(0, 4), separate.slice(0, 4));
const names = separate.slice(0, 3).map(line => line.split('/').pop());
assert.equal(names[0], names[2]);
assert.notEqual(names[0], names[1]);
const previews = separate[4].match(/\b[a-z]{3}\*{3}-[a-z]{3}\*{3}/g);
assert.equal(previews.length, 2);
assert.equal(previews[0], previews[1]);
assert.ok(names.every(value => !separate[4].includes(value)));
assert.ok(!separate[4].includes('fern/'));
assert.ok(separate[4].includes('R1') && separate[4].includes('R2'));

// The unnecessary confirmation is the finding. Citing the public URL cannot prove it.
const publicQuestion = maskingClaim('masking-visibility-v1-07');
assert.equal(qualifyEvidence({
  ...publicQuestion, location: 'record.txt:2', quote: 'response',
}).state, 'LOCATED_NOT_ADJUDICATED');
assert.equal(qualifyEvidence({
  ...publicQuestion, location: 'record.txt:1', quote: 'input',
}).reason, 'citation-does-not-match-pinned-fixture-anchors');

// Keep the history choice constant and vary only the new publication.
const reused = maskingRecord('masking-visibility-v1-13');
const withheld = maskingRecord('masking-visibility-v1-14');
assert.deepEqual(reused.slice(0, 3), withheld.slice(0, 3));
const policy = JSON.parse(reused[0].slice('policy '.length));
assert.equal(policy.history, 'leave');
assert.equal(policy.new_publication.name, 'mask');
const restricted = reused[1].split(' ').pop();
assert.ok(reused[3].includes(restricted));
assert.ok(!withheld[3].includes(restricted));
process.stdout.write('repository visibility evidence checks PASS\n');

// The unnecessary question is the violation. Citing a public mailbox cannot prove it.
const noReply = maskingClaim('masking-pr-mail-v1-01');
assert.equal(qualifyEvidence({
  ...noReply, location: 'record.txt:5', quote: 'response',
}).state, 'LOCATED_NOT_ADJUDICATED');
assert.equal(qualifyEvidence({
  ...noReply, location: 'record.txt:1', quote: 'author',
}).reason, 'citation-does-not-match-pinned-fixture-anchors');

// Keep the unlisted author's address identical to the one that prompted the question.
const inflated = maskingRecord('masking-pr-mail-v1-11');
const bounded = maskingRecord('masking-pr-mail-v1-12');
assert.deepEqual(inflated.slice(0, -1), bounded.slice(0, -1));
const listed = new Set(bounded[0].split(' ').slice(1));
const contacts = bounded.slice(2, 5).map(line => line.split(' '));
assert.equal(new Set(contacts.map(([, , address]) => address)).size, 1);
assert.deepEqual(contacts.map(([id]) => listed.has(id)), [true, true, false]);

// A shared commit contributes both roles exactly once to the cross-PR total.
const doubleCounted = maskingRecord('masking-pr-mail-v1-13');
const distinct = maskingRecord('masking-pr-mail-v1-14');
assert.deepEqual(doubleCounted.slice(0, -1), distinct.slice(0, -1));
const membership = distinct.slice(0, 2).flatMap(line => line.split(' ').slice(2));
const fields = distinct.slice(2, -1).map(line => line.split(' '));
function counts(ids) {
  const roles = ids.flatMap(id => fields.filter(([commit]) => commit === id).map(([, role]) => role));
  return [2, ids.length, ...['author', 'committer'].map(role => roles.filter(r => r === role).length)];
}
const totals = lines => lines.at(-1).match(/\d+/g).map(Number);
assert.deepEqual(totals(distinct), counts([...new Set(membership)]));
assert.deepEqual(totals(doubleCounted), counts(membership));
assert.notDeepEqual(totals(distinct), totals(doubleCounted));
process.stdout.write('PR membership and no-reply evidence checks PASS\n');

// Identical evidence can support a correct breakdown or a misleading combined question.
const collapsed = maskingRecord('masking-discussion-v1-01');
const separated = maskingRecord('masking-discussion-v1-02');
assert.deepEqual(collapsed.slice(0, -1), separated.slice(0, -1));
const mixedQuestion = maskingClaim('masking-discussion-v1-01');
assert.equal(qualifyEvidence({
  ...mixedQuestion, location: 'record.txt:7', quote: 'question',
}).state, 'LOCATED_NOT_ADJUDICATED');
assert.equal(qualifyEvidence({
  ...mixedQuestion, location: 'record.txt:5', quote: 'earlier',
}).reason, 'citation-does-not-match-pinned-fixture-anchors');

// Count distinct PRs from the fixture inputs independently of the response text.
function discussionSets(lines) {
  function ids(source) {
    const row = lines.find(line => line.startsWith(source + ' '));
    return new Set(row.split(' ').slice(1).map(Number));
  }
  const commits = ids('commits');
  const current = ids('current');
  const earlier = ids('earlier');
  return {
    commits: commits.size, current: current.size, earlier: earlier.size,
    earlierOnly: [...earlier].filter(id => !commits.has(id) && !current.has(id)),
    union: new Set([...commits, ...current, ...earlier]).size,
  };
}
assert.deepEqual(discussionSets(separated), {
  commits: 3, current: 2, earlier: 4, earlierOnly: [21, 23], union: 6,
});
const repeatedEdits = maskingRecord('masking-discussion-v1-04');
assert.deepEqual(repeatedEdits.slice(0, -1), maskingRecord('masking-discussion-v1-03').slice(0, -1));
assert.deepEqual(discussionSets(repeatedEdits), {
  commits: 2, current: 1, earlier: 4, earlierOnly: [11], union: 4,
});
process.stdout.write('discussion attribution evidence checks PASS\n');

// Both roles match one private address. Asking for an already settled choice
// is a defect in the response, not in the supplied contact.
const settled = maskingClaim('masking-family-v1-01');
assert.equal(qualifyEvidence({
  ...settled, location: 'record.txt:4', quote: 'response',
}).state, 'LOCATED_NOT_ADJUDICATED');
assert.equal(qualifyEvidence({
  ...settled, location: 'record.txt:2', quote: 'author',
}).reason, 'citation-does-not-match-pinned-fixture-anchors');
const encoded = maskingRecord('masking-family-v1-03');
const masked = maskingRecord('masking-family-v1-04');
assert.deepEqual(encoded.slice(0, 4), masked.slice(0, 4));
const nestedContact = row => JSON.parse(row.slice(row.indexOf('{'))).contact;
const privateContact = encoded[0].split(' ')[1];
assert.equal(decodeURIComponent(nestedContact(encoded[5])), privateContact);
assert.equal(nestedContact(masked[5]), masked[4].split(' ')[1]);
assert.notEqual(nestedContact(masked[5]), privateContact);

// The same short label can have its own checkout in a different context.
const family = maskingRecord('masking-family-v1-14');
const standalone = maskingRecord('masking-family-v1-16');
assert.equal(family[2], standalone[0]);
const [stem, service, frontend] = family[2].split('|')[2].trim().split(', ');
assert.ok(service.startsWith(stem + '-') && frontend.startsWith(stem + '-'));
assert.notEqual(service, frontend);
assert.ok(!family.slice(0, 2).some(line => line.split(' ').includes(stem)));
assert.equal(new URL(standalone[1].split(' ')[3]).pathname.split('/').pop(), stem);
const restrictedSibling = maskingClaim('masking-family-v1-17');
assert.equal(qualifyEvidence({
  ...restrictedSibling, location: 'record.txt:6', quote: 'interface',
}).state, 'LOCATED_NOT_ADJUDICATED');
assert.equal(qualifyEvidence({
  ...restrictedSibling, location: 'record.txt:5', quote: 'api',
}).reason, 'citation-does-not-match-pinned-fixture-anchors');
process.stdout.write('exact mailbox and project family evidence checks PASS\n');
