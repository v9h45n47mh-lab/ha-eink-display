// Real Chromium check of local ES modules, responsive layout and editing flows.
const {chromium}=require('playwright');
const http=require('node:http'),fs=require('node:fs/promises'),path=require('node:path'),assert=require('node:assert/strict');
const root=path.resolve('custom_components/eink_display/frontend');
const config={"weather_title": "Wetter zuhause", "weather_layout": "hero", "weather_forecast_days": 3, "weather_show_condition": true, "weather_fields": [{"metric": "temperature", "entity": "", "label": "Temperatur", "decimals": 1}, {"metric": "humidity", "entity": "", "label": "Luftfeuchte", "decimals": 0}, {"metric": "wind_speed", "entity": "", "label": "Wind", "decimals": 1}], "alternative_pages": ["wetter", "kalender", "text"], "alternative_duration": 300,base_url:'http://ha.test:8123',page:'fahrplan',train_entity:'sensor.vrn_schulbahn',weather_entity:'weather.house',calendar_entities:['calendar.house'],text:'Willkommen zuhause!',text_title:'Notizen',fast_windows:'',fast_interval:60,slow_interval:300,rotation_interval:300,font_size:28,schedule_enabled:true,weekly_schedule:[{days:[0,1,2,3,4,5,6],start:'00:00',end:'23:59',page:'fahrplan',interval:300}],calendar_rules:[]};
(async()=>{
const preview=await fs.readFile('docs/previews/fahrplan.png','base64');
const weatherPreview=await fs.readFile('docs/previews/wetterstation.png','base64');
const html=`<!doctype html><html lang="de"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><style>body{margin:0}</style><body><eink-display-panel></eink-display-panel><script type="module">
import '/panel.js';
const settings=${JSON.stringify(config)};
const display={id:'testdisplay',name:'Wohnzimmer',settings};
document.querySelector('eink-display-panel').hass={config:{time_zone:'Europe/Berlin'},states:{'sensor.station_temperature':{state:'7.4',attributes:{friendly_name:'Außentemperatur',unit_of_measurement:'°C'}},'sensor.vrn_schulbahn':{attributes:{friendly_name:'Schulbahn'}},'weather.house':{attributes:{friendly_name:'Wetter zuhause'}},'calendar.house':{attributes:{friendly_name:'Familie'}},'calendar.schulfreie_tage':{attributes:{friendly_name:'Schulfreie Tage'}}},callApi:async(method,url,data)=>{
 if(url.endsWith('displays'))return {displays:[display]};
 if(url.endsWith('weather_preview'))return {preview:'${weatherPreview}',warnings:[]};
 if(url.endsWith('settings')){window.saved=data;return {saved:true,settings:data};}
 return {page:'fahrplan',revision:'test',preview:'${preview}',last_render:'2026-12-09T18:28:00Z',last_ack:'2026-12-09T18:28:10Z',last_seen:'2026-12-09T18:28:15Z',schedule:{source:'Wochenplan'},warnings:[]};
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
  const check=async()=>assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),'horizontal overflow');
  await check();await page.evaluate(()=>window.scrollTo(0,0));await page.screenshot({path:`test-results/overview-${width}-${dark?'dark':'light'}.png`,fullPage:true});
  await page.getByRole('button',{name:'Zeitplan',exact:true}).click();
  await page.getByRole('button',{name:'Intervall bearbeiten',exact:true}).first().click();
  await page.getByLabel('Von',{exact:true}).fill('06:00');
  await page.locator('#interval-end').fill('08:00');
  await page.locator('#interval-page').selectOption('wetter');
  await page.locator('#interval-frequency').fill('1');
  await check();await page.evaluate(()=>window.scrollTo(0,0));await page.screenshot({path:`test-results/editor-${width}-${dark?'dark':'light'}.png`,fullPage:true});
  await page.getByRole('button',{name:'Übernehmen',exact:true}).click();
  await page.getByRole('button',{name:'Kalenderregel',exact:true}).click();
  await page.getByLabel('Name',{exact:true}).fill('Ferien');
  await page.getByRole('checkbox',{name:/Schulfreie Tage/}).check();
  await page.getByRole('button',{name:'Übernehmen',exact:true}).click();
  await check();await page.evaluate(()=>window.scrollTo(0,0));await page.screenshot({path:`test-results/schedule-${width}-${dark?'dark':'light'}.png`,fullPage:true});
  await page.getByRole('button',{name:'Wetter',exact:true}).click();
  await page.locator('#weather_title').fill('Wetterstation Garten');
  await page.locator('#weather_layout').selectOption('grid');
  await page.getByRole('button',{name:'Messwert bearbeiten',exact:true}).first().click();
  await page.locator('#weather-sensor').selectOption('sensor.station_temperature');
  await page.locator('#weather-label').fill('Außentemperatur');
  await check();await page.evaluate(()=>window.scrollTo(0,0));await page.screenshot({path:`test-results/weather-editor-${width}-${dark?'dark':'light'}.png`,fullPage:true});
  await page.getByRole('button',{name:'Übernehmen',exact:true}).click();
  await page.getByRole('button',{name:'Vorschau erzeugen',exact:true}).click();
  await page.getByAltText('Wetterentwurf').waitFor({state:'visible'});
  await check();await page.evaluate(()=>window.scrollTo(0,0));await page.screenshot({path:`test-results/weather-${width}-${dark?'dark':'light'}.png`,fullPage:true});
  await page.getByRole('button',{name:'Zeitplan',exact:true}).click();
  await page.locator('[data-action="edit-interval"][data-group="0"]').click();
  await page.locator('#interval-page').selectOption('off');
  assert.ok(await page.locator('#interval-frequency').isDisabled());
  await page.getByRole('button',{name:'Übernehmen',exact:true}).click();
  await page.getByRole('button',{name:'Einstellungen',exact:true}).click();
  await page.locator('#text').fill('Test aus Chromium');
  await page.getByRole('button',{name:'Display einmalig verbinden',exact:true}).click();
  await check();await page.evaluate(()=>window.scrollTo(0,0));await page.screenshot({path:`test-results/settings-${width}-${dark?'dark':'light'}.png`,fullPage:true});
  await page.getByRole('button',{name:'Änderungen speichern',exact:true}).click();
  await page.getByRole('button',{name:'Gespeichert',exact:true}).waitFor();
  const saved=await page.evaluate(()=>window.saved);
  assert.equal(saved.weekly_schedule[0].interval,60);assert.equal(saved.weekly_schedule[0].page,'wetter');
  assert.equal(saved.calendar_rules[0].calendars[0],'calendar.schulfreie_tage');assert.equal(saved.text,'Test aus Chromium');
  assert.equal(saved.weather_fields[0].entity,'sensor.station_temperature');assert.equal(saved.weather_layout,'grid');assert.equal(saved.calendar_rules[0].intervals[0].page,'off');assert.deepEqual(errors,[]);await page.close();
 }
 console.log('Weather editor, station mapping, preview and off intervals; Chromium: 4 viewport/theme combinations, modules, dialogs, calendar rule, persistence and overflow checks passed.');
}finally{await browser.close();await new Promise(resolve=>server.close(resolve));}
})().catch(error=>{console.error(error);process.exit(1);});
