import {UI_CSS, UI_VERSION, navigation, section, row, iconButton, button, toggle, field, selectField, weekdayPicker, dialog, notice, versionInfo, panelHeader, bindUI, escapeHtml as escape} from './family-ui/1.18.1/family-ui.js';

const VERSION = '0.6.0';
const pages = {fahrplan:'Fahrplan', wetter:'Wetter', off:'Display aus'};
const metrics = {temperature:'Temperatur',apparent_temperature:'Gefühlt',humidity:'Luftfeuchte',wind_speed:'Wind',wind_gust_speed:'Windböen',wind_bearing:'Windrichtung',pressure:'Luftdruck',precipitation:'Regen',uv_index:'UV-Index',illuminance:'Helligkeit',custom:'Eigener Messwert'};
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
    return this.select(key,label,[{value:'',label:'Keine'},...this.entities(domain,this.draft[key]).map(e=>({...e,label:e.label+' · '+e.value}))]);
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
      section({id:'connection',title:'Display einmalig verbinden',expanded:false,content:
        '<p class="hint">Die Empfänger-Konfiguration einmal in ESPHome installieren. Inhalte und Zeitplan werden anschließend hier geändert.</p>' +
        this.input('base_url','Lokale Home-Assistant-Adresse','url',{hint:'Änderungen zuerst speichern und anschließend eine neue Empfänger-Konfiguration installieren.'}) +
        field({id:'wifi-ssid',label:'WLAN-Name (optional)',autocomplete:'off'}) +
        field({id:'wifi-password',label:'WLAN-Passwort (optional)',autocomplete:'new-password'}).replace('type="text"','type="password"') +
        '<p class="hint">WLAN-Angaben bleiben im Browser und werden nur in die heruntergeladene Datei eingesetzt. Ohne WLAN-Name werden die ESPHome-Secrets verwendet.</p>' +
        button({label:'Empfänger-Konfiguration herunterladen',action:'firmware'}) +
        '<p class="hint">Beim ersten Wechsel per USB installieren. Eine drahtlose Installation benötigt das bisherige OTA-Passwort.</p>'});
  }
  weatherContent() {
    const s=this.draft;
    return section({id:'weather-page',title:'Wetterseite gestalten',content:
      this.input('weather_title','Seitentitel','text',{maxLength:80}) +
      this.select('weather_layout','Layout',[{value:'hero',label:'Erster Messwert groß'},{value:'grid',label:'Gleichmäßiges Raster'}]) +
      this.entitySelect('weather_entity','Wetterzustand und Vorhersage (optional)','weather') +
      this.input('weather_forecast_days','Vorhersagetage (0 = aus)','number',{min:0,max:3,step:1}) +
      row({title:'Wetterzustand anzeigen',trailing:toggle({label:'Wetterzustand anzeigen',action:'weather-condition',checked:s.weather_show_condition,iconOnly:true})}) +
      '<p class="hint">Deine Wetterstation kann alle aktuellen Werte liefern, auch ohne Wetter-Entität. Die Vorhersage benötigt eine Wetter-Entität mit Tagesvorhersagen. Messeinheiten werden aus der jeweiligen Quelle übernommen.</p>'}) +
      section({id:'weather-fields',title:'Messwerte und Reihenfolge',content:
        '<p class="hint">Im Fahrplan anzeigen: Einen Messwert für die Mitte der Fahrplan-Fußzeile markieren. Eine neue Auswahl ersetzt die bisherige; ohne Markierung bleibt die Mitte leer.</p>'+
        s.weather_fields.map((f,index)=>row({title:f.label,description:(f.entity||'Aus Wetter-Entität')+' · '+f.decimals+' Nachkommastellen',trailing:
          iconButton({icon:'edit',label:'Messwert bearbeiten',action:'edit-weather',data:{index}})+
          iconButton({icon:'up',label:'Messwert nach oben',action:'move-weather',disabled:index===0,data:{index,direction:-1}})+
          iconButton({icon:'down',label:'Messwert nach unten',action:'move-weather',disabled:index===s.weather_fields.length-1,data:{index,direction:1}})+
          iconButton({icon:'trash',label:'Messwert entfernen',action:'delete-weather',disabled:s.weather_fields.length===1,danger:true,data:{index}})})+
          '<div class="eink-footer-choice">'+toggle({label:f.label+' im Fahrplan anzeigen',action:'weather-train-footer',checked:!!f.train_footer,data:{index}})+'</div>').join('')+
        button({label:'Messwert hinzufügen',icon:'add',action:'add-weather',disabled:s.weather_fields.length>=6})+
        '<p class="hint">Bis zu sechs Werte. Mit dem Stift Messgröße, Beschriftung, Sensor und Nachkommastellen wählen. Ein nicht erreichbarer Sensor erscheint als „–“.</p>'})+
      section({id:'weather-design-preview',title:'Entwurf als Displaybild',content:
        '<p class="hint">Vorschau mit aktuellen HA-Daten, ohne den Entwurf zu speichern oder das Display umzuschalten.</p>'+button({label:'Vorschau erzeugen',action:'weather-preview'})+
        '<div id="weather-preview-message" role="status">Nach Änderungen die Vorschau neu erzeugen.</div><img id="weather-preview" alt="Wetterentwurf" width="800" height="480" hidden>'})+
      notice('Mit Änderungen speichern wird die Wetterseite übernommen. Im Zeitplan als Inhalt Wetter auswählen oder dort als alternative Ansicht festlegen.');
  }
  openWeather(index=null) {
    const item=index===null?{metric:'temperature',entity:'',label:'Temperatur',decimals:1}:this.draft.weather_fields[index];
    this.editing={kind:'weather',index};
    this.openEditor('Wettermesswert',selectField({id:'weather-metric',label:'Messgröße',value:item.metric,options:Object.entries(metrics).map(([value,label])=>({value,label}))})+
      field({id:'weather-label',label:'Beschriftung',value:item.label,maxLength:30})+
      selectField({id:'weather-sensor',label:'Datenquelle',value:item.entity,options:[{value:'',label:'Aus Wetter-Entität'},...this.entities('sensor',item.entity).map(e=>({...e,label:e.label+' · '+e.value}))],hint:'Regen, Helligkeit und eigene Messwerte benötigen einen Sensor. Der Sensor liefert Wert und Einheit.'})+
      field({id:'weather-decimals',label:'Nachkommastellen',type:'number',value:item.decimals,min:0,max:2,step:1}));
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
      #preview,#weather-preview,#train-preview{display:block;width:100%;height:auto;aspect-ratio:5/3;object-fit:contain;background:#fff;image-rendering:pixelated;border:1px solid var(--divider-color,#ddd)}
      #weather-preview[hidden],#train-preview[hidden],.interval-options[hidden],.fallback-options[hidden]{display:none}
      #warnings{color:var(--error-color,#db4437)}.eink-editor-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}
      .eink-footer-choice{padding:4px 0 12px}.eink-footer-choice .toggle{max-width:100%;text-align:left}.eink-footer-choice .toggle span:last-child{white-space:normal;overflow-wrap:anywhere}
      @media(max-width:600px){.eink-shell{margin:8px auto;padding:0 8px}.eink-editor-grid{grid-template-columns:1fr}}
    </style>${panelHeader({title:'E-Ink Manager',dirty:this.changed,busy:this.busy,reload:false,save:!!this.selected})}
    <div class="eink-shell"><ha-card>${navigation({label:'E-Ink Manager',items:[{id:'overview',label:'Übersicht'},{id:'schedule',label:'Zeitplan'},{id:'train',label:'Fahrplan'},{id:'weather',label:'Wetter'}],active:this.tab,help:false})}
    <div id="message" aria-live="polite"></div>
    ${!this.draft ? '<main>'+notice('Noch kein Display eingerichtet. Unter Einstellungen → Geräte & Dienste E-Ink Display Manager hinzufügen.')+button({label:'Erneut laden',action:'reload'})+'</main>' :
      '<div class="eink-selector">'+selectField({id:'device',label:'Display',value:this.selected.id,options:this.displays.map(d=>({value:d.id,label:d.name}))})+'</div><main>'+(
        this.tab==='settings' ? this.settingsContent() : this.tab==='schedule' ? this.scheduleContent() : this.tab==='weather' ? this.weatherContent() : this.tab==='train' ? this.trainContent() : this.overviewContent())+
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
      const item={metric:value('weather-metric'),entity:value('weather-sensor'),label:value('weather-label').trim(),decimals:Number(value('weather-decimals')),train_footer:editor.index!==null&&!!this.draft.weather_fields[editor.index].train_footer};
      if(!item.label || !Number.isInteger(item.decimals) || item.decimals<0 || item.decimals>2 || (['precipitation','illuminance','custom'].includes(item.metric) && !item.entity)) {
        root.getElementById('editor-error').innerHTML=notice('Beschriftung und 0–2 Nachkommastellen angeben; Regen, Helligkeit und eigene Werte benötigen einen Sensor.',{error:true});return;
      }
      if(editor.index===null) this.draft.weather_fields.push(item);else this.draft.weather_fields[editor.index]=item;
    }
    root.querySelector('#editor').close(); this.render();
  }
  handle({action,data,checked,value}) {
    if(this.busy) return;
    if(action==='menu') return this.dispatchEvent(new CustomEvent('hass-toggle-menu',{bubbles:true,composed:true}));
    if(action==='navigate') {this.tab=data.page;this.render();this.preview();return;}
    if(action==='schedule-toggle') {this.draft.schedule_enabled=checked;this.render();return;}
    if(action==='train-platforms'){this.draft.train_show_platforms=checked;this.dirty();return;}
    if(action==='train-messages'){this.draft.train_show_messages=checked;this.dirty();return;}
    if(action==='weather-condition') {this.draft.weather_show_condition=checked;this.dirty();return;}
    if(action==='weather-train-footer') {this.draft.weather_fields.forEach((field,index)=>field.train_footer=checked&&index===Number(data.index));this.render();return;}
    if(action==='add-weather') return this.openWeather();
    if(action==='edit-weather') return this.openWeather(Number(data.index));
    if(action==='delete-weather') {if(this.draft.weather_fields.length>1)this.draft.weather_fields.splice(Number(data.index),1);this.render();return;}
    if(action==='move-weather') {const index=Number(data.index),target=index+Number(data.direction),fields=this.draft.weather_fields;if(target>=0&&target<fields.length){const [f]=fields.splice(index,1);fields.splice(target,0,f);}this.render();return;}
    if(action==='add-interval') return this.openInterval(data.group);
    if(action==='edit-interval' || action==='copy-interval') return this.openInterval(data.group,Number(data.index),action==='copy-interval');
    if(action==='delete-interval') {this.intervals(data.group).splice(Number(data.index),1);this.render();return;}
    if(action==='move-interval'){const rows=this.intervals(data.group),index=Number(data.index),target=index+Number(data.direction);if(target>=0&&target<rows.length){const [item]=rows.splice(index,1);rows.splice(target,0,item);}this.render();return;}
    if(action==='sort-intervals'){this.intervals(data.group).sort((a,b)=>Math.min(...a.days)-Math.min(...b.days)||a.start.localeCompare(b.start));this.render();return;}
    if(action==='commit-editor') return this.commitEditor();
    if(action==='cancel-editor') return this.shadowRoot.querySelector('#editor').close();
    if(action==='reload') return this.load();
    if(['save','refresh','firmware','weather-preview','train-preview','resume'].includes(action)) return this.action(action);
  }
  async action(name) {
    if(this.busy || !this.selected) return;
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
      } else if(name==='weather-preview'||name==='train-preview') {
        const prefix=name==='weather-preview'?'weather':'train';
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
