const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const {JSDOM} = require('jsdom');
const panel=fs.readFileSync('custom_components/eink_display/frontend/panel.js','utf8');
const kit=fs.readFileSync('custom_components/eink_display/frontend/family-ui/1.18.1/family-ui.js','utf8');
// Evaluate the actual local module bodies together in the DOM test realm.
const script=kit.replace(/^export /gm,'')+'\nconst escape=escapeHtml;\n'+panel.replace(/^import .*;\n/,'');
const flush=()=>new Promise(resolve=>setImmediate(resolve));
const slot=()=>({days:[0,1,2,3,4,5,6],start:'00:00',page:'fahrplan',alternative_page:'wetter',interval:300});
async function setup() {
  const dom=new JSDOM('<!doctype html><body></body>',{runScripts:'outside-only',pretendToBeVisual:true,url:'http://ha.test'});
  dom.window.HTMLElement.prototype.scrollIntoView=function(){};
  dom.window.HTMLDialogElement.prototype.showModal=function(){this.open=true;};
  dom.window.HTMLDialogElement.prototype.close=function(){this.open=false;};
  const config=JSON.parse(fs.readFileSync('tests/fixtures/settings.json','utf8'));
  const display={id:'testdisplay',name:'Küche <b>Display</b>',settings:config},calls=[];
  dom.window.eval(script);
  const element=dom.window.document.createElement('eink-display-panel');
  dom.window.document.body.append(element);
  element.hass={config:{time_zone:'Europe/Berlin'},states:{'sensor.eink_battery':{state:'89',attributes:{friendly_name:'Display Akku',unit_of_measurement:'%'}},'sensor.station_temperature':{state:'7.4',attributes:{friendly_name:'Außentemperatur',unit_of_measurement:'°C'}},'sensor.vrn_schulbahn':{attributes:{friendly_name:'VRN'}},'weather.house':{attributes:{friendly_name:'Wetter'}},'calendar.house':{attributes:{friendly_name:'Kalender'}},'calendar.schulfreie_tage':{attributes:{friendly_name:'Schulfreie Tage'}}},callApi:async(method,path,data)=>{
    calls.push({method,path,data});
    if(path.endsWith('displays'))return {displays:[display]};
    if(path.endsWith('preview')||path.endsWith('refresh'))return {page:'fahrplan',revision:'sample',preview:'AA==',last_render:'2026-12-09T12:00:00Z',battery:89,battery_source:'Display',warnings:[],schedule:{source:'Wochenplan'}};
    if(path.endsWith('settings')){display.settings=data;return {saved:true,settings:data};}
    throw new Error('Unexpected route');
  }};
  await flush();
  return {dom,element,root:element.shadowRoot,calls};
}
function change(dom,node,value){if(node.type==='hidden'&&node.closest('[data-source-field]')){const wrapper=node.closest('[data-source-field]');const option=[...wrapper.querySelectorAll('[data-ui-option]')].find(o=>o.dataset.value===value);change(dom,wrapper.querySelector('[role=combobox]'),option.dataset.label);option.click();return;}node.value=value;node.dispatchEvent(new dom.window.Event('input',{bubbles:true,composed:true}));}
function nav(root,tab){root.querySelector(`[data-action="navigate"][data-page="${tab}"]`).click();}

test('tiles can select PV, attributes, symbols, sort and enforce six slots',async()=>{
 const {dom,element,root,calls}=await setup();try{
  element._hass.states['sensor.pv']={state:'500',attributes:{friendly_name:'PV-Leistung',device_class:'power',unit_of_measurement:'W'}};
  nav(root,'dashboard');root.querySelector('[data-action="add-tile"]').click();
  change(dom,root.querySelector('#tile-kind'),'energy');
  change(dom,root.querySelector('#tile-entity'),'sensor.pv');
  change(dom,root.querySelector('#tile-icon'),'solar');
  change(dom,root.querySelector('#tile-attribute'),'power.value');
  change(dom,root.querySelector('#tile-unit'),'W');
  root.querySelector('[data-action="commit-editor"]').click();
  assert.equal(element.draft.dashboard_tiles.length,6);
  assert.ok(root.querySelector('[data-action="add-tile"]').disabled);
  root.querySelector('[data-action="move-tile"][data-index="5"][data-direction="-1"]').click();
  assert.equal(element.draft.dashboard_tiles[4].kind,'energy');
  nav(root,'weather');nav(root,'dashboard');
  await element.action('save');
  const saved=calls.find(c=>c.path.endsWith('/settings')).data.dashboard_tiles[4];
  assert.equal(saved.entity,'sensor.pv');assert.equal(saved.attribute,'power.value');assert.equal(saved.icon,'solar');assert.equal(saved.unit,'W');
  root.querySelector('[data-action="delete-tile"][data-index="4"]').click();
  assert.equal(element.draft.dashboard_tiles.length,5);assert.ok(!root.querySelector('[data-action="add-tile"]').disabled);
 }finally{dom.window.close();}
});

