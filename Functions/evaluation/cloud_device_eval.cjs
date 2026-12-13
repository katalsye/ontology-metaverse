// Runs the approved synthetic experiment against one UID from a prepared local fixture.
// Authentication is reused from the official Firebase CLI; tokens are never exported.
const fs = require('fs');
const path = require('path');
const root = path.resolve(__dirname, '../..');
const auth = require(path.join(root, 'build/firebase-cli/node_modules/firebase-tools/lib/auth'));
const [mode, fixtureDirectory, stage = '1'] = process.argv.slice(2);
if (!['baseline', 'seed', 'state', 'poll', 'replay'].includes(mode) || !fixtureDirectory)
  throw new Error('Usage: cloud_device_eval.cjs baseline|seed|state|poll|replay FIXTURE_DIRECTORY [STAGE]');
const directory = path.resolve(fixtureDirectory);
const fixture = JSON.parse(fs.readFileSync(path.join(directory, 'seed.json'), 'utf8'));
const project = 'ontology-metaverse';
const bucket = 'ontology-metaverse.firebasestorage.app';
if (!/^[A-Za-z0-9_-]+$/.test(fixture.uid) || !/^[A-Za-z0-9_-]+$/.test(fixture.run_id))
  throw new Error('Invalid fixture UID or run ID');
const base = `https://firestore.googleapis.com/v1/projects/${project}/databases/(default)/documents`;
let accessToken;
const save = (name, value) => fs.writeFileSync(path.join(directory, name), JSON.stringify(value, null, 2));
const sleep = ms => new Promise(resolve => setTimeout(resolve, ms));

async function request(url, options = {}) {
  const response = await fetch(url, {...options, headers: {
    Authorization: `Bearer ${accessToken}`, 'Content-Type': 'application/json', ...options.headers,
  }, signal: AbortSignal.timeout(30000)});
  if (response.status === 404) return null;
  if (!response.ok) throw new Error(`Cloud request failed (${response.status}): ${await response.text()}`);
  return response.json();
}
function decode(value) {
  if ('arrayValue' in value) return (value.arrayValue.values || []).map(decode);
  if ('mapValue' in value) return Object.fromEntries(Object.entries(value.mapValue.fields || {}).map(([k,v]) => [k,decode(v)]));
  for (const key of ['stringValue','booleanValue','timestampValue','nullValue']) if (key in value) return value[key];
  for (const key of ['integerValue','doubleValue']) if (key in value) return Number(value[key]);
  throw new Error('Unexpected Firestore value');
}
const fields = document => document ? Object.fromEntries(Object.entries(document.fields || {}).map(([k,v]) => [k,decode(v)])) : null;
const graphUrl = `https://storage.googleapis.com/storage/v1/b/${bucket}/o/${encodeURIComponent(`graphs/${fixture.uid}/latest.ttl`)}`;
async function readState() {
  const uid = fixture.uid;
  const documents = await Promise.all([
    request(`${base}/quests/${uid}`), request(`${base}/room_objects/${uid}`),
    request(`${base}/temp_triples/${uid}`), request(`${base}/temp_triples/${uid}/items?pageSize=100`),
    request(graphUrl),
  ]);
  const quests = fields(documents[0])?.quests || [];
  const objects = fields(documents[1])?.objects || [];
  return {observedAt:new Date().toISOString(), quests, objects,
    testQuests:quests.filter(q => fixture.targets.includes(q.targetEntityUri)),
    meta:fields(documents[2]), pending:(documents[3]?.documents || []).length,
    graph:documents[4] ? {generation:documents[4].generation, updated:documents[4].updated} : null};
}
async function commitTriples(rows, suffix) {
  const writes = rows.map((row,index) => ({
    update:{name:`projects/${project}/databases/(default)/documents/temp_triples/${fixture.uid}/items/${fixture.run_id}_${suffix}_${index}`,
      fields:Object.fromEntries(Object.entries({...row, CreatedAt:new Date().toISOString()})
        .map(([k,v]) => [k, k === 'CreatedAt' ? {timestampValue:v} : {stringValue:String(v)}]))},
    currentDocument:{exists:false},
  }));
  return request(`${base}:commit`, {method:'POST', body:JSON.stringify({writes})});
}
async function downloadGraph(name) {
  const response = await fetch(`${graphUrl}?alt=media`, {
    headers:{Authorization:`Bearer ${accessToken}`}, signal:AbortSignal.timeout(30000),
  });
  if (!response.ok) throw new Error(`Graph read failed (${response.status})`);
  fs.writeFileSync(path.join(directory, name), await response.text());
}

