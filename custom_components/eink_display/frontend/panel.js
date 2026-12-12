import {UI_CSS, UI_VERSION, navigation, section, row, iconButton, button, toggle, field, selectField, combobox, weekdayPicker, dialog, notice, versionInfo, panelHeader, bindUI, escapeHtml as escape} from './family-ui/1.18.1/family-ui.js';

const VERSION = '0.9.0';
const pages = {fahrplan:'Fahrplan', wetter:'Dashboard', off:'Display aus'};
const metrics = {temperature:'Temperatur',apparent_temperature:'Gefühlt',humidity:'Luftfeuchte',wind_speed:'Wind',wind_gust_speed:'Windböen',wind_bearing:'Windrichtung',pressure:'Luftdruck',precipitation:'Regen',uv_index:'UV-Index',illuminance:'Helligkeit',custom:'Eigener Messwert'};
const tileKinds = {weather:'Wettermesswert',meal:'Essen heute / morgen',dishwasher:'Spülmaschinendienst',energy:'PV / Energie',entity:'Entitätswert / Hausstatus',text:'Eigener Text'};
const tileIcons = {temperature:'Temperatur',humidity:'Luftfeuchte',wind:'Wind',rain:'Regen',pressure:'Luftdruck',sun:'Sonne',brightness:'Helligkeit',meal:'Essen',dishwasher:'Spülmaschine',lock:'Schloss',window:'Fenster',door:'Tür',solar:'Solaranlage',car:'Auto',battery:'Batterie',power:'Energie',home:'Haus',person:'Person',plug:'Steckdose',info:'Information'};
const weekdays = ['Mo','Di','Mi','Do','Fr','Sa','So'];
const clone = value => JSON.parse(JSON.stringify(value));
const pageOptions = Object.entries(pages).map(([value,label]) => ({value,label}));
const freshInterval = () => ({days:[0,1,2,3,4,5,6],start:'00:00',page:'fahrplan',alternative_page:'wetter',interval:300});
const intervalRanges = (item,rows) => {
  const groups=new Map();
  for(const day of [...item.days].sort((a,b)=>a-b)) {
    const end=rows.filter(other=>other.days.includes(day)&&other.start>item.start).map(other=>other.start).sort()[0]||'24:00';
    if(!groups.has(end))groups.set(end,[]);
    groups.get(end).push(weekdays[day]);
  }
  return [...groups].map(([end,days])=>`${days.join(', ')} · ${item.start}–${end}`).join('; ');
};

