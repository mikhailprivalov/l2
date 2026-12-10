// Run from l2-frontend. No browser, login or server required.
const fs = require('fs');
const path = require('path');
const assert = require('assert').strict;
const ts = require(require.resolve('typescript',{paths:[process.cwd()]}));
const root = path.join(process.cwd(),'src/pages/RequestAreas');
const read = f => fs.readFileSync(path.join(root,f),'utf8');
function load(s, req) {
  const out = {};
  const code = ts.transpileModule(s,{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2020}}).outputText;
  Function('exports','require',code)(out,req);
  return out;
}
const dict=load(read('regions.ts'));
const src=read('RequestAnatomy.vue').match(/<script lang="ts">([\s\S]*?)<\/script>/)[1];
const comp=load(src,k=>{assert.equal(k,'./regions');return dict;}).default;
const seen=[];
const state={rows:[],selected:[],query:'',scope:'',current:null,readonly:false,$emit:(...a)=>seen.push(a)};
Object.assign(state,comp.data.call(state));
for(const [k,v] of Object.entries(comp.computed)) Object.defineProperty(state,k,{get:()=>v.call(state)});
for(const [k,v] of Object.entries(comp.methods)) state[k]=v.bind(state);
const a={pk:901,title:'Тест A',hospitalTitle:'Плечо · пример А',internal_code:'EXAMPLE-990001'};
const b={...a,pk:902,internal_code:'EXAMPLE-990002',hospitalTitle:'Плечо · пример Б'};
state.rows=[a,b];
assert.equal(state.catalog[0].zone,'Руки и плечи');
assert.equal(state.catalog[0].title,a.hospitalTitle);
state.query='плечо';
state.pickOnlyMatch();assert.deepEqual(seen,[]);
state.query='EXAMPLE-990001';state.readonly=true;state.pickOnlyMatch();assert.deepEqual(seen,[]);
state.readonly=false;state.pickOnlyMatch();assert.deepEqual(seen,[['pick',901]]);
state.stars=['901'];state.rows=[b];state.pickOnlyMatch();assert.equal(seen.length,1);
state.query='';assert.equal(state.zones[0].count,0);
state.rows=[{pk:4,title:'Новое неизвестное название'}];
assert.equal(state.catalog[0].zone,'Без группы');
assert.equal(state.visibleRows[0].pk,4);
console.log('PASS: clinic title, area, ambiguous search, single ID, read-only, scope change, unknown label');
// The detail picker must follow the assigned service, including on asynchronous load.
state.rows = [a,b];
state.selected = [902];
state.editing = true;
state.$refs = {};
state.$nextTick = fn => fn();
state.reveal();
assert.equal(state.assignedId,902);
assert.equal(state.zone,'Руки и плечи');
assert.equal(state.expanded,state.catalog[1].group);
state.rows = [a];
assert.equal(state.assignedId,null);
state.reveal();
assert.deepEqual(state.selected,[902]);
state.scope='clinicA.user1';
state.receiveStars('clinicB.user1',['902']);
assert.deepEqual(state.stars,['901']);
state.receiveStars(state.scope,['902']);
assert.deepEqual(state.stars,['902']);
state.editing=false;
state.rows=[b];
assert.equal(state.assignedId,null);
console.log('PASS: assigned service, missing service, creation isolation and profile-specific favourites');

const entries=[{url:'/ui/request-creation',title:'a'},{hr:true},{url:'/ui/requests-fill',title:'b'}];
process.env.VUE_APP_REQUEST_AREAS='off';
assert.deepEqual(load(read('navigation.ts')).withAreaButtons(entries),entries);
process.env.VUE_APP_REQUEST_AREAS='on';
const {withAreaButtons}=load(read('navigation.ts'));
const both=withAreaButtons(entries);
assert.deepEqual(both.map(e=>e.url),['/ui/request-creation','/ui/request-creation-areas',undefined,'/ui/requests-fill','/ui/requests-fill-areas']);
assert.deepEqual(withAreaButtons(both),both);
assert.deepEqual(withAreaButtons([entries[1]]),[entries[1]]);
assert.equal(withAreaButtons(entries.slice(0,1)).length,2);
assert.equal(withAreaButtons(entries.slice(2)).length,2);
console.log('PASS: independent menu buttons, no duplicates, opt-in build');