test('custom text and house status are configured without calling services',async()=>{
 const {dom,element,root,calls}=await setup();try{
  element._hass.states['lock.front']={state:'locked',attributes:{friendly_name:'Haustür'}};
  nav(root,'dashboard');root.querySelector('[data-action="add-tile"]').click();
  change(dom,root.querySelector('#tile-kind'),'entity');
  change(dom,root.querySelector('#tile-entity'),'lock.front');change(dom,root.querySelector('#tile-icon'),'lock');
  root.querySelector('[data-action="commit-editor"]').click();
  assert.equal(element.draft.dashboard_tiles[5].entity,'lock.front');
  root.querySelector('[data-action="edit-tile"][data-index="5"]').click();
  change(dom,root.querySelector('#tile-kind'),'text');
  change(dom,root.querySelector('#tile-value'),'Heute um 18 Uhr essen');change(dom,root.querySelector('#tile-icon'),'car');
  root.querySelector('[data-action="commit-editor"]').click();
  assert.equal(element.draft.dashboard_tiles[5].value,'Heute um 18 Uhr essen');assert.equal(element.draft.dashboard_tiles[5].icon,'car');
  assert.ok(!calls.some(c=>c.path.includes('services')));
 }finally{dom.window.close();}
});

test('weather references survive editing and reordering; deleting removes its tile',async()=>{
 const {dom,element,root}=await setup();try{
  const id=element.draft.weather_fields[0].id;
  nav(root,'weather');root.querySelector('[data-action="move-weather"][data-index="0"][data-direction="1"]').click();
  assert.equal(element.draft.dashboard_tiles[0].weather_id,id);
  root.querySelector('[data-action="edit-weather"][data-index="1"]').click();
  change(dom,root.querySelector('#weather-label'),'Gartentemperatur');root.querySelector('[data-action="commit-editor"]').click();
  nav(root,'dashboard');assert.match(root.querySelector('#dashboard-tiles-content').textContent,/Gartentemperatur/);
  nav(root,'weather');root.querySelector('[data-action="delete-weather"][data-index="1"]').click();
  assert.ok(!element.draft.dashboard_tiles.some(t=>t.weather_id===id));
 }finally{dom.window.close();}
});

test('weather has only current measurements and dashboard has no title setting',async()=>{
 const {dom,element,root,calls}=await setup();try{
  nav(root,'weather');
  for(const id of ['weather_forecast_hours','weather_forecast_days','weather_layout','weather_title'])assert.equal(root.getElementById(id),null);
  assert.equal(root.querySelector('[data-action="weather-condition"]'),null);
  nav(root,'dashboard');assert.equal(element.draft.dashboard_tiles.length,5);
  assert.equal(root.querySelector('#dashboard_title'),null);
  await element.action('dashboard-preview');
  assert.ok(!root.querySelector('#dashboard-preview').hidden);
  assert.ok(!Object.hasOwn(calls.find(c=>c.path.endsWith('/dashboard_preview')).data,'dashboard_title'));
  await element.action('save');
  const saved=calls.find(c=>c.path.endsWith('/settings')).data;
  assert.ok(!Object.hasOwn(saved,'dashboard_title'));
  assert.ok(!Object.hasOwn(saved,'weather_forecast_hours'));
  nav(root,'schedule');assert.equal(root.querySelector('#page option[value="wetter"]').textContent,'Dashboard');
 }finally{dom.window.close();}
});

