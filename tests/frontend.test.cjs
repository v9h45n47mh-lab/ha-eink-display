const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const {JSDOM} = require('jsdom');
const panel=fs.readFileSync('custom_components/eink_display/frontend/panel.js','utf8');
const kit=fs.readFileSync('custom_components/eink_display/frontend/family-ui/1.18.1/family-ui.js','utf8');
// Evaluate the actual local module bodies together in the DOM test realm.
const script=kit.replace(/^export /gm,'')+'\nconst escape=escapeHtml;\n'+panel.replace(/^import .*;\n/,'');
const flush=()=>new Promise(resolve=>setImmediate(resolve));
const slot=()=>({days:[0,1,2,3,4,5,6],start:'00:00',end:'23:59',page:'fahrplan',interval:300});
async function setup() {
  const dom=new JSDOM('<!doctype html><body></body>',{runScripts:'outside-only',pretendToBeVisual:true,url:'http://ha.test'});
  dom.window.HTMLDialogElement.prototype.showModal=function(){this.open=true;};
  dom.window.HTMLDialogElement.prototype.close=function(){this.open=false;};
  const config={"weather_title": "Wetter zuhause", "weather_layout": "hero", "weather_forecast_days": 3, "weather_show_condition": true, "weather_fields": [{"metric": "temperature", "entity": "", "label": "Temperatur", "decimals": 1}, {"metric": "humidity", "entity": "", "label": "Luftfeuchte", "decimals": 0}, {"metric": "wind_speed", "entity": "", "label": "Wind", "decimals": 1}], "alternative_pages": ["wetter", "kalender", "text"], "alternative_duration": 300,base_url:'http://ha.test:8123',page:'fahrplan',train_entity:'sensor.vrn_schulbahn',weather_entity:'weather.house',calendar_entities:['calendar.house'],text:'Hallo',text_title:'Notizen',fast_windows:'06:00-08:00,12:00-16:00',fast_interval:60,slow_interval:300,rotation_interval:300,font_size:28,schedule_enabled:true,weekly_schedule:[slot()],calendar_rules:[]};
  const display={id:'testdisplay',name:'Küche <b>Display</b>',settings:config},calls=[];
  dom.window.eval(script);
  const element=dom.window.document.createElement('eink-display-panel');
  dom.window.document.body.append(element);
  element.hass={config:{time_zone:'Europe/Berlin'},states:{'sensor.station_temperature':{state:'7.4',attributes:{friendly_name:'Außentemperatur',unit_of_measurement:'°C'}},'sensor.vrn_schulbahn':{attributes:{friendly_name:'VRN'}},'weather.house':{attributes:{friendly_name:'Wetter'}},'calendar.house':{attributes:{friendly_name:'Kalender'}},'calendar.schulfreie_tage':{attributes:{friendly_name:'Schulfreie Tage'}}},callApi:async(method,path,data)=>{
    calls.push({method,path,data});
    if(path.endsWith('displays'))return {displays:[display]};
    if(path.endsWith('preview')||path.endsWith('refresh'))return {page:'fahrplan',revision:'sample',preview:'AA==',last_render:'2026-12-09T12:00:00Z',warnings:[],schedule:{source:'Wochenplan'}};
    if(path.endsWith('settings')){display.settings=data;return {saved:true,settings:data};}
    throw new Error('Unexpected route');
  }};
  await flush();
  return {dom,element,root:element.shadowRoot,calls};
}
function change(dom,node,value){node.value=value;node.dispatchEvent(new dom.window.Event('input',{bubbles:true,composed:true}));}
function nav(root,tab){root.querySelector(`[data-action="navigate"][data-page="${tab}"]`).click();}

test('UI Kit overview has escaped names and preview; setup only appears in settings',async()=>{
  const {dom,root}=await setup();try{
    assert.ok(root.querySelector('#preview').src.startsWith('data:image/png;base64,'));
    assert.equal(root.querySelector('#device').selectedOptions[0].textContent,'Küche <b>Display</b>');
    assert.equal(root.querySelector('#device b'),null);
    assert.equal(root.querySelector('#connection-content'),null);
    assert.ok(root.querySelector('.settings-button svg'));
    nav(root,'settings');
    assert.ok(root.querySelector('#connection-content').hidden);
    for(const name of ['train_entity','text'])assert.ok(root.querySelector(`[name="${name}"]`));
    assert.ok(root.querySelector('#agenda-calendars'));
    assert.match(root.querySelector('.version-info').textContent,/UI 1\.18\.1/);
  }finally{dom.window.close();}
});

test('save transmits draft but never WLAN fields; navigation and polling preserve unsaved input',async()=>{
  const {dom,element,root,calls}=await setup();try{
    nav(root,'settings');
    change(dom,root.querySelector('[name="text"]'),'Neuer Text');
    root.querySelector('#wifi-password').value='DO-NOT-SEND';
    await element.preview();
    assert.equal(root.querySelector('[name="text"]').value,'Neuer Text');
    nav(root,'schedule');nav(root,'settings');
    assert.equal(root.querySelector('[name="text"]').value,'Neuer Text');
    await element.action('save');
    const saved=calls.find(call=>call.method==='POST');
    assert.equal(saved.data.text,'Neuer Text');assert.ok(!JSON.stringify(saved).includes('DO-NOT-SEND'));
    assert.equal(saved.data.weekly_schedule[0].end,'23:59');
    assert.equal(root.querySelector('[data-action="save"]').disabled,true);
  }finally{dom.window.close();}
});

