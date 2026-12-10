// Run from l2-frontend after installing its dependencies. No network or database.
const fs = require('fs');
const path = require('path');
const assert = require('assert').strict;
const ts = require(require.resolve('typescript', {paths:[process.cwd()]}));
const root = path.join(process.cwd(),'src/pages/RequestCreation');
function part(name, start, end) {
  const s = fs.readFileSync(path.join(root,name), 'utf8');
  const a = s.indexOf(start), b = s.indexOf(end, a + 1);
  assert(a >= 0 && b > a, 'Review source layout in ' + name);
  return s.slice(a,b);
}
const page = part('../RequestAreas/Create.vue','const cardId =','const onCancelSelection');
const links = part('RequestImageBinding.vue','const linkImageToRequest =','const showImageDetails =');
const body = ts.transpileModule(page + '\n' + links, {compilerOptions:{target:ts.ScriptTarget.ES2020}}).outputText;
async function test(ok, pk) {
  let total=0, refreshes=0, reloads=0, pending;
  const calls=[], updates=[], errors=[];
  const bindings={
    ref:value=>({value}),
    moment:()=>({format:f=>f==='HH:mm'?'11:30':'2026-12-10'}),
    useLoader:()=>({inc:()=>total++,dec:()=>total--}),
    useNotify:()=>({error:m=>errors.push(m),ok:()=>{}}),
    api:async (url,payload)=>{calls.push([url,payload]);return {ok,message:'test'};},
    getImages:async()=>reloads++,
    emit:(name,id)=>{assert.equal(name,'image-linked');app.onImageLinked(id);},
  };
  const make = Function(...Object.keys(bindings), body + '\nreturn {cardId,research,requestFields,createRequest,requestHistoryRef,requestImageBindingRef,onRequestLinkNeeded,onRequestSelectedForLink,onImageLinked,linkImageToRequest}');
  const app = make(...Object.values(bindings));
  const history = {
    handleNewRequestCreated:async()=>refreshes++,
    enterSelectionMode(image){this.currentImageForLink=image;},
    exitSelectionMode(){this.currentImageForLink=null;},
    updateRequestImageStatus:(...args)=>updates.push(args),
  };
  app.requestHistoryRef.value=history;
  app.requestImageBindingRef.value={linkImageToRequest:(...args)=>{pending=app.linkImageToRequest(...args);}};
  app.cardId.value=91;
  app.research.value=pk;
  const fields=app.requestFields.value;
  if ('finSource' in fields) fields.finSource=17;
  fields.comment='TEST ONLY';
  await app.createRequest();
  assert.equal(total,0);
  assert.equal(calls.length,1);
  assert.deepEqual(calls[0],['requests/create',{patientId:91,researchId:pk,requestFields:fields}]);
  assert.equal(refreshes,ok?1:0);
  assert.equal(app.requestFields.value.comment,ok?'':'TEST ONLY');
  // Independently exercise linking to a known synthetic request, including server rejection.
  app.onRequestLinkNeeded({id:83});
  app.onRequestSelectedForLink({id:79});
  await pending;
  assert.equal(calls.length,2);
  assert.deepEqual(calls[1],['requests/link-image',{imageId:83,requestId:79}]);
  assert.deepEqual(updates,ok?[[79,true]]:[]);
  assert.equal(reloads,ok?1:0);
  assert.equal(errors.length,ok?0:2);
}
(async()=>{
  const pk=Number(process.argv[2]||91);
  assert(Number.isSafeInteger(pk)&&pk>0);
  await test(true,pk);await test(false,pk);
  console.log('PASS: request and image handler payloads, refresh and rejection (mock API only).');
})().catch(e=>{console.error(e);process.exitCode=1;});