test('navigation exposes weather and dashboard separately; setup stays in settings',async()=>{
 const {dom,root}=await setup();try{
  assert.ok(root.querySelector('#preview').src.startsWith('data:image/png;base64,'));
  assert.equal(root.querySelector('#device').selectedOptions[0].textContent,'Küche <b>Display</b>');
  assert.equal(root.querySelector('#device b'),null);
  assert.equal(root.querySelector('#connection-content'),null);
  nav(root,'train');assert.ok(root.querySelector('#train_entity'));assert.ok(root.querySelector('#font_size'));
  nav(root,'settings');assert.ok(root.querySelector('#connection-content').hidden);
  assert.ok(root.querySelector('#battery_entity'));assert.equal(root.querySelector('#train_entity'),null);
  for(const id of ['text','text_title','rotation_interval','agenda-calendars','alternative-pages'])assert.equal(root.getElementById(id),null);
  nav(root,'schedule');assert.deepEqual(Array.from(root.querySelector('#page').options,o=>o.value),['fahrplan','wetter','off']);
  assert.ok(root.querySelector('#exception_calendar'));assert.equal(root.querySelector('[data-action="add-rule"]'),null);
 }finally{dom.window.close();}
});

test('train draft survives tabs and polling; save never sends WLAN',async()=>{
 const {dom,element,root,calls}=await setup();try{
  nav(root,'train');change(dom,root.querySelector('#train_title'),'Schulweg');
  root.querySelector('[data-action="train-platforms"]').click();
  nav(root,'settings');root.querySelector('#wifi-password').value='DO-NOT-SEND';
  await element.preview();nav(root,'train');assert.equal(root.querySelector('#train_title').value,'Schulweg');
  await element.action('train-preview');assert.ok(!root.querySelector('#train-preview').hidden);
  assert.ok(!calls.some(c=>c.path.endsWith('/settings')));
  await element.action('save');const saved=calls.find(c=>c.path.endsWith('/settings'));
  assert.equal(saved.data.train_title,'Schulweg');assert.equal(saved.data.train_show_platforms,false);
  assert.ok(!JSON.stringify(saved).includes('DO-NOT-SEND'));
 }finally{dom.window.close();}
});

test('interval specifies alternative and weekly rows can move and sort',async()=>{
 const {dom,element,root}=await setup();try{
  nav(root,'schedule');root.querySelector('[data-action="edit-interval"]').click();
  root.querySelector('#interval-start').value='12:00';
  assert.equal(root.querySelector('#interval-end'),null);
  root.querySelector('#interval-alternative').value='wetter';root.querySelector('#interval-frequency').value='1';
  root.querySelector('[data-action="commit-editor"]').click();
  root.querySelector('[data-action="add-interval"][data-group="weekly"]').click();
  root.querySelector('#interval-start').value='06:00';
  root.querySelector('#interval-alternative').value='';root.querySelector('[data-action="commit-editor"]').click();
  root.querySelector('[data-action="move-interval"][data-group="weekly"][data-index="1"][data-direction="-1"]').click();
  assert.equal(element.draft.weekly_schedule[0].start,'06:00');
  root.querySelector('[data-action="move-interval"][data-group="weekly"][data-index="0"][data-direction="1"]').click();
  root.querySelector('[data-action="sort-intervals"][data-group="weekly"]').click();
  assert.equal(element.draft.weekly_schedule[0].start,'06:00');
  assert.equal(element.draft.weekly_schedule[1].alternative_page,'wetter');assert.equal(element.draft.weekly_schedule[1].interval,60);
 }finally{dom.window.close();}
});

test('one calendar, off hides refresh and alternative; saved cadence is null',async()=>{
 const {dom,element,root,calls}=await setup();try{
  nav(root,'schedule');change(dom,root.querySelector('#exception_calendar'),'calendar.schulfreie_tage');
  root.querySelector('[data-action="add-interval"][data-group="exception"]').click();
  change(dom,root.querySelector('#interval-page'),'off');
  assert.ok(root.querySelector('#interval-options').hidden);assert.ok(root.querySelector('#interval-frequency').disabled);
  root.querySelector('[data-action="commit-editor"]').click();await element.action('save');
  const saved=calls.find(c=>c.path.endsWith('/settings')).data;
  assert.equal(saved.exception_calendar,'calendar.schulfreie_tage');
  assert.equal(saved.exception_schedule[0].interval,null);assert.equal(saved.exception_schedule[0].alternative_page,'');
  assert.match(root.querySelector('#exceptions-content').textContent,/keine Aktualisierung/);
  nav(root,'overview');element.paintPreview({page:'off',battery:null});
  assert.ok(root.querySelector('[data-action="refresh"]').disabled);
  assert.equal(root.querySelector('#refresh').textContent,'Keine – Display aus');
 }finally{dom.window.close();}
});