test('interval editor supports selected weekdays, content and minute cadence',async()=>{
  const {dom,element,root,calls}=await setup();try{
    nav(root,'schedule');
    root.querySelector('[data-action="edit-interval"]').click();
    root.querySelectorAll('#interval-days input').forEach((input,index)=>input.checked=index===0);
    root.querySelector('#interval-start').value='06:00';root.querySelector('#interval-end').value='08:00';
    root.querySelector('#interval-page').value='wetter';root.querySelector('#interval-frequency').value='1';
    root.querySelector('[data-action="commit-editor"]').click();
    await element.action('save');
    const item=calls.find(c=>c.method==='POST').data.weekly_schedule[0];
    assert.deepEqual(Array.from(item.days),[0]);assert.equal(item.page,'wetter');assert.equal(item.interval,60);
    assert.equal(item.start,'06:00');
  }finally{dom.window.close();}
});

test('calendar rules retain their own intervals and can be reprioritized',async()=>{
  const {dom,element,root,calls}=await setup();try{
    nav(root,'schedule');root.querySelector('[data-action="add-rule"]').click();
    root.querySelector('#rule-name').value='Ferien';
    root.querySelector('#rule-match').value='Ferien';
    root.querySelector('#rule-calendars input[value="calendar.schulfreie_tage"]').checked=true;
    root.querySelector('[data-action="commit-editor"]').click();
    assert.equal(element.draft.calendar_rules[0].intervals[0].end,'23:59');
    root.querySelector('[data-action="edit-interval"][data-group="0"]').click();
    root.querySelector('#interval-page').value='kalender';root.querySelector('#interval-frequency').value='10';
    root.querySelector('[data-action="commit-editor"]').click();
    await element.action('save');
    const rule=calls.find(c=>c.method==='POST').data.calendar_rules[0];
    assert.equal(rule.match,'Ferien');assert.deepEqual(Array.from(rule.calendars),['calendar.schulfreie_tage']);
    assert.equal(rule.intervals[0].interval,600);assert.equal(rule.intervals[0].page,'kalender');
  }finally{dom.window.close();}
});

test('invalid interval remains in editor and does not change the draft',async()=>{
  const {dom,element,root}=await setup();try{
    nav(root,'schedule');root.querySelector('[data-action="edit-interval"]').click();
    root.querySelector('#interval-start').value='22:00';root.querySelector('#interval-end').value='06:00';
    root.querySelector('[data-action="commit-editor"]').click();
    assert.ok(root.querySelector('#editor').open);assert.ok(root.querySelector('#editor-error [role="alert"]'));
    assert.equal(element.draft.weekly_schedule[0].start,'00:00');
  }finally{dom.window.close();}
});

test('weather editor selects station sensor, preserves drafts and previews without saving',async()=>{
  const {dom,element,root,calls}=await setup();try{
    nav(root,'weather');
    assert.ok(root.querySelector('#weather-preview').hidden);
    change(dom,root.querySelector('#weather_title'),'Wetterstation Garten');
    root.querySelector('[data-action="edit-weather"]').click();
    root.querySelector('#weather-sensor').value='sensor.station_temperature';
    root.querySelector('#weather-label').value='Außen';
    root.querySelector('#weather-decimals').value='2';
    root.querySelector('[data-action="commit-editor"]').click();
    root.querySelector('[data-action="move-weather"][data-index="0"][data-direction="1"]').click();
    nav(root,'schedule');nav(root,'weather');await element.preview();
    assert.equal(root.querySelector('#weather_title').value,'Wetterstation Garten');
    await element.action('weather-preview');
    assert.ok(!root.querySelector('#weather-preview').hidden);
    assert.ok(!calls.some(c=>c.method==='POST'&&c.path.endsWith('/settings')));
    assert.equal(element.selected.settings.weather_title,'Wetter zuhause');
    await element.action('save');
    const saved=calls.find(c=>c.path.endsWith('/settings')).data;
    assert.equal(saved.weather_title,'Wetterstation Garten');
    assert.equal(saved.weather_fields[1].entity,'sensor.station_temperature');
    assert.equal(saved.weather_fields[1].decimals,2);
    assert.equal(saved.weather_fields[1].label,'Außen');
  }finally{dom.window.close();}
});

test('off is a weekly and calendar option and disables irrelevant cadence',async()=>{
  const {dom,element,root}=await setup();try{
    nav(root,'schedule');root.querySelector('[data-action="edit-interval"]').click();
    change(dom,root.querySelector('#interval-page'),'off');
    assert.ok(root.querySelector('#interval-frequency').disabled);
    root.querySelector('[data-action="commit-editor"]').click();
    assert.equal(element.draft.weekly_schedule[0].page,'off');
    assert.match(root.querySelector('#weekly-content').textContent,/Anzeige bleibt leer/);
    root.querySelector('[data-action="edit-interval"]').click();
    change(dom,root.querySelector('#interval-page'),'text');
    assert.ok(!root.querySelector('#interval-frequency').disabled);
  }finally{dom.window.close();}
});

test('alternative cards and return duration are configurable in settings',async()=>{
  const {dom,element,root}=await setup();try{
    nav(root,'settings');
    const checkbox=root.querySelector('#alternative-pages input[value="wetter"]');
    checkbox.click();
    change(dom,root.querySelector('#alternative_duration'),'180');
    assert.ok(!element.draft.alternative_pages.includes('wetter'));
    assert.equal(element.draft.alternative_duration,180);
  }finally{dom.window.close();}
});