class EinkDisplayPanel extends HTMLElement {
  constructor() {
    super(); this.attachShadow({mode:'open'});
    this.displays = []; this.drafts = new Map(); this.tab = 'overview'; this.busy = false;
  }
  set hass(value) {
    this._hass = value;
    if (this.isConnected && !this.initialized && !this.loading) this.load();
  }
  connectedCallback() {
    this.unbind ||= bindUI(this.shadowRoot, event => this.handle(event));
    this.inputListener ||= event => {
      const target = event.target;
      if (target.name && Object.hasOwn(this.draft || {}, target.name)) {
        this.draft[target.name] = target.type === 'number' ? Number(target.value) : target.value;
        this.dirty();
      }
      if(target.id==='interval-page') this.offInterval();
      if(target.id==='tile-kind'&&this.editing?.kind==='tile'){this.editing.tile=this.newTile(target.value);this.paintTileEditor();}
      if(target.id==='interval-start'||target.closest('#interval-days')) this.intervalSummary();
      if(target.name==='page') this.offFallback();
    };
    this.shadowRoot.addEventListener('input', this.inputListener);
    this.shadowRoot.addEventListener('change', this.inputListener);
    if (this._hass && !this.initialized) this.load();
    this.timer = setInterval(() => { if (!this.busy && !document.hidden) this.preview(); }, 15000);
  }
  disconnectedCallback() {
    clearInterval(this.timer); this.unbind?.(); this.unbind = null;
    this.shadowRoot.removeEventListener('input', this.inputListener);
    this.shadowRoot.removeEventListener('change', this.inputListener);
  }
  get draft() { return this.drafts.get(this.selected?.id); }
  get changed() { return this.selected && JSON.stringify(this.draft) !== JSON.stringify(this.selected.settings); }
  async api(method, path, body) { return this._hass.callApi(method, 'eink_display/' + path, body); }
  async load() {
    this.loading = true;
    try {
      const result = await this.api('GET', 'displays');
      this.displays = result.displays;
      this.selected = this.displays.find(item => item.id === this.selected?.id) || this.displays[0];
      for (const display of this.displays) if (!this.drafts.has(display.id)) this.drafts.set(display.id, clone(display.settings));
      this.initialized = true; this.render(); await this.preview();
    } catch (error) { this.render(); this.message('Verbindung fehlgeschlagen: ' + (error.message || 'Bitte erneut laden.'), true); }
    finally { this.loading = false; }
  }
  dirty() {
    const save = this.shadowRoot.querySelector('[data-action="save"]');
    if (save) { save.disabled = this.busy || !this.changed; save.querySelector('span').textContent = this.changed ? 'Änderungen speichern' : 'Gespeichert'; }
  }
  offInterval() {
    const root=this.shadowRoot,page=root.getElementById('interval-page'),options=root.getElementById('interval-options');
    if(options) options.hidden=page.value==='off';
    const frequency=root.getElementById('interval-frequency'),alt=root.getElementById('interval-alternative');
    if(frequency) frequency.disabled=page.value==='off';
    if(alt){alt.disabled=page.value==='off';for(const option of alt.options)option.disabled=option.value===page.value;if(alt.value===page.value)alt.value='';}
  }
  offFallback() {
    const root=this.shadowRoot,off=this.draft.page==='off',options=root.getElementById('fallback-options');
    if(options)options.hidden=off;
    if(!off && !this.draft.slow_interval){this.draft.slow_interval=300;root.getElementById('slow_interval').value=300;}
    const alt=root.getElementById('alternative_page');
    if(alt){for(const option of alt.options)option.disabled=option.value===this.draft.page;if(alt.value===this.draft.page){alt.value='';this.draft.alternative_page='';}}
  }
  message(text, error=false) {
    const node = this.shadowRoot.querySelector('#message');
    if (node) node.innerHTML = text ? notice(text,{error}) : '';
  }
  date(value) { return value ? new Date(value).toLocaleString('de-DE',{timeZone:this._hass.config.time_zone}) : 'Noch nicht'; }
  paintPreview(result) {
    const img = this.shadowRoot.querySelector('#preview');
    if (img && result.preview && img.dataset.revision !== result.revision) {
      img.src = 'data:image/png;base64,' + result.preview; img.dataset.revision = result.revision;
    }
    const values = {rendered:this.date(result.last_render),confirmed:this.date(result.last_ack),seen:this.date(result.last_seen),active:pages[result.page] || '–',rule:result.schedule?.source || '–',refresh:result.page==='off'?'Keine – Display aus':result.next_refresh ? this.date(result.next_refresh*1000) : '–',battery:result.battery===null||result.battery===undefined?'Noch kein Messwert':result.battery+' %',batteryinfo:result.battery_warning||('Quelle: '+(result.battery_source||'Display')),warnings:(result.warnings || []).join(' ')};
    for(const name of ['refresh','resume']){const control=this.shadowRoot.querySelector('[data-action="'+name+'"]');if(control)control.disabled=this.busy||result.page==='off'||(name==='resume'&&!result.alternative_until);}
    for (const [id,value] of Object.entries(values)) { const node = this.shadowRoot.getElementById(id); if (node) node.textContent = value; }
  }
  async preview() {
    if (!this.selected || this.previewing) return;
    const id = this.selected.id; this.previewing = true;
    try {
      const result = await this.api('GET', `manage/${id}/preview`);
      if (this.selected?.id !== id) return;
      this.lastPreview = result; this.paintPreview(result);
    } catch (error) { this.message('Vorschau konnte nicht geladen werden: ' + (error.message || 'Verbindungsfehler'), true); }
    finally { this.previewing = false; }
  }
  entities(domain, selected=[]) {
    const ids = Array.isArray(selected) ? selected : [selected];
    const entries = Object.entries(this._hass.states).filter(([id]) => id.startsWith(domain + '.'));
    for (const id of ids.filter(Boolean)) if (!entries.some(([candidate]) => candidate === id)) entries.push([id,{attributes:{friendly_name:'Nicht verfügbar'}}]);
    return entries.sort(([a],[b]) => a.localeCompare(b)).map(([value,state]) => ({value,label:state.attributes.friendly_name || value,description:value}));
  }
  input(key,label,type='text',extra={}) { return field({id:key,name:key,label,type,value:this.draft[key],...extra}); }
  select(key,label,options,extra={}) { return selectField({id:key,name:key,label,value:this.draft[key],options,...extra}); }
  entitySelect(key,label,domain) {
    return this.sourceSelect({id:key,label,value:this.draft[key],setting:key,options:[{value:'',label:'Keine'},...this.entities(domain,this.draft[key])]});
  }
  sourceSelect({id,label,value,options,setting='',hint=''}) {
    const selected=options.find(option=>option.value===value);
    return '<div data-source-field="'+escape(id)+'" data-source-setting="'+escape(setting)+'">'+
      '<input type="hidden" id="'+escape(id)+'" value="'+escape(value)+'">'+
      combobox({id:id+'-search',label,selected:value,value:selected?.label||value,items:options,action:'source-select',placeholder:'Name oder Entitäts-ID eingeben …'})+
      (hint?'<p class="hint">'+escape(hint)+'</p>':'')+'</div>';
  }
  sourceSelectionError(scope=this.shadowRoot) {
    return [...scope.querySelectorAll('[data-source-field]')].some(wrapper=>{
      if(wrapper.closest('dialog')&&!wrapper.closest('dialog').open)return false;
      const value=wrapper.querySelector('input[type="hidden"]').value;
      const option=[...wrapper.querySelectorAll('[data-ui-option]')].find(item=>item.dataset.value===value);
      return wrapper.querySelector('[role="combobox"]').value!==option?.dataset.label;
    }) ? 'Bitte die Datenquelle aus der gefilterten Liste auswählen.' : '';
  }
  alternativeOptions() { return [{value:'',label:'Keine'},...pageOptions.filter(p=>p.value!=='off')]; }
  intervals(group) { return group === 'weekly' ? this.draft.weekly_schedule : this.draft.exception_schedule; }
  intervalSummary() {
    const root=this.shadowRoot,node=root.getElementById('interval-range');
    if(!node || this.editing?.kind!=='interval')return;
    const item={start:root.getElementById('interval-start').value,days:[...root.querySelectorAll('#interval-days input:checked')].map(e=>Number(e.value))};
    const rows=this.intervals(this.editing.group).filter((_,index)=>index!==this.editing.index);
    node.textContent=item.start&&item.days.length?'Zeitraum: '+intervalRanges(item,rows):'Startzeit und Wochentage wählen.';
  }
  planRows(group) {
    const rows=this.intervals(group);
    return rows.map((item,index)=>row({title:intervalRanges(item,rows),
      description:item.page==='off'?'Display aus · keine Aktualisierung':`${pages[item.page]} · alle ${item.interval/60} Minuten · Alternative: ${pages[item.alternative_page]||'keine'}`,trailing:
      iconButton({icon:'edit',label:'Intervall bearbeiten',action:'edit-interval',data:{group,index}})+
      iconButton({icon:'up',label:'Intervall nach oben',action:'move-interval',disabled:index===0,data:{group,index,direction:-1}})+
      iconButton({icon:'down',label:'Intervall nach unten',action:'move-interval',disabled:index===rows.length-1,data:{group,index,direction:1}})+
      iconButton({icon:'copy',label:'Intervall kopieren',action:'copy-interval',data:{group,index}})+
      iconButton({icon:'trash',label:'Intervall entfernen',action:'delete-interval',danger:true,data:{group,index}})
    })).join('')+button({label:'Intervall',icon:'add',action:'add-interval',data:{group}})+button({label:'Nach Zeit sortieren',action:'sort-intervals',data:{group},disabled:rows.length<2});
  }
  scheduleContent() {
    const s=this.draft;
    return section({id:'plan-mode',title:'Automatische Anzeige',content:row({title:'Wochenplan verwenden',description:'Hauptansicht, alternative Ansicht und Aktualisierung je Zeitintervall.',trailing:toggle({label:'Wochenplan verwenden',action:'schedule-toggle',checked:s.schedule_enabled,iconOnly:true})})})+
      section({id:'weekly',title:'Wochenplan',content:this.planRows('weekly')})+
      section({id:'exceptions',title:'Feiertage und Ferien',content:
        this.entitySelect('exception_calendar','Kalender für Feiertage und Ferien','calendar')+
        '<p class="hint">Ein Termin in diesem Kalender aktiviert die folgenden Startzeiten für den gesamten Tag. Vor der ersten Startzeit und an Tagen ohne Eintrag gilt der Wochenplan.</p>'+this.planRows('exception')})+
      notice('Display aus: einmal leeren, danach keine Bildaktualisierung und keine Tastenansicht bis zum nächsten aktiven Intervall. Das Gerät bleibt für den Zeitplan erreichbar.')+
      notice('Zeiten gelten in '+this._hass.config.time_zone+'. Nur die Startzeit wird eingestellt. Das Ende ist die nächste Startzeit am selben Wochentag, beim letzten Abschnitt 24:00 (Tagesende). Vor der ersten Startzeit gilt die Standardanzeige. Ein ganzer Tag beginnt bei 00:00. Gleiche Startzeiten am selben Tag sind nicht erlaubt. Die Sortierung verändert nur die Listenreihenfolge.')+
      section({id:'fallback',title:'Standardanzeige / manuelle Anzeige',content:
        this.select('page','Hauptansicht',pageOptions)+'<div id="fallback-options" class="fallback-options">'+
        this.select('alternative_page','Alternative Ansicht über Tasten',this.alternativeOptions())+
        this.input('slow_interval','Aktualisieren alle … Sekunden','number',{min:60,max:86400})+'</div>'});
  }
  trainContent() {
    return section({id:'train-page',title:'Fahrplananzeige gestalten',content:
      this.entitySelect('train_entity','VRN-Schulbahn-Entität','sensor')+
      this.input('train_title','Seitentitel','text',{maxLength:80})+
      this.input('font_size','Schriftgröße','number',{min:22,max:38})+
      this.input('train_max_connections','Maximale Verbindungen','number',{min:1,max:3})+
      row({title:'Gleise anzeigen',trailing:toggle({label:'Gleise anzeigen',action:'train-platforms',checked:this.draft.train_show_platforms,iconOnly:true})})+
      row({title:'Verspätungsgründe anzeigen',trailing:toggle({label:'Verspätungsgründe anzeigen',action:'train-messages',checked:this.draft.train_show_messages,iconOnly:true})})+
      '<p class="hint">Die Entität muss das Attribut display_trips liefern. Beobachtete Verbindungen und Datenabrufe werden weiterhin in der VRN-Schulbahn-Integration eingerichtet. Je nach Schriftgröße passen weniger Verbindungen auf das Display.</p>'})+
      section({id:'train-design-preview',title:'Entwurf als Displaybild',content:button({label:'Vorschau erzeugen',action:'train-preview'})+
        '<div id="train-preview-message" role="status">Vorschau ohne Speichern oder Umschalten des Displays.</div><img id="train-preview" alt="Fahrplanentwurf" width="800" height="480" hidden>'});
  }
  settingsContent() {
    return section({id:'battery-settings',title:'Akkuanzeige',content:
      this.entitySelect('battery_entity','Batteriesensor des Displays (optional)','sensor')+
      '<p class="hint">Ohne Auswahl wird der Wert der Empfängerfirmware verwendet. Alternativ einen Batteriesensor in Prozent (%) oder die Batteriespannung (V / mV) wählen. Spannungen werden näherungsweise in Prozent umgerechnet. Ohne Messwert steht unten rechts „– %“.</p>'+
      row({title:'Aktueller Akkustand',trailing:'<span id="battery">–</span>'})+'<p id="batteryinfo" role="status"></p>'})+
      section({id:'alternatives',title:'Tasten',content:
        this.input('alternative_duration','Zur Hauptansicht zurück nach … Sekunden','number',{min:60,max:3600})+
        '<p class="hint">Die alternative Ansicht wird pro Zeitintervall im Zeitplan gewählt. Weiße Tasten wechseln zwischen Hauptansicht und Alternative; die grüne Taste aktualisiert. Der nächste Programmwechsel beendet die alternative Anzeige. Im Modus Display aus sind diese Aktionen pausiert. Tastenbelegung ab Empfängerfirmware 0.3.0.</p>'})+
      section({id:'connection',title:'Display und Firmware',expanded:false,content:
        '<p class="hint">Für weniger Flackern die neue Empfänger-Konfiguration einmal in ESPHome installieren. Die Firmware ab 0.9.0 baut das Bild beim Start, beim Seitenwechsel und alle 30 Bildänderungen vollständig auf. Dazwischen nutzt sie Teilaktualisierungen.</p>' +
        this.input('base_url','Lokale Home-Assistant-Adresse','url',{hint:'Änderungen zuerst speichern und anschließend eine neue Empfänger-Konfiguration installieren.'}) +
        field({id:'wifi-ssid',label:'WLAN-Name (optional)',autocomplete:'off'}) +
        field({id:'wifi-password',label:'WLAN-Passwort (optional)',autocomplete:'new-password'}).replace('type="text"','type="password"') +
        '<p class="hint">WLAN-Angaben bleiben im Browser und werden nur in die heruntergeladene Datei eingesetzt. Ohne WLAN-Name werden die ESPHome-Secrets verwendet.</p>' +
        button({label:'Empfänger-Konfiguration herunterladen',action:'firmware'}) +
        '<p class="hint">Bei einem Update die YAML im bestehenden ESPHome-Gerät ersetzen und die WLAN-Daten beibehalten. Mit passendem OTA-Passwort ist die Installation über WLAN möglich, sonst per USB.</p>'});
  }
  weatherContent() {
    const s=this.draft;
    return section({id:'weather-page',title:'Aktuelle Wettermesswerte',content:
      this.entitySelect('weather_entity','Wetter-Entität für aktuelle Messwerte (optional)','weather') +
      '<p class="hint">Sensoren deiner Wetterstation oder aktuelle Werte einer Wetter-Entität. Messeinheiten kommen aus der gewählten Quelle. Die Auswahl der angezeigten Kacheln und ihre Reihenfolge legst du im Reiter Dashboard fest.</p>'}) +
      section({id:'weather-fields',title:'Messwerte und Reihenfolge',content:
        '<p class="hint">Im Fahrplan anzeigen: Einen Messwert für die Mitte der Fahrplan-Fußzeile markieren. Eine neue Auswahl ersetzt die bisherige; ohne Markierung bleibt die Mitte leer.</p>'+
        s.weather_fields.map((f,index)=>row({title:f.label,description:(f.entity||'Aus Wetter-Entität')+' · '+f.decimals+' Nachkommastellen',trailing:
          iconButton({icon:'edit',label:'Messwert bearbeiten',action:'edit-weather',data:{index}})+
          iconButton({icon:'up',label:'Messwert nach oben',action:'move-weather',disabled:index===0,data:{index,direction:-1}})+
          iconButton({icon:'down',label:'Messwert nach unten',action:'move-weather',disabled:index===s.weather_fields.length-1,data:{index,direction:1}})+
          iconButton({icon:'trash',label:'Messwert entfernen',action:'delete-weather',danger:true,data:{index}})})+
          '<div class="eink-footer-choice">'+toggle({label:f.label+' im Fahrplan anzeigen',action:'weather-train-footer',checked:!!f.train_footer,data:{index}})+'</div>').join('')+
        button({label:'Messwert hinzufügen',icon:'add',action:'add-weather',disabled:s.weather_fields.length>=6})+
        '<p class="hint">Bis zu sechs Werte. Mit dem Stift Messgröße, Beschriftung, Sensor und Nachkommastellen wählen. Ein nicht erreichbarer Sensor erscheint als „–“.</p>'})+
      section({id:'weather-design-preview',title:'Entwurf als Displaybild',content:
        '<p class="hint">Vorschau mit aktuellen HA-Daten, ohne den Entwurf zu speichern oder das Display umzuschalten.</p>'+button({label:'Vorschau erzeugen',action:'weather-preview'})+
        '<div id="weather-preview-message" role="status">Nach Änderungen die Vorschau neu erzeugen.</div><img id="weather-preview" alt="Dashboardentwurf" width="800" height="480" hidden>'})+
      notice('Im Zeitplan heißt diese Ansicht Dashboard. Sie zeigt die ausgewählten Kacheln mit aktuellen Messwerten.');
  }
  openWeather(index=null) {
    const item=index===null?{metric:'temperature',entity:'',label:'Temperatur',decimals:1}:this.draft.weather_fields[index];
    this.editing={kind:'weather',index};
    this.openEditor('Wettermesswert',selectField({id:'weather-metric',label:'Messgröße',value:item.metric,options:Object.entries(metrics).map(([value,label])=>({value,label}))})+
      field({id:'weather-label',label:'Beschriftung',value:item.label,maxLength:30})+
      this.sourceSelect({id:'weather-sensor',label:'Datenquelle',value:item.entity,options:[{value:'',label:'Aus Wetter-Entität'},...this.entities('sensor',item.entity).map(e=>({...e,label:e.label+' · '+e.value}))],hint:'Regen, Helligkeit und eigene Messwerte benötigen einen Sensor. Der Sensor liefert Wert und Einheit.'})+
      field({id:'weather-decimals',label:'Nachkommastellen',type:'number',value:item.decimals,min:0,max:2,step:1}));
  }
  tileLabel(tile) {
    return tile.label || this.draft.weather_fields.find(f=>f.id===tile.weather_id)?.label || tileKinds[tile.kind];
  }
  newTile(kind='meal',weatherId='') {
    const defaults={weather:['',''],meal:['Essen heute','meal'],dishwasher:['Spülmaschinendienst','dishwasher'],energy:['PV-Leistung','solar'],entity:['Hausstatus','home'],text:['Hinweis','info']};
    const [label,icon]=defaults[kind];
    return {kind,label,icon,weather_id:weatherId||this.draft.weather_fields[0]?.id||'',entity:kind==='dishwasher'?'input_select.spuelmaschine_dienst':'',attribute:'',value:'',unit:'',decimals:1};
  }
  dashboardContent() {
    const tiles=this.draft.dashboard_tiles;
    return section({id:'dashboard-page',title:'Dashboard gestalten',content:
      '<p class="hint">Bis zu sechs Kacheln mit Symbol und Wert, ohne Überschrift oder Kachelbeschriftungen. Werte starten gleich groß; zu breite Texte werden automatisch verkleinert. Die Liste bestimmt die Reihenfolge auf dem Display: von links nach rechts, dann die nächste Zeile. Wetterquellen bearbeitest du im Reiter Wetter.</p>'})+
      section({id:'dashboard-tiles',title:tiles.length+' / 6 Kacheln',content:
        tiles.map((tile,index)=>row({title:this.tileLabel(tile),description:tileKinds[tile.kind]+(tile.entity?' · '+tile.entity:tile.kind==='meal'?' · Essensplaner automatisch':''),trailing:
          iconButton({icon:'edit',label:'Kachel bearbeiten',action:'edit-tile',data:{index}})+
          iconButton({icon:'up',label:'Kachel nach oben',action:'move-tile',disabled:index===0,data:{index,direction:-1}})+
          iconButton({icon:'down',label:'Kachel nach unten',action:'move-tile',disabled:index===tiles.length-1,data:{index,direction:1}})+
          iconButton({icon:'trash',label:'Kachel entfernen',action:'delete-tile',danger:true,data:{index}})})).join('')+
        button({label:'Kachel hinzufügen',icon:'add',action:'add-tile',disabled:tiles.length>=6})})+
      section({id:'dashboard-design-preview',title:'Entwurf als Displaybild',content:
        button({label:'Vorschau erzeugen',action:'dashboard-preview'})+
        '<div id="dashboard-preview-message" role="status">Vorschau mit aktuellen HA-Daten, ohne den Entwurf zu speichern.</div><img id="dashboard-preview" alt="Dashboardentwurf" width="800" height="480" hidden>'});
  }
  tileEntities(kind,selected) {
    const domains=kind==='meal'||kind==='energy'?['sensor']:['sensor','binary_sensor','input_select','select','input_text','input_number','input_boolean','lock','cover','switch','light','weather'];
    let entries=Object.entries(this._hass.states).filter(([id,state])=>domains.includes(id.split('.')[0])&&(kind!=='meal'||Array.isArray(state.attributes.meals)));
    if(selected&&!entries.some(([id])=>id===selected))entries.push([selected,this._hass.states[selected]||{attributes:{friendly_name:'Nicht verfügbar'}}]);
    const priority=state=>kind==='energy'&&(['power','energy','battery'].includes(state.attributes.device_class)||['W','kW','Wh','kWh','%'].includes(state.attributes.unit_of_measurement))?0:1;
    return entries.sort(([a,sa],[b,sb])=>priority(sa)-priority(sb)||a.localeCompare(b)).map(([value,state])=>({value,label:(state.attributes.friendly_name||value)+' · '+value}));
  }
  openTile(index=null) {
    this.editing={kind:'tile',index,tile:index===null?this.newTile():clone(this.draft.dashboard_tiles[index])};
    this.paintTileEditor();
  }
  paintTileEditor() {
    const tile=this.editing.tile,weather=tile.kind==='weather';
    let content=selectField({id:'tile-kind',label:'Kachelart',value:tile.kind,options:Object.entries(tileKinds).map(([value,label])=>({value,label}))})+
      field({id:'tile-label',label:weather?'Name in der Konfiguration (leer = Messwert)':'Name in der Konfiguration',value:tile.label,maxLength:30})+
      selectField({id:'tile-icon',label:'Symbol',value:tile.icon,options:[...(weather?[{value:'',label:'Passend zum Wettermesswert'}]:[]),...Object.entries(tileIcons).map(([value,label])=>({value,label}))]});
    if(weather)content+=selectField({id:'tile-weather',label:'Wettermesswert',value:tile.weather_id,options:[{value:'',label:'Bitte wählen'},...this.draft.weather_fields.map(f=>({value:f.id,label:f.label}))]});
    else if(tile.kind==='text')content+=field({id:'tile-value',label:'Anzuzeigender Text',value:tile.value,maxLength:240});
    else {
      content+=this.sourceSelect({id:'tile-entity',label:'Datenquelle',value:tile.entity,options:[{value:'',label:tile.kind==='meal'?'Essensplaner automatisch erkennen':'Bitte wählen'},...this.tileEntities(tile.kind,tile.entity)]});
      if(tile.kind==='meal')content+='<p class="hint">Zeigt vor 13 Uhr das heutige Gericht und ab 13 Uhr das Gericht für morgen aus dem Essensplaner (HA-Ortszeit). Bei mehreren Essensplanern bitte die Quelle auswählen. Ist nichts eingetragen, erscheint „Nicht geplant“.</p>';
      if(tile.kind==='dishwasher')content+='<p class="hint">Die Person, die als Nächstes ausräumt – normalerweise aus input_select.spuelmaschine_dienst.</p>';
      if(['entity','energy'].includes(tile.kind))content+=
        field({id:'tile-attribute',label:'Attribut (optional)',value:tile.attribute,maxLength:120,hint:'Leer = Zustand der Entität. Für ein Attribut den Namen angeben, z. B. current_power oder power.value.'})+
        field({id:'tile-unit',label:'Einheit (optional)',value:tile.unit,maxLength:20,hint:'Leer = Einheit des Sensors; bei Attributen die passende Einheit selbst angeben. Werte werden nicht umgerechnet.'})+
        field({id:'tile-decimals',label:'Nachkommastellen',type:'number',value:tile.decimals,min:0,max:2,step:1})+
        '<p class="hint">Fenster, Türen und Schlösser erscheinen mit ihrem Status, z. B. „Offen“ oder „Verriegelt“. Alle Kacheln zeigen nur Werte an.</p>';
    }
    const current=this.shadowRoot.querySelector('#editor');if(current?.open)current.close();
    this.openEditor('Dashboardkachel',content);
  }
  readTileForm() {
    const root=this.shadowRoot,tile={...this.newTile(this.editing.tile.kind),...this.editing.tile};
    for(const [key,id] of Object.entries({label:'tile-label',icon:'tile-icon',weather_id:'tile-weather',entity:'tile-entity',attribute:'tile-attribute',unit:'tile-unit',value:'tile-value',decimals:'tile-decimals'})){
      const node=root.getElementById(id);if(node)tile[key]=key==='decimals'?Number(node.value):node.value.trim();
    }
    return tile;
  }
  overviewContent() {
    return section({id:'preview-section',title:'Display-Vorschau · 800 × 480',content:
      '<img id="preview" alt="Aktuelle Display-Vorschau" width="800" height="480">' +
      row({title:'Aktueller Inhalt',trailing:'<span id="active">–</span>'}) +
      row({title:'Aktive Regel',trailing:'<span id="rule">–</span>'}) +
      row({title:'Stand',trailing:'<span id="rendered">–</span>'}) +
      row({title:'Akkustand',trailing:'<span id="battery">–</span>'})+'<p id="batteryinfo" role="status"></p>'+
      row({title:'Nächste Aktualisierung',trailing:'<span id="refresh">–</span>'}) +
      '<div id="warnings" role="status"></div>' + button({label:'Jetzt aktualisieren',icon:'refresh',action:'refresh'}) + button({label:'Alternative Karte beenden',action:'resume'})}) +
      section({id:'device-status',title:'Verbindung',expanded:false,content:
        row({title:'Display zuletzt verbunden',trailing:'<span id="seen">–</span>'}) +
        row({title:'Bild vom Gerät bestätigt',trailing:'<span id="confirmed">–</span>'}) +
        '<p class="hint">Änderungen erreichen das Display nach etwa 15 Sekunden plus Übertragungs- und Panelzeit. Die Bestätigung meldet den ausgeführten Zeichenbefehl.</p>'});
  }
  render() {
    this.shadowRoot.innerHTML = `<style>${UI_CSS}
      :host{display:block;min-height:100vh;background:var(--primary-background-color,#fafafa)}
      .eink-shell{max-width:1000px;margin:16px auto;padding:0 12px}.eink-selector{padding:8px 16px 0}
      #preview,#weather-preview,#train-preview,#dashboard-preview{display:block;width:100%;height:auto;aspect-ratio:5/3;object-fit:contain;background:#fff;image-rendering:pixelated;border:1px solid var(--divider-color,#ddd)}
      #weather-preview[hidden],#train-preview[hidden],#dashboard-preview[hidden],.interval-options[hidden],.fallback-options[hidden]{display:none}
      #warnings{color:var(--error-color,#db4437)}.eink-editor-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}
      .eink-footer-choice{padding:4px 0 12px}.eink-footer-choice .toggle{max-width:100%;text-align:left}.eink-footer-choice .toggle span:last-child{white-space:normal;overflow-wrap:anywhere}
      @media(max-width:600px){.eink-shell{margin:8px auto;padding:0 8px}.eink-editor-grid{grid-template-columns:1fr}}
    </style>${panelHeader({title:'E-Ink Manager',dirty:this.changed,busy:this.busy,reload:false,save:!!this.selected})}
    <div class="eink-shell"><ha-card>${navigation({label:'E-Ink Manager',items:[{id:'overview',label:'Übersicht'},{id:'schedule',label:'Zeitplan'},{id:'train',label:'Fahrplan'},{id:'weather',label:'Wetter'},{id:'dashboard',label:'Dashboard'}],active:this.tab,help:false})}
    <div id="message" aria-live="polite"></div>
    ${!this.draft ? '<main>'+notice('Noch kein Display eingerichtet. Unter Einstellungen → Geräte & Dienste E-Ink Display Manager hinzufügen.')+button({label:'Erneut laden',action:'reload'})+'</main>' :
      '<div class="eink-selector">'+selectField({id:'device',label:'Display',value:this.selected.id,options:this.displays.map(d=>({value:d.id,label:d.name}))})+'</div><main>'+(
        this.tab==='settings' ? this.settingsContent() : this.tab==='schedule' ? this.scheduleContent() : this.tab==='weather' ? this.weatherContent() : this.tab==='dashboard' ? this.dashboardContent() : this.tab==='train' ? this.trainContent() : this.overviewContent())+
      versionInfo({frontend:VERSION,ui:UI_VERSION})+'</main>'}
    </ha-card></div><div id="dialogs"></div>`;
    this.shadowRoot.querySelector('#device')?.addEventListener('change',event=>{
      this.selected=this.displays.find(d=>d.id===event.target.value); this.lastPreview=null; this.render(); this.preview();
    });
    if(this.draft) this.offFallback();
    if(this.lastPreview) this.paintPreview(this.lastPreview);
  }
  openInterval(group,index=null,copy=false) {
    const item = index===null ? freshInterval() : clone(this.intervals(group)[index]);
    this.editing={kind:'interval',group,index:copy?null:index};
    this.openEditor('Zeitintervall',weekdayPicker({id:'interval-days',values:item.days})+
      '<div class="eink-editor-grid">'+field({id:'interval-start',label:'Startzeit',type:'time',value:item.start})+
      selectField({id:'interval-page',label:'Hauptansicht',value:item.page,options:pageOptions})+'</div><p id="interval-range" class="hint" aria-live="polite"></p><p class="hint">Das Ende ergibt sich automatisch aus der nächsten Startzeit je Wochentag, zuletzt bis 24:00.</p><div id="interval-options" class="interval-options">'+
      selectField({id:'interval-alternative',label:'Alternative Ansicht über Tasten',value:item.alternative_page,options:this.alternativeOptions()})+
      field({id:'interval-frequency',label:'Aktualisieren alle … Minuten',type:'number',value:item.interval?item.interval/60:5,min:1,max:1440,step:1})+'</div>');
  }
  openEditor(title,content) {
    this.shadowRoot.querySelector('#dialogs').innerHTML=dialog({id:'editor',title,content:content+'<div id="editor-error"></div>',actions:button({label:'Abbrechen',action:'cancel-editor'})+button({label:'Übernehmen',action:'commit-editor',variant:'primary'})});
    this.shadowRoot.querySelector('#editor').showModal(); this.offInterval(); this.intervalSummary();
  }
  commitEditor() {
    const root=this.shadowRoot, value=id=>root.getElementById(id).value;
    const checked=id=>[...root.getElementById(id).querySelectorAll('input[type="checkbox"]:checked')].map(e=>e.value);
    const editor=this.editing;
    const sourceError=this.sourceSelectionError(root.querySelector('#editor'));
    if(sourceError){root.querySelector('#editor-error').textContent=sourceError;return;}
    if(editor.kind==='interval') {
      const item={days:checked('interval-days').map(Number),start:value('interval-start'),page:value('interval-page'),alternative_page:value('interval-page')==='off'?'':value('interval-alternative'),interval:value('interval-page')==='off'?null:Number(value('interval-frequency'))*60};
      if(!item.days.length || !/^(?:[01]\d|2[0-3]):[0-5]\d$/.test(item.start) || (item.page!=='off'&&(!Number.isInteger(item.interval)||item.interval<60||item.interval>86400))) {
        root.getElementById('editor-error').innerHTML=notice('Tage, gültige Startzeit und Aktualisierung zwischen 1 und 1440 Minuten angeben.',{error:true}); return;
      }
      const rows=this.intervals(editor.group);
      if(rows.some((other,index)=>index!==editor.index&&other.start===item.start&&other.days.some(day=>item.days.includes(day)))) {
        root.getElementById('editor-error').innerHTML=notice('Diese Startzeit ist an mindestens einem gewählten Wochentag bereits vorhanden.',{error:true});return;
      }
      if(editor.index===null) rows.push(item); else rows[editor.index]=item;
    } else if(editor.kind==='weather') {
      const item={id:editor.index===null?'weather-'+Date.now()+'-'+Math.random().toString(36).slice(2,8):this.draft.weather_fields[editor.index].id,metric:value('weather-metric'),entity:value('weather-sensor'),label:value('weather-label').trim(),decimals:Number(value('weather-decimals')),train_footer:editor.index!==null&&!!this.draft.weather_fields[editor.index].train_footer};
      if(!item.label || !Number.isInteger(item.decimals) || item.decimals<0 || item.decimals>2 || (['precipitation','illuminance','custom'].includes(item.metric) && !item.entity)) {
        root.getElementById('editor-error').innerHTML=notice('Beschriftung und 0–2 Nachkommastellen angeben; Regen, Helligkeit und eigene Werte benötigen einen Sensor.',{error:true});return;
      }
      if(editor.index===null){this.draft.weather_fields.push(item);if(this.draft.dashboard_tiles.length<6)this.draft.dashboard_tiles.push(this.newTile('weather',item.id));}else this.draft.weather_fields[editor.index]=item;
    } else if(editor.kind==='tile') {
      const item=this.readTileForm();
      const fail=message=>{root.getElementById('editor-error').innerHTML=notice(message,{error:true});};
      if(editor.index===null&&this.draft.dashboard_tiles.length>=6)return fail('Höchstens sechs Kacheln sind möglich.');
      if(item.kind==='weather'){
        if(!this.draft.weather_fields.some(f=>f.id===item.weather_id))return fail('Bitte einen Wettermesswert wählen.');
        if(this.draft.dashboard_tiles.some((t,i)=>i!==editor.index&&t.kind==='weather'&&t.weather_id===item.weather_id))return fail('Dieser Wettermesswert ist bereits auf dem Dashboard.');
      } else if(!item.label.trim()||!item.icon)return fail('Beschriftung und Symbol wählen.');
      if(['entity','energy','dishwasher'].includes(item.kind)&&!item.entity)return fail('Bitte eine Datenquelle wählen.');
      if(item.kind==='text'&&!item.value.trim())return fail('Bitte einen Text eingeben.');
      if(!Number.isInteger(item.decimals)||item.decimals<0||item.decimals>2)return fail('Nachkommastellen: 0 bis 2.');
      if(item.attribute&&!/^[a-zA-Z0-9_]+(?:\.[a-zA-Z0-9_]+)*$/.test(item.attribute))return fail('Attribut als Name oder Pfad wie power.value angeben.');
      if(editor.index===null)this.draft.dashboard_tiles.push(item);else this.draft.dashboard_tiles[editor.index]=item;
    }
    root.querySelector('#editor').close(); this.render();
  }
  handle({action,data,checked,value,element}) {
    if(this.busy) return;
    if(action==='source-select'){const wrapper=element.closest('[data-source-field]');this.shadowRoot.getElementById(wrapper.dataset.sourceField).value=value;if(wrapper.dataset.sourceSetting){this.draft[wrapper.dataset.sourceSetting]=value;this.dirty();}return;}
    if(action==='menu') return this.dispatchEvent(new CustomEvent('hass-toggle-menu',{bubbles:true,composed:true}));
    if(action==='navigate') {this.tab=data.page;this.render();this.preview();return;}
    if(action==='schedule-toggle') {this.draft.schedule_enabled=checked;this.render();return;}
    if(action==='train-platforms'){this.draft.train_show_platforms=checked;this.dirty();return;}
    if(action==='train-messages'){this.draft.train_show_messages=checked;this.dirty();return;}
    if(action==='weather-train-footer') {this.draft.weather_fields.forEach((field,index)=>field.train_footer=checked&&index===Number(data.index));this.render();return;}
    if(action==='add-weather') return this.openWeather();
    if(action==='edit-weather') return this.openWeather(Number(data.index));
    if(action==='delete-weather') {const [removed]=this.draft.weather_fields.splice(Number(data.index),1);this.draft.dashboard_tiles=this.draft.dashboard_tiles.filter(t=>t.kind!=='weather'||t.weather_id!==removed.id);this.render();return;}
    if(action==='move-weather') {const index=Number(data.index),target=index+Number(data.direction),fields=this.draft.weather_fields;if(target>=0&&target<fields.length){const [f]=fields.splice(index,1);fields.splice(target,0,f);}this.render();return;}
    if(action==='add-tile') {if(this.draft.dashboard_tiles.length<6)this.openTile();return;}
    if(action==='edit-tile') return this.openTile(Number(data.index));
    if(action==='delete-tile'){this.draft.dashboard_tiles.splice(Number(data.index),1);this.render();return;}
    if(action==='move-tile'){const rows=this.draft.dashboard_tiles,index=Number(data.index),target=index+Number(data.direction);if(target>=0&&target<rows.length){const [tile]=rows.splice(index,1);rows.splice(target,0,tile);}this.render();return;}
    if(action==='add-interval') return this.openInterval(data.group);
    if(action==='edit-interval' || action==='copy-interval') return this.openInterval(data.group,Number(data.index),action==='copy-interval');
    if(action==='delete-interval') {this.intervals(data.group).splice(Number(data.index),1);this.render();return;}
    if(action==='move-interval'){const rows=this.intervals(data.group),index=Number(data.index),target=index+Number(data.direction);if(target>=0&&target<rows.length){const [item]=rows.splice(index,1);rows.splice(target,0,item);}this.render();return;}
    if(action==='sort-intervals'){this.intervals(data.group).sort((a,b)=>Math.min(...a.days)-Math.min(...b.days)||a.start.localeCompare(b.start));this.render();return;}
    if(action==='commit-editor') return this.commitEditor();
    if(action==='cancel-editor') return this.shadowRoot.querySelector('#editor').close();
    if(action==='reload') return this.load();
    if(['save','refresh','firmware','weather-preview','train-preview','dashboard-preview','resume'].includes(action)) return this.action(action);
  }
  async action(name) {
    if(this.busy || !this.selected) return;
    if(['save','weather-preview','train-preview','dashboard-preview'].includes(name)){const error=this.sourceSelectionError();if(error){this.message(error,true);return;}}
    if(name==='firmware' && this.changed) {this.message('Bitte die Änderungen zuerst speichern.',true);return;}
    this.busy=true; const id=this.selected.id;
    const controls=[...this.shadowRoot.querySelectorAll('button,input,select,textarea')].map(node=>[node,node.disabled]);
    controls.forEach(([node])=>node.disabled=true);
    try {
      if(name==='save') {
        const settings=clone(this.draft);
        const result=await this.api('POST',`manage/${id}/settings`,settings);
        this.selected.settings=clone(result.settings || settings);
        this.drafts.set(id,clone(this.selected.settings));
        this.message('Gespeichert. Das Display übernimmt die Änderung beim nächsten Statusabruf.');
      } else if(['weather-preview','train-preview','dashboard-preview'].includes(name)) {
        const prefix=name.split('-')[0];
        const result=await this.api('POST',`manage/${id}/${prefix}_preview`,clone(this.draft));
        const img=this.shadowRoot.getElementById(prefix+'-preview');
        if(img){img.src='data:image/png;base64,'+result.preview;img.hidden=false;this.shadowRoot.getElementById(prefix+'-preview-message').textContent=(result.warnings||[]).join(' ')||'Vorschau des aktuellen Entwurfs. Nach Änderungen bitte erneut erzeugen.';}
      } else if(name==='resume') {
        const result=await this.api('POST',`manage/${id}/resume`);this.lastPreview=result;this.paintPreview(result);this.message('Alternative Anzeige beendet.');
      } else if(name==='refresh') {
        const result=await this.api('POST',`manage/${id}/refresh`);this.lastPreview=result;this.paintPreview(result);
        this.message(result.page==='off'?'Display aus – keine Aktualisierung.':'Anzeige aktualisiert.');
      } else if(name==='firmware') {
        const result=await this.api('GET',`manage/${id}/firmware`);
        const ssid=this.shadowRoot.querySelector('#wifi-ssid').value,password=this.shadowRoot.querySelector('#wifi-password').value;
        let yaml=result.yaml;
        if(ssid) yaml=yaml.replace('!secret wifi_ssid',JSON.stringify(ssid)).replace('!secret wifi_password',JSON.stringify(password));
        const url=URL.createObjectURL(new Blob([yaml],{type:'application/yaml'})),link=document.createElement('a');
        link.href=url;link.download='eink-'+id.toLowerCase().slice(-10)+'.yaml';link.click();setTimeout(()=>URL.revokeObjectURL(url),10000);
        this.shadowRoot.querySelector('#wifi-password').value='';this.message('Empfänger-Konfiguration heruntergeladen.');
      }
      await this.preview();
    } catch(error) {this.message(error.message || error.body?.message || 'Aktion fehlgeschlagen.',true);}
    finally {this.busy=false;controls.forEach(([node,disabled])=>node.disabled=disabled);this.dirty();if(this.lastPreview)this.paintPreview(this.lastPreview);}
  }
}
if(!customElements.get('eink-display-panel')) customElements.define('eink-display-panel',EinkDisplayPanel);