test('weather sensor mappings and previews stay independent of saved settings',async()=>{
 const {dom,element,root,calls}=await setup();try{
  nav(root,'dashboard');nav(root,'weather');
  root.querySelector('[data-action="edit-weather"]').click();change(dom,root.querySelector('#weather-sensor'),'sensor.station_temperature');
  root.querySelector('#weather-label').value='Außen';root.querySelector('[data-action="commit-editor"]').click();
  nav(root,'train');nav(root,'weather');await element.action('weather-preview');
  assert.ok(!root.querySelector('#weather-preview').hidden);assert.ok(!calls.some(c=>c.path.endsWith('/settings')));
  await element.action('save');const saved=calls.find(c=>c.path.endsWith('/settings')).data;
  assert.ok(!Object.hasOwn(saved,'dashboard_title'));assert.equal(saved.weather_fields[0].entity,'sensor.station_temperature');
 }finally{dom.window.close();}
});

test('battery source is saved and missing telemetry is explained',async()=>{
 const {dom,element,root,calls}=await setup();try{
  nav(root,'settings');change(dom,root.querySelector('#battery_entity'),'sensor.eink_battery');
  element.paintPreview({battery:null,battery_warning:'Noch kein Wert vom Display.'});
  assert.match(root.querySelector('#batteryinfo').textContent,/Noch kein Wert/);
  await element.action('save');assert.equal(calls.find(c=>c.path.endsWith('/settings')).data.battery_entity,'sensor.eink_battery');
 }finally{dom.window.close();}
});

test('invalid interval remains open and does not change draft',async()=>{
 const {dom,element,root}=await setup();try{
  nav(root,'schedule');root.querySelector('[data-action="edit-interval"]').click();
  root.querySelector('#interval-start').value='';
  root.querySelector('[data-action="commit-editor"]').click();assert.ok(root.querySelector('#editor').open);
  assert.equal(element.draft.weekly_schedule[0].start,'00:00');
 }finally{dom.window.close();}
});

test('range labels derive a different end for each weekday and react to deletion',async()=>{
 const {dom,element,root}=await setup();try{
  element.draft.weekly_schedule=[slot(),{...slot(),days:[0],start:'06:00',page:'wetter'},{...slot(),days:[1],start:'08:00',page:'off'}];
  nav(root,'schedule');
  assert.match(root.querySelector('#weekly-content').textContent,/Mo · 00:00–06:00/);
  assert.match(root.querySelector('#weekly-content').textContent,/Di · 00:00–08:00/);
  assert.match(root.querySelector('#weekly-content').textContent,/Mi, Do, Fr, Sa, So · 00:00–24:00/);
  root.querySelector('[data-action="delete-interval"][data-index="1"]').click();
  assert.match(root.querySelector('#weekly-content').textContent,/Mo, Mi, Do, Fr, Sa, So · 00:00–24:00/);
  root.querySelector('[data-action="edit-interval"][data-index="1"]').click();
  assert.equal(root.querySelectorAll('input[type="time"]').length,1);
  change(dom,root.querySelector('#interval-start'),'09:00');
  assert.match(root.querySelector('#interval-range').textContent,/Di · 09:00–24:00/);
  root.querySelector('[data-action="commit-editor"]').click();
  assert.match(root.querySelector('#weekly-content').textContent,/Di · 00:00–09:00/);
 }finally{dom.window.close();}
});

test('duplicate starts are blocked locally; separate exception plan remains independent',async()=>{
 const {dom,element,root,calls}=await setup();try{
  nav(root,'schedule');
  root.querySelector('[data-action="copy-interval"][data-group="weekly"]').click();
  root.querySelector('[data-action="commit-editor"]').click();
  assert.ok(root.querySelector('#editor').open);
  assert.match(root.querySelector('#editor-error').textContent,/bereits vorhanden/);
  assert.equal(element.draft.weekly_schedule.length,1);
  change(dom,root.querySelector('#interval-start'),'06:00');
  root.querySelector('[data-action="commit-editor"]').click();
  assert.match(root.querySelector('#weekly-content').textContent,/00:00–06:00/);
  root.querySelector('[data-action="add-interval"][data-group="exception"]').click();
  root.querySelector('[data-action="commit-editor"]').click();
  assert.match(root.querySelector('#exceptions-content').textContent,/00:00–24:00/);
  await element.action('save');
  const saved=calls.find(c=>c.path.endsWith('/settings')).data;
  assert.equal(saved.settings_version,5);
  assert.ok([...saved.weekly_schedule,...saved.exception_schedule].every(row=>!Object.hasOwn(row,'end')));
 }finally{dom.window.close();}
});

