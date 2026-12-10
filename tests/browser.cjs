// Real Chromium check of local ES modules, responsive layout and editing flows.
const {chromium}=require('playwright');
const http=require('node:http'),fs=require('node:fs/promises'),path=require('node:path'),assert=require('node:assert/strict');
const root=path.resolve('custom_components/eink_display/frontend');
const config=JSON.parse(require('node:fs').readFileSync('tests/fixtures/settings.json','utf8'));
(async()=>{
const preview=await fs.readFile('docs/previews/fahrplan.png','base64');
const weatherPreview=await fs.readFile('docs/previews/dashboard.png','base64');
const html=`<!doctype html><html lang="de"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><style>body{margin:0}</style><body><eink-display-panel></eink-display-panel><script type="module">
import '/panel.js';
const settings=${JSON.stringify(config)};
const display={id:'testdisplay',name:'Wohnzimmer',settings};
document.querySelector('eink-display-panel').hass={config:{time_zone:'Europe/Berlin'},states:{'sensor.eink_battery':{state:'89',attributes:{friendly_name:'Display Akku',unit_of_measurement:'%'}},'sensor.pv':{state:'2.3',attributes:{friendly_name:'PV-Leistung',unit_of_measurement:'kW',device_class:'power'}},'sensor.station_temperature':{state:'7.4',attributes:{friendly_name:'Außentemperatur',unit_of_measurement:'°C'}},'sensor.vrn_schulbahn':{attributes:{friendly_name:'Schulbahn'}},'weather.house':{attributes:{friendly_name:'Wetter zuhause'}},'calendar.house':{attributes:{friendly_name:'Familie'}},'calendar.schulfreie_tage':{attributes:{friendly_name:'Schulfreie Tage'}}},callApi:async(method,url,data)=>{
 if(url.endsWith('displays'))return {displays:[display]};
 if((url.endsWith('weather_preview')||url.endsWith('dashboard_preview')))return {preview:'${weatherPreview}',battery:89,battery_source:'Display',warnings:[]};
 if(url.endsWith('settings')){window.saved=data;return {saved:true,settings:data};}
 return {page:'fahrplan',revision:'test',preview:'${preview}',last_render:'2026-12-09T18:28:00Z',last_ack:'2026-12-09T18:28:10Z',last_seen:'2026-12-09T18:28:15Z',schedule:{source:'Wochenplan'},battery:89,battery_source:'Display',warnings:[]};
}};
</script></body></html>`;
const server=http.createServer(async(req,res)=>{try{
  if(req.url==='/'){res.setHeader('content-type','text/html');res.end(html);return;}
  const target=path.resolve(root,'.'+req.url.split('?')[0]);
  if(!target.startsWith(root+path.sep)){res.writeHead(403);res.end();return;}
  res.setHeader('content-type',target.endsWith('.js')?'text/javascript':'text/plain');res.end(await fs.readFile(target));
}catch{res.writeHead(404);res.end();}});
await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));
const browser=await chromium.launch({executablePath:process.env.CHROMIUM_PATH||undefined,args:['--no-sandbox']});
try{
 await fs.mkdir('test-results',{recursive:true});
 for(const width of [390,1100])for(const dark of [false,true]){
  const page=await browser.newPage({viewport:{width,height:900}}),errors=[];
  page.setDefaultTimeout(5000);
  page.on('pageerror',error=>errors.push(error.message));
  await page.goto(`http://127.0.0.1:${server.address().port}/`);
  await page.getByAltText('Aktuelle Display-Vorschau').waitFor();
  if(dark)await page.evaluate(()=>document.body.style.cssText='--primary-background-color:#111;--card-background-color:#1c1c1c;--ha-card-background:#1c1c1c;--primary-text-color:#eee;--secondary-text-color:#aaa;--divider-color:#444;--input-fill-color:#222;--input-ink-color:#eee');
  const pick=async(id,value)=>{await page.locator('#'+id+'-search').fill(value);await page.locator('#'+id+'-search-options [data-value=\"'+value+'\"]').click();};
  const check=async()=>assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),'horizontal overflow');
  await check();await page.evaluate(()=>window.scrollTo(0,0));await page.screenshot({path:`test-results/overview-${width}-${dark?'dark':'light'}.png`,fullPage:true});
  await page.getByRole('button',{name:'Zeitplan',exact:true}).click();
  await page.getByRole('button',{name:'Intervall bearbeiten',exact:true}).first().click();
  await page.getByLabel('Startzeit',{exact:true}).fill('06:00');
  assert.equal(await page.locator('#interval-end').count(),0);
  assert.match(await page.locator('#interval-range').textContent(),/06:00–24:00/);
  await page.locator('#interval-page').selectOption('fahrplan');
  await page.locator('#interval-alternative').selectOption('wetter');
  await page.locator('#interval-frequency').fill('1');
  await check();await page.evaluate(()=>window.scrollTo(0,0));await page.screenshot({path:`test-results/editor-${width}-${dark?'dark':'light'}.png`,fullPage:true});
  await page.getByRole('button',{name:'Übernehmen',exact:true}).click();
  await pick('exception_calendar','calendar.schulfreie_tage');
  await page.locator('[data-action="add-interval"][data-group="exception"]').click();
  await page.locator('#interval-page').selectOption('off');
  assert.ok(!(await page.locator('#interval-options').isVisible()));
  await page.getByRole('button',{name:'Übernehmen',exact:true}).click();
  await page.locator('[data-action="add-interval"][data-group="weekly"]').click();
  await page.locator('#interval-start').fill('12:00');
  await page.getByRole('button',{name:'Übernehmen',exact:true}).click();
  await page.locator('[data-action="move-interval"][data-group="weekly"][data-index="1"][data-direction="-1"]').click();
  await page.locator('[data-action="sort-intervals"][data-group="weekly"]').click();
  assert.match(await page.locator('#weekly-content').textContent(),/06:00–12:00/);
  assert.match(await page.locator('#weekly-content').textContent(),/12:00–24:00/);
  await check();await page.evaluate(()=>window.scrollTo(0,0));await page.screenshot({path:`test-results/schedule-${width}-${dark?'dark':'light'}.png`,fullPage:true});
  await page.getByRole('button',{name:'Wetter',exact:true}).click();
  assert.equal(await page.locator('[data-action="weather-condition"]').count(),0);
  assert.equal(await page.locator('#weather_forecast_days').count(),0);
  assert.equal(await page.locator('#weather_forecast_hours').count(),0);
  assert.equal(await page.locator('#weather_layout').count(),0);
  await page.getByRole('button',{name:'Messwert bearbeiten',exact:true}).first().click();
  await pick('weather-sensor','sensor.station_temperature');
  await page.locator('#weather-label').fill('Außentemperatur');
  await check();await page.evaluate(()=>window.scrollTo(0,0));await page.screenshot({path:`test-results/weather-editor-${width}-${dark?'dark':'light'}.png`,fullPage:true});
  await page.getByRole('button',{name:'Übernehmen',exact:true}).click();
  await page.getByRole('switch',{name:'Außentemperatur im Fahrplan anzeigen',exact:true}).click();
  assert.equal(await page.locator('[data-action="weather-train-footer"][aria-checked="true"]').count(),1);
  await page.getByRole('button',{name:'Vorschau erzeugen',exact:true}).click();
  await page.getByAltText('Dashboardentwurf').waitFor({state:'visible'});
  await check();await page.evaluate(()=>window.scrollTo(0,0));await page.screenshot({path:`test-results/weather-${width}-${dark?'dark':'light'}.png`,fullPage:true});
  await page.getByRole('button',{name:'Dashboard',exact:true}).click();
  assert.equal(await page.locator('#dashboard_title').count(),0);
  await page.getByRole('button',{name:'Kachel hinzufügen',exact:true}).click();
  await page.locator('#tile-kind').selectOption('energy');
  await page.locator('#tile-entity-search').fill('PV-LEISTUNG');
  assert.equal(await page.locator('#tile-entity-search-options [role=option]:visible').count(),1);
  await check();await page.screenshot({path:`test-results/source-filter-${width}-${dark?'dark':'light'}.png`,fullPage:true});
  await page.locator('#tile-entity-search').press('ArrowDown');await page.locator('#tile-entity-search').press('Enter');
  await page.locator('#tile-icon').selectOption('solar');
  await page.locator('#tile-label').fill('PV-Leistung');
  await check();await page.screenshot({path:`test-results/tile-editor-${width}-${dark?'dark':'light'}.png`,fullPage:true});
  await page.getByRole('button',{name:'Übernehmen',exact:true}).click();
  assert.ok(await page.getByRole('button',{name:'Kachel hinzufügen',exact:true}).isDisabled());
  await page.locator('[data-action="move-tile"][data-index="5"][data-direction="-1"]').click();
  await page.getByRole('button',{name:'Vorschau erzeugen',exact:true}).click();
  await page.getByAltText('Dashboardentwurf').waitFor({state:'visible'});
  await check();await page.screenshot({path:`test-results/dashboard-${width}-${dark?'dark':'light'}.png`,fullPage:true});
  await page.getByRole('button',{name:'Fahrplan',exact:true}).click();
  await page.locator('#train_title').fill('Schulweg');await page.locator('#train_max_connections').fill('2');
  await page.getByRole('button',{name:'Vorschau erzeugen',exact:true}).click();
  await page.getByAltText('Fahrplanentwurf').waitFor({state:'visible'});
  await check();await page.evaluate(()=>window.scrollTo(0,0));await page.screenshot({path:`test-results/train-${width}-${dark?'dark':'light'}.png`,fullPage:true});
  await page.getByRole('button',{name:'Einstellungen',exact:true}).click();
  await pick('battery_entity','sensor.eink_battery');
  await page.getByRole('button',{name:'Display einmalig verbinden',exact:true}).click();
  await check();await page.evaluate(()=>window.scrollTo(0,0));await page.screenshot({path:`test-results/settings-${width}-${dark?'dark':'light'}.png`,fullPage:true});
  await page.getByRole('button',{name:'Änderungen speichern',exact:true}).click();
  await page.getByRole('button',{name:'Gespeichert',exact:true}).waitFor();
  const saved=await page.evaluate(()=>window.saved);
  assert.ok(saved.weekly_schedule.every(row=>!Object.hasOwn(row,'end')));
  assert.equal(saved.weekly_schedule[0].interval,60);assert.equal(saved.weekly_schedule[0].page,'fahrplan');assert.equal(saved.weekly_schedule[0].alternative_page,'wetter');
  assert.equal(saved.exception_calendar,'calendar.schulfreie_tage');assert.equal(saved.train_title,'Schulweg');assert.equal(saved.train_max_connections,2);assert.equal(saved.battery_entity,'sensor.eink_battery');
  assert.ok(!Object.hasOwn(saved,'weather_forecast_hours'));assert.equal(saved.dashboard_tiles.length,6);assert.equal(saved.dashboard_tiles[4].kind,'energy');assert.equal(saved.dashboard_tiles[4].entity,'sensor.pv');
  assert.equal(saved.weather_fields[0].entity,'sensor.station_temperature');assert.equal(saved.weather_fields[0].train_footer,true);assert.ok(!Object.hasOwn(saved,'dashboard_title'));assert.equal(saved.exception_schedule[0].page,'off');assert.deepEqual(errors,[]);await page.close();
 }
 console.log('Dashboard tiles, PV sources, six-tile limit, symbols, weather/train editors, interval alternatives, sorting, one calendar, off and battery source; Chromium: 4 viewport/theme combinations, modules, dialogs, calendar rule, persistence and overflow checks passed.');
}finally{await browser.close();await new Promise(resolve=>server.close(resolve));}
})().catch(error=>{console.error(error);process.exit(1);});
