// Run only against the local Firestore emulator, never the production project.
const fs = require('fs');
const path = require('path');
const root = path.resolve(__dirname, '../..');
const requireTest = require('module').createRequire(path.join(root, 'build/rules-checks/package.json'));
const {initializeTestEnvironment, assertFails, assertSucceeds} = requireTest('@firebase/rules-unit-testing');
const {doc, getDoc, setDoc, updateDoc, deleteDoc} = requireTest('firebase/firestore');
const checks = [];

(async () => {
  const environment = await initializeTestEnvironment({
    projectId:'demo-room-visual',
    firestore:{host:'127.0.0.1', port:8088, rules:fs.readFileSync(path.join(root,'firestore.rules'),'utf8')},
  });
  async function check(name, allowed, operation) {
    try {
      await (allowed ? assertSucceeds(operation()) : assertFails(operation()));
      checks.push({name, passed:true});
    } catch (error) {
      checks.push({name, passed:false, error:error.message});
    }
  }
  try {
    await environment.clearFirestore();
    const owner = environment.authenticatedContext('alice').firestore();
    const stranger = environment.authenticatedContext('eve').firestore();
    const follower = environment.authenticatedContext('bob').firestore();
    const anonymous = environment.unauthenticatedContext().firestore();
    const seed = (collection, remove = false) => environment.withSecurityRulesDisabled(async context => {
      const reference = doc(context.firestore(), collection, 'alice');
      if (remove) await deleteDoc(reference); else await setDoc(reference, {items:[]});
    });
    await environment.withSecurityRulesDisabled(context =>
      setDoc(doc(context.firestore(),'follows','bob_alice'), {FromUid:'bob',ToUid:'alice',Status:'accepted'}));
    for (const collection of ['room_skins','room_shop_items','room_custom_positions']) {
      const own = doc(owner, collection, 'alice');
      await check(`${collection}: owner create`, true, () => setDoc(own,{items:[]}));
      await check(`${collection}: owner read`, true, () => getDoc(own));
      await check(`${collection}: owner update`, true, () => updateDoc(own,{items:[1]}));
      await check(`${collection}: owner delete`, true, () => deleteDoc(own));
      await seed(collection);
      for (const [label, database] of [['stranger',stranger],['anonymous',anonymous]]) {
        const reference = doc(database, collection, 'alice');
        await check(`${collection}: ${label} read denied`, false, () => getDoc(reference));
        await check(`${collection}: ${label} update denied`, false, () => updateDoc(reference,{items:[2]}));
        await check(`${collection}: ${label} delete denied`, false, () => deleteDoc(reference));
        await seed(collection, true);
        await check(`${collection}: ${label} create denied`, false, () => setDoc(reference,{items:[]}));
        await seed(collection);
      }
      const followed = doc(follower, collection, 'alice');
      await check(`${collection}: follower read denied`, false, () => getDoc(followed));
      await check(`${collection}: follower write denied`, false, () => setDoc(followed,{items:[]}));
    }
    await seed('room_objects');
    await check('room_objects: owner read',true,() => getDoc(doc(owner,'room_objects','alice')));
    await check('room_objects: owner write',true,() => setDoc(doc(owner,'room_objects','alice'),{objects:[]}));
    await check('room_objects: accepted follower read',true,() => getDoc(doc(follower,'room_objects','alice')));
    await check('room_objects: follower write denied',false,() => setDoc(doc(follower,'room_objects','alice'),{objects:[]}));
    await check('room_objects: stranger read denied',false,() => getDoc(doc(stranger,'room_objects','alice')));
    await check('room_objects: anonymous read denied',false,() => getDoc(doc(anonymous,'room_objects','alice')));
    await seed('quests');
    await check('quests: owner read',true,() => getDoc(doc(owner,'quests','alice')));
    await check('quests: owner write',true,() => setDoc(doc(owner,'quests','alice'),{quests:[]}));
    await check('quests: stranger read denied',false,() => getDoc(doc(stranger,'quests','alice')));
    await check('quests: stranger write denied',false,() => setDoc(doc(stranger,'quests','alice'),{quests:[]}));
    await check('quests: anonymous read denied',false,() => getDoc(doc(anonymous,'quests','alice')));
  } finally { await environment.cleanup(); }
  const directory = path.join(root,'Docs/experiments/results/room-visual-01');
  fs.mkdirSync(directory,{recursive:true});
  const result = {scope:'Local demo Firestore emulator only',total:checks.length,passed:checks.filter(check => check.passed).length,checks};
  fs.writeFileSync(path.join(directory,'rules-emulator-check.json'),JSON.stringify(result,null,2)+'\n');
  console.log(`${result.passed}/${result.total} Firestore rules checks passed`);
  if (result.passed !== result.total) process.exitCode=1;
})().catch(error => {console.error(error.message); process.exitCode=1;});