test('one weather value can be marked for the train footer and follows its field',async()=>{
 const {dom,element,root,calls}=await setup();try{
  const selected=()=>Array.from(element.draft.weather_fields).filter(f=>f.train_footer);
  nav(root,'weather');assert.equal(selected().length,0);
  root.querySelector('[data-action="weather-train-footer"][data-index="0"]').click();
  assert.equal(selected()[0].label,'Temperatur');
  root.querySelector('[data-action="weather-train-footer"][data-index="1"]').click();
  assert.equal(selected().length,1);assert.equal(selected()[0].label,'Luftfeuchte');
  root.querySelector('[data-action="move-weather"][data-index="1"][data-direction="-1"]').click();
  assert.ok(element.draft.weather_fields[0].train_footer);
  root.querySelector('[data-action="edit-weather"][data-index="0"]').click();
  root.querySelector('#weather-label').value='Gartenfeuchte';root.querySelector('[data-action="commit-editor"]').click();
  assert.equal(selected()[0].label,'Gartenfeuchte');
  nav(root,'train');await element.action('train-preview');
  assert.equal(calls.find(c=>c.path.endsWith('train_preview')).data.weather_fields[0].train_footer,true);
  assert.ok(!calls.some(c=>c.path.endsWith('/settings')));
  await element.action('save');assert.ok(calls.find(c=>c.path.endsWith('/settings')).data.weather_fields[0].train_footer);
  nav(root,'weather');root.querySelector('[data-action="weather-train-footer"][data-index="0"]').click();
  assert.equal(selected().length,0);
  root.querySelector('[data-action="weather-train-footer"][data-index="0"]').click();
  root.querySelector('[data-action="delete-weather"][data-index="0"]').click();
  assert.equal(selected().length,0);
 }finally{dom.window.close();}
});


test('data source combobox filters names and entity IDs, selects with keyboard and rejects unchosen text',async()=>{
 const {dom,element,root,calls}=await setup();try{
  nav(root,'train');const input=root.querySelector('#train_entity-search');
  change(dom,input,'TEMPERATUR');
  const visible=()=>[...root.querySelectorAll('#train_entity-search-options [data-ui-option]')].filter(o=>!o.hidden);
  assert.deepEqual(visible().map(o=>o.dataset.value),['sensor.station_temperature']);
  assert.equal(element.draft.train_entity,'sensor.vrn_schulbahn');
  await element.action('save');assert.ok(!calls.some(c=>c.path.endsWith('/settings')));
  change(dom,input,'sensor.station');
  input.dispatchEvent(new dom.window.KeyboardEvent('keydown',{key:'ArrowDown',bubbles:true}));
  input.dispatchEvent(new dom.window.KeyboardEvent('keydown',{key:'Enter',bubbles:true}));
  assert.equal(element.draft.train_entity,'sensor.station_temperature');
  nav(root,'weather');nav(root,'train');assert.match(root.querySelector('#train_entity-search').value,/Außentemperatur/);
  await element.action('save');assert.equal(calls.find(c=>c.path.endsWith('/settings')).data.train_entity,'sensor.station_temperature');
  change(dom,root.querySelector('#train_entity-search'),'nichtvorhanden');
  assert.equal(visible().length,0);assert.ok(!root.querySelector('#train_entity-search-options [role=status]').hidden);
  change(dom,root.querySelector('#train_entity'),'');assert.equal(element.draft.train_entity,'');
  nav(root,'dashboard');root.querySelector('[data-action="add-tile"]').click();
  change(dom,root.querySelector('#tile-kind'),'entity');change(dom,root.querySelector('#tile-entity-search'),'verworfen');
  root.querySelector('[data-action="commit-editor"]').click();assert.ok(root.querySelector('#editor').open);
  assert.match(root.querySelector('#editor-error').textContent,/gefilterten Liste/);
  root.querySelector('[data-action="cancel-editor"]').click();
  const savedCount=calls.filter(c=>c.path.endsWith('/settings')).length;
  await element.action('save');assert.equal(calls.filter(c=>c.path.endsWith('/settings')).length,savedCount+1);
 }finally{dom.window.close();}
});
