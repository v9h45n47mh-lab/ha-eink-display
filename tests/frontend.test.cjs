const {test} = require("node:test");
const assert = require("node:assert/strict");
const fs = require("node:fs");
const {JSDOM} = require("jsdom");
const script = fs.readFileSync("custom_components/eink_display/frontend/panel.js", "utf8");
const flush = () => new Promise(resolve => setImmediate(resolve));

async function setup() {
  const dom = new JSDOM("<!doctype html><body></body>", {runScripts:"outside-only", url:"http://ha.test"});
  const config = {base_url:"http://ha.test:8123",page:"fahrplan",train_entity:"sensor.vrn_schulbahn",weather_entity:"weather.house",calendar_entities:["calendar.house"],text:"Hallo",text_title:"Notizen",fast_windows:"06:00-08:00,12:00-16:00",fast_interval:60,slow_interval:300,rotation_interval:300,font_size:28};
  const display = {id:"testdisplay", name:"Küche <b>Display</b>", settings:config};
  const calls = [];
  dom.window.eval(script);
  const element = dom.window.document.createElement("eink-display-panel");
  dom.window.document.body.append(element);
  element.hass = {config:{time_zone:"Europe/Berlin"}, states:{
    "sensor.vrn_schulbahn":{attributes:{friendly_name:"VRN"}},
    "weather.house":{attributes:{friendly_name:"Wetter"}},
    "calendar.house":{attributes:{friendly_name:"Kalender"}},
  }, callApi:async (method,path,data) => {
    calls.push({method,path,data});
    if(path.endsWith("displays")) return {displays:[display]};
    if(path.endsWith("preview") || path.endsWith("refresh")) return {page:"fahrplan",revision:"sample",preview:"AA==",last_render:"2026-12-09T12:00:00Z",warnings:[]};
    if(path.endsWith("settings")) {display.settings = data; return {saved:true};}
    throw new Error("Unexpected route");
  }};
  await flush();
  return {dom, element, root:element.shadowRoot, calls};
}

test("renders all content selectors and the full-width preview", async () => {
  const {dom,root} = await setup();
  try {
    for (const name of ["train_entity","weather_entity","calendar_entities","text","fast_interval","slow_interval"]) assert.ok(root.querySelector(`[name="${name}"]`));
    assert.ok(root.querySelector("#preview").src.startsWith("data:image/png;base64,"));
    assert.equal(root.querySelector("#device").selectedOptions[0].textContent,"Küche <b>Display</b>");
    assert.equal(root.querySelector("#device b"), null);
  } finally {dom.window.close();}
});

test("saving changes sends the whole validated-settings payload without WLAN credentials", async () => {
  const {dom,element,root,calls} = await setup();
  try {
    root.querySelector('[name="page"]').value="text";
    root.querySelector('[name="text"]').value="Neuer Text";
    root.querySelector("#wifi-password").value="DO-NOT-SEND";
    await element.action("save");
    const saved = calls.find(call => call.method === "POST");
    assert.equal(saved.data.page,"text");
    assert.equal(saved.data.text,"Neuer Text");
    assert.deepEqual(Array.from(saved.data.calendar_entities),["calendar.house"]);
    assert.ok(!JSON.stringify(saved).includes("DO-NOT-SEND"));
    assert.equal(root.querySelector('[data-action="save"]').disabled,false);
  } finally {dom.window.close();}
});

test("periodic preview preserves unsaved input", async () => {
  const {dom,element,root} = await setup();
  try {
    root.querySelector('[name="text"]').value="Noch nicht gespeichert";
    await element.preview();
    assert.equal(root.querySelector('[name="text"]').value,"Noch nicht gespeichert");
  } finally {dom.window.close();}
});