// Scope of the optional plain name inputs. Exercise typing and duplicate detection
// on a test deployment as well (see BUILD.md).
{
  const modal = read('../../modals/L2CardCreate.vue');
  const picker = read('../../ui-cards/PatientCompactPicker.vue');
  const original = read('../RequestCreation/index.vue');
  assert(read('Create.vue').includes('plain-new-card-names'));
  assert(!original.includes('plain-new-card-names'));
  assert(picker.includes(':plain-new-card-names="props.plainNewCardNames"'));
  for (const component of [modal,picker]) {
    assert(/plainNewCardNames:\s*\{\s*type: Boolean,\s*default: false/.test(component));
  }
  for (const field of ['family','name','patronymic']) {
    assert(modal.includes('v-model="card.' + field + '"'));
    assert(modal.includes('type=' + field + '"'));
  }
  assert.equal((modal.match(/v-if="manualRegistration"/g)||[]).length,3);
  assert(modal.includes('patientsPoint.individualsSearch('));
  console.log('PASS: opt-in manual name inputs and stock defaults (template check)');
}

async function verifyLookup() {
  const text = read('../../modals/L2CardCreate.vue');
  const fragment = (a,b) => text.slice(text.indexOf(a), text.indexOf(b,text.indexOf(a)+1));
  const pending = [];
  const patientsPoint = {individualsSearch:()=>new Promise(resolve=>pending.push(resolve))};
  const source = 'export default {' +
    fragment('    registrationIdentity() {\n      // A negative', '    sex() {') +
    fragment('    async individuals_search_main()', '    individual_sex(t, v)') + '};';
  const actions=load('const patientsPoint=require("patients");'+source,()=>patientsPoint).default;
  const form={card_pk:-1,manualRegistration:true,valid:true,matchRevision:0,individuals_search(){},
    card:{family:'Тест',name:'Тест',new_individual:false}};
  const changed=()=>actions.registrationIdentity.call(form);
  const check=()=>actions.individuals_search_main.call(form);
  changed();
  const old=check();
  form.card.birthday='2000-01-01';changed();
  const current=check();
  pending[1]({result:[{pk:4}]});await current;
  pending[0]({result:[]});await old;
  assert.equal(form.card.individual,4);
  assert(form.matchChecked);
  changed();
  const failure=check();pending[2]({});await failure;
  assert(form.matchFailed && !form.matchChecked);
  const retry=check();pending[3]({result:[]});await retry;
  assert(form.matchChecked && form.card.new_individual);
  changed();
  const match=check();pending[4]({result:[{pk:7}]});await match;
  assert(form.matchChecked && !form.card.new_individual && form.card.individual===7);
  form.manualRegistration=false;
  form.card.new_individual=true;
  await check();
  assert.equal(pending.length,5);
  console.log('PASS: changed identity, delayed reply, failed lookup, retry and stock opt-out');
}
verifyLookup().catch(error=>{console.error(error);process.exitCode=1;});

// Exercise the actual physician selectors and delayed responses using synthetic rows.
async function doctorJournal() {
  const page=read('Fill.vue');
  function between(a,b) {
    const i=page.indexOf(a), j=page.indexOf(b,i);
    assert(i>=0 && j>i,a);
    return page.slice(i,j);
  }
  const code=[
    between('const filterDepartments =','const editor ='),
    between('const showImageModal =','const resetSettings ='),
    between('const clearSelection =','const searchByNumber ='),
    'export {requests, filterDepartments, selectAllDepartments, toggleDepartment, rows, statusFilter, urgentOnly, area, query, choose, preview, requestParams, clearSelection, zoneOf};',
  ].join('\n');
  const js=ts.transpileModule(code,{compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2020}}).outputText;
  const forms=[], params=[], state={};
  const globals={
    ...dict,ref:value=>({value}),computed:f=>({get value(){return f();}}),
    selectedHospitalId:{value:1},api:()=>new Promise(resolve=>params.push(resolve)),
    directionsPoint:{getParaclinicForm:()=>new Promise(resolve=>forms.push(resolve))},
  };
  Function('exports',...Object.keys(globals),'let selectionVersion=0,searchVersion=0;\n'+js)(state,...Object.values(globals));
  const a={id:1,podrzdeleniye:'КТ',research:'КТ грудной клетки',waitFill:true,cito:true};
  const b={id:2,podrzdeleniye:'МРТ',research:'МРТ коленного сустава',waitFill:true,accepted:true};
  const c={id:3,podrzdeleniye:'МРТ',research:'Неизвестная услуга',waitFill:false};
  state.requests.value=[a,b,c];
  state.filterDepartments.value=['КТ','МРТ'];
  state.selectAllDepartments();
  const ids=(...expected)=>assert.deepEqual(state.rows.value.map(x=>x.id),expected);
  ids(1);
  state.statusFilter.value='accepted'; ids(2);
  state.statusFilter.value='done'; ids(3);
  state.statusFilter.value='all'; ids(1,2,3);
  state.toggleDepartment('КТ'); ids(1);
  state.toggleDepartment('КТ'); ids(1,2,3);
  state.urgentOnly.value=true; ids(1);
  state.urgentOnly.value=false;
  state.area.value=state.zoneOf(c); ids(3);
  state.area.value=''; state.query.value='коленного'; ids(2);
  state.choose(a);state.choose(b);
  for(const i of [1,0]) {
    params[i]({params:{id:i+1}});
    forms[i]({ok:true,direction:{pk:i+1}});
    await Promise.resolve();
  }
  assert.equal(state.preview.value.direction.pk,2);
  assert.equal(state.requestParams.value.id,2);
  state.choose(a);state.clearSelection();
  params[2]({params:{id:1}});forms[2]({ok:true,direction:{pk:1}});
  await Promise.resolve();
  assert.equal(state.preview.value,null);assert.equal(state.requestParams.value,null);
  console.log('PASS: physician queue, CITO, departments, unknown area, delayed and cleared details');
}
doctorJournal().catch(error=>{console.error(error);process.exitCode=1;});