(async () => {
  const account = auth.getGlobalDefaultAccount();
  if (!account) throw new Error('Firebase CLI login required');
  const token = await auth.getAccessToken(account.tokens.refresh_token,
    ['https://www.googleapis.com/auth/cloud-platform','https://www.googleapis.com/auth/firebase']);
  accessToken = token.access_token;
  if (mode === 'baseline') {
    const profile = fields(await request(`${base}/users/${fixture.uid}?mask.fieldPaths=Uid`));
    if (profile?.Uid !== fixture.uid) throw new Error('Prepared UID does not match a registered user document');
    const baseline = await readState();
    baseline.passed = baseline.quests.length === 0 && baseline.objects.length === 0 && baseline.pending === 0 && !baseline.graph;
    save('baseline.json', baseline);
    console.log(JSON.stringify({mode, passed:baseline.passed, quests:baseline.quests.length, objects:baseline.objects.length,
      pending:baseline.pending, graphExists:!!baseline.graph}));
    if (!baseline.passed) throw new Error('Account is not empty; refusing to mix or delete existing data');
    return;
  }
  if (mode === 'seed') {
    if (!JSON.parse(fs.readFileSync(path.join(directory,'baseline.json'),'utf8')).passed)
      throw new Error('A successful baseline is required');
    if (fs.existsSync(path.join(directory,'seed-upload.json'))) throw new Error('Seed already uploaded');
    save('seed-upload.json', await commitTriples(fixture.triples, 'seed'));
    console.log(`Committed ${fixture.triples.length} synthetic triples in one atomic batch to the prepared test UID.`);
    return;
  }
  if (mode === 'replay') {
    const answer = JSON.parse(fs.readFileSync(path.join(directory,'first-answer-reference.json'),'utf8'));
    if (!fixture.targets.includes(answer.subject)) throw new Error('Answer target is outside this experiment');
    if (fs.existsSync(path.join(directory,'replay-upload.json'))) throw new Error('Replay already uploaded');
    save('replay-upload.json', await commitTriples([answer], 'replay'));
    console.log('Replayed the exact first answer triple; no quest or room documents were written.');
    return;
  }
  if (mode === 'state') {
    const state = await readState(); save('latest-state.json', state);
    console.log(JSON.stringify({quests:state.quests.length, testQuests:state.testQuests.length,
      completed:state.testQuests.filter(q => q.isCompleted).length, objects:state.objects.length, pending:state.pending}));
    return;
  }
  let firstCandidateAt;
  const deadline = Date.now()+240000;
  while (Date.now()<deadline) {
    const state = await readState();
    save('latest-state.json', state);
    const completed = state.testQuests.filter(q => q.isCompleted).length;
    const expectedCompleted = stage === '1' ? 0 : stage === '4' ? 2 : 1;
    const cup = state.objects.filter(o => o.objectType === 'coffee_cup' && o.placementZone === 'desk');
    let candidate = state.testQuests.length === 2 && state.quests.length === 2 && completed === expectedCompleted
      && cup.length === 1 && state.pending === 0 && !!state.graph;
    if (stage === '3' && candidate) {
      const previous = JSON.parse(fs.readFileSync(path.join(directory,'stage-2.json'),'utf8'));
      const oldDone = previous.testQuests.find(q => q.isCompleted)?.targetEntityUri;
      candidate = state.testQuests.find(q => q.isCompleted)?.targetEntityUri === oldDone;
    }
    if (candidate) firstCandidateAt ??= Date.now(); else firstCandidateAt = undefined;
    const lastInference = Date.parse(state.meta?.lastInferenceAt || '') || firstCandidateAt;
    const quiet = candidate && Date.now()-Math.max(lastInference,firstCandidateAt)>=35000;
    console.log(JSON.stringify({stage, testQuests:state.testQuests.length, completed, cup:cup.length, pending:state.pending, ready:!!quiet}));
    if (quiet) {
      state.passed = true; save(`stage-${stage}.json`, state);
      await downloadGraph(`stage-${stage}.ttl`);
      console.log(`Stage ${stage} passed; saved server documents and RDF graph. No result documents were injected.`);
      return;
    }
    await sleep(10000);
  }
  throw new Error(`Stage ${stage} timed out; latest state retained for diagnosis`);
})().catch(error => {console.error(error.message); process.exitCode=1;});
