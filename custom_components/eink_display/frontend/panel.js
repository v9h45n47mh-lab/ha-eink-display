import {UI_CSS, UI_VERSION, navigation, section, row, iconButton, button, toggle, field, selectField, textareaField, weekdayPicker, multiSelect, dialog, notice, versionInfo, panelHeader, bindUI, escapeHtml as escape} from './family-ui/1.18.1/family-ui.js';

const VERSION = '0.3.0';
const pages = {fahrplan:'Fahrplan', wetter:'Wetter', kalender:'Kalender', text:'Text', auto:'Seitenwechsel', off:'Display aus'};
const metrics = {temperature:'Temperatur',apparent_temperature:'Gefühlt',humidity:'Luftfeuchte',wind_speed:'Wind',wind_gust_speed:'Windböen',wind_bearing:'Windrichtung',pressure:'Luftdruck',precipitation:'Regen',uv_index:'UV-Index',illuminance:'Helligkeit',custom:'Eigener Messwert'};
const weekdays = ['Mo','Di','Mi','Do','Fr','Sa','So'];
const clone = value => JSON.parse(JSON.stringify(value));
const pageOptions = Object.entries(pages).map(([value,label]) => ({value,label}));
const freshInterval = () => ({days:[0,1,2,3,4,5,6],start:'00:00',end:'23:59',page:'fahrplan',interval:300});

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
    const page=this.shadowRoot.getElementById('interval-page'),frequency=this.shadowRoot.getElementById('interval-frequency');
    if(frequency) frequency.disabled=page?.value==='off';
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
    const values = {rendered:this.date(result.last_render),confirmed:this.date(result.last_ack),seen:this.date(result.last_seen),active:pages[result.page] || '–',rule:result.schedule?.source || '–',refresh:result.next_refresh ? this.date(result.next_refresh*1000) : '–',warnings:(result.warnings || []).join(' ')};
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
  intervals(group) { return group === 'weekly' ? this.draft.weekly_schedule : this.draft.calendar_rules[Number(group)].intervals; }
  planRows(group) {
    const rows = this.intervals(group);
    return rows.map((item,index) => row({title:`${item.days.map(day=>weekdays[day]).join(', ')} · ${item.start}–${item.end}`,
      description:item.page==='off'?'Display aus · Anzeige bleibt leer':`${pages[item.page]} · alle ${item.interval/60} Minuten`,trailing:
      iconButton({icon:'edit',label:'Intervall bearbeiten',action:'edit-interval',data:{group,index}}) +
      iconButton({icon:'copy',label:'Intervall kopieren',action:'copy-interval',data:{group,index}}) +
      iconButton({icon:'trash',label:'Intervall entfernen',action:'delete-interval',danger:true,data:{group,index}})
    })).join('') + button({label:'Intervall',icon:'add',action:'add-interval',data:{group}});
  }
  scheduleContent() {
    const s = this.draft;
    return section({id:'plan-mode',title:'Automatische Anzeige',content:row({title:'Wochenplan verwenden',description:'Inhalt und Aktualisierung nach Wochentag und Uhrzeit.',trailing:toggle({label:'Wochenplan verwenden',action:'schedule-toggle',checked:s.schedule_enabled,iconOnly:true})})}) +
      section({id:'weekly',title:'Wochenplan',content:this.planRows('weekly')}) +
      section({id:'exceptions',title:'Feiertage und Ferien',content:
        '<p class="hint">Ein Termin im ausgewählten Kalender aktiviert die Regel für den ganzen Tag. Die erste passende Kalenderregel hat Vorrang; außerhalb ihrer Intervalle gilt der Wochenplan.</p>' +
        s.calendar_rules.map((rule,index) => section({id:'calendar-rule-'+index,title:rule.name,trailing:
          iconButton({icon:'edit',label:'Kalenderregel bearbeiten',action:'edit-rule',data:{index}}) +
          iconButton({icon:'up',label:'Kalenderregel nach oben',action:'move-rule',disabled:index===0,data:{index,direction:-1}}) +
          iconButton({icon:'down',label:'Kalenderregel nach unten',action:'move-rule',disabled:index===s.calendar_rules.length-1,data:{index,direction:1}}) +
          iconButton({icon:'trash',label:'Kalenderregel entfernen',action:'delete-rule',danger:true,data:{index}}),
          content:`<p class="hint">${escape(rule.calendars.join(', '))}${rule.match ? ' · Titel enthält „'+escape(rule.match)+'“' : ' · alle Termine'}</p>`+this.planRows(String(index))})).join('') +
        button({label:'Kalenderregel',icon:'add',action:'add-rule'})}) +
      notice('Display aus leert das Panel einschließlich Fußzeile. Es bleibt erreichbar und zeigt zum nächsten aktiven Intervall wieder Inhalt. ') +
      notice('Zeiten gelten in '+this._hass.config.time_zone+'. Beginn inklusive, Ende exklusive; 23:59 bedeutet bis Tagesende. Über Nacht zwei Intervalle anlegen. Überschneidungen innerhalb eines Plans werden beim Speichern abgewiesen.') +
      section({id:'fallback',title:'Außerhalb der Intervalle / manuelle Anzeige',content:
        this.select('page','Standardinhalt',pageOptions) + this.input('slow_interval','Aktualisieren alle … Sekunden','number',{min:60,max:86400}) +
        '<p class="hint">Diese Anzeige gilt bei Lücken im Wochenplan oder ausgeschaltetem Wochenplan. Bildintervalle verändern die Datenabrufe der VRN-Integration nicht.</p>'});
  }
  settingsContent() {
    const s=this.draft;
    return section({id:'sources',title:'Inhalte und Datenquellen',content:
      this.entitySelect('train_entity','Fahrplan','sensor') + '<p class="hint">VRN Schulbahn mit dem Attribut display_trips.</p>' +
      multiSelect({id:'agenda-calendars',label:'Kalender für die Agenda',items:this.entities('calendar',s.calendar_entities),values:s.calendar_entities,action:'agenda-calendars'}) +
      this.input('text_title','Titel der Textseite','text',{maxLength:80}) +
      textareaField({id:'text',name:'text',label:'Freier Text',value:s.text,maxLength:3000,rows:6})}) +
      section({id:'appearance',title:'Darstellung',content:this.input('font_size','Schriftgröße','number',{min:22,max:38}) +
        this.input('rotation_interval','Seitenwechsel alle … Sekunden','number',{min:60,max:86400,hint:'Beim Inhalt Seitenwechsel wechseln alle konfigurierten Inhalte automatisch.'})}) +
      section({id:'alternatives',title:'Alternative Karten und Tasten',content:
        multiSelect({id:'alternative-pages',label:'Karten für die weißen Tasten',items:pageOptions.filter(p=>!['auto','off'].includes(p.value)),values:s.alternative_pages,action:'alternative-pages'}) +
        this.input('alternative_duration','Zur geplanten Anzeige zurück nach … Sekunden','number',{min:60,max:3600}) +
        '<p class="hint">Weiße Tasten: vorherige / nächste ausgewählte Karte. Grüne Taste: aktuelle Anzeige aktualisieren. Spätestens beim nächsten Zeitfenster endet die alternative Anzeige. Wetter im Reiter Wetter konfigurieren; Fahrplan, Agenda und Text unter Inhalte und Datenquellen. Für die neue Tastenbelegung und Batterieanzeige die Empfänger-Konfiguration aus 0.3.0 installieren.</p>'}) +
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
        s.weather_fields.map((f,index)=>row({title:f.label,description:(f.entity||'Aus Wetter-Entität')+' · '+f.decimals+' Nachkommastellen',trailing:
          iconButton({icon:'edit',label:'Messwert bearbeiten',action:'edit-weather',data:{index}})+
          iconButton({icon:'up',label:'Messwert nach oben',action:'move-weather',disabled:index===0,data:{index,direction:-1}})+
          iconButton({icon:'down',label:'Messwert nach unten',action:'move-weather',disabled:index===s.weather_fields.length-1,data:{index,direction:1}})+
          iconButton({icon:'trash',label:'Messwert entfernen',action:'delete-weather',disabled:s.weather_fields.length===1,danger:true,data:{index}})})).join('')+
        button({label:'Messwert hinzufügen',icon:'add',action:'add-weather',disabled:s.weather_fields.length>=6})+
        '<p class="hint">Bis zu sechs Werte. Mit dem Stift Messgröße, Beschriftung, Sensor und Nachkommastellen wählen. Ein nicht erreichbarer Sensor erscheint als „–“.</p>'})+
      section({id:'weather-design-preview',title:'Entwurf als Displaybild',content:
        '<p class="hint">Vorschau mit aktuellen HA-Daten, ohne den Entwurf zu speichern oder das Display umzuschalten.</p>'+button({label:'Vorschau erzeugen',action:'weather-preview'})+
        '<div id="weather-preview-message" role="status">Nach Änderungen die Vorschau neu erzeugen.</div><img id="weather-preview" alt="Wetterentwurf" width="800" height="480" hidden>'})+
      notice('Mit Änderungen speichern wird die Wetterseite übernommen. Im Zeitplan als Inhalt Wetter auswählen oder unter Einstellungen als alternative Karte aktivieren.');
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
      #preview,#weather-preview{display:block;width:100%;height:auto;aspect-ratio:5/3;object-fit:contain;background:#fff;image-rendering:pixelated;border:1px solid var(--divider-color,#ddd)}
      #weather-preview[hidden]{display:none}
      #warnings{color:var(--error-color,#db4437)}.eink-editor-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}
      @media(max-width:600px){.eink-shell{margin:8px auto;padding:0 8px}.eink-editor-grid{grid-template-columns:1fr}}
    </style>${panelHeader({title:'E-Ink Manager',dirty:this.changed,busy:this.busy,reload:false,save:!!this.selected})}
    <div class="eink-shell"><ha-card>${navigation({label:'E-Ink Manager',items:[{id:'overview',label:'Übersicht'},{id:'schedule',label:'Zeitplan'},{id:'weather',label:'Wetter'}],active:this.tab,help:false})}
    <div id="message" aria-live="polite"></div>
    ${!this.draft ? '<main>'+notice('Noch kein Display eingerichtet. Unter Einstellungen → Geräte & Dienste E-Ink Display Manager hinzufügen.')+button({label:'Erneut laden',action:'reload'})+'</main>' :
      '<div class="eink-selector">'+selectField({id:'device',label:'Display',value:this.selected.id,options:this.displays.map(d=>({value:d.id,label:d.name}))})+'</div><main>'+(
        this.tab==='settings' ? this.settingsContent() : this.tab==='schedule' ? this.scheduleContent() : this.tab==='weather' ? this.weatherContent() : this.overviewContent())+
      versionInfo({frontend:VERSION,ui:UI_VERSION})+'</main>'}
    </ha-card></div><div id="dialogs"></div>`;
    this.shadowRoot.querySelector('#device')?.addEventListener('change',event=>{
      this.selected=this.displays.find(d=>d.id===event.target.value); this.lastPreview=null; this.render(); this.preview();
    });
    if(this.lastPreview) this.paintPreview(this.lastPreview);
  }
  openInterval(group,index=null,copy=false) {
    const item = index===null ? freshInterval() : clone(this.intervals(group)[index]);
    this.editing={kind:'interval',group,index:copy?null:index};
    this.openEditor('Zeitintervall',weekdayPicker({id:'interval-days',values:item.days})+
      '<div class="eink-editor-grid">'+field({id:'interval-start',label:'Von',type:'time',value:item.start})+
      field({id:'interval-end',label:'Bis',type:'time',value:item.end,hint:'23:59 = bis Tagesende'})+
      selectField({id:'interval-page',label:'Inhalt',value:item.page,options:pageOptions})+
      field({id:'interval-frequency',label:'Aktualisieren alle … Minuten',type:'number',value:item.interval/60,min:1,max:1440,step:1})+'</div>');
  }
  openRule(index=null) {
    const rule=index===null?{name:'Feiertage / Ferien',calendars:[],match:''}:this.draft.calendar_rules[index];
    this.editing={kind:'rule',index};
    this.openEditor('Kalenderregel',field({id:'rule-name',label:'Name',value:rule.name,maxLength:80})+
      multiSelect({id:'rule-calendars',label:'Kalender für freie Tage',items:this.entities('calendar',rule.calendars),values:rule.calendars})+
      field({id:'rule-match',label:'Termintitel enthält (optional)',value:rule.match,maxLength:100,hint:'Leer = alle Termine. Zum Beispiel Ferien, wenn derselbe Kalender auch Feiertage enthält.'}));
  }
  openEditor(title,content) {
    this.shadowRoot.querySelector('#dialogs').innerHTML=dialog({id:'editor',title,content:content+'<div id="editor-error"></div>',actions:button({label:'Abbrechen',action:'cancel-editor'})+button({label:'Übernehmen',action:'commit-editor',variant:'primary'})});
    this.shadowRoot.querySelector('#editor').showModal(); this.offInterval();
  }
  commitEditor() {
    const root=this.shadowRoot, value=id=>root.getElementById(id).value;
    const checked=id=>[...root.getElementById(id).querySelectorAll('input[type="checkbox"]:checked')].map(e=>e.value);
    const editor=this.editing;
    if(editor.kind==='interval') {
      const item={days:checked('interval-days').map(Number),start:value('interval-start'),end:value('interval-end'),page:value('interval-page'),interval:Number(value('interval-frequency'))*60};
      if(!item.days.length || !item.start || !item.end || item.start>=item.end || !Number.isInteger(item.interval) || item.interval<60 || item.interval>86400) {
        root.getElementById('editor-error').innerHTML=notice('Tage, gültige Zeiten und Aktualisierung zwischen 1 und 1440 Minuten angeben.',{error:true}); return;
      }
      const rows=this.intervals(editor.group);
      if(editor.index===null) rows.push(item); else rows[editor.index]=item;
    } else if(editor.kind==='weather') {
      const item={metric:value('weather-metric'),entity:value('weather-sensor'),label:value('weather-label').trim(),decimals:Number(value('weather-decimals'))};
      if(!item.label || !Number.isInteger(item.decimals) || item.decimals<0 || item.decimals>2 || (['precipitation','illuminance','custom'].includes(item.metric) && !item.entity)) {
        root.getElementById('editor-error').innerHTML=notice('Beschriftung und 0–2 Nachkommastellen angeben; Regen, Helligkeit und eigene Werte benötigen einen Sensor.',{error:true});return;
      }
      if(editor.index===null) this.draft.weather_fields.push(item);else this.draft.weather_fields[editor.index]=item;
    } else {
      const rule={name:value('rule-name').trim(),calendars:checked('rule-calendars'),match:value('rule-match')};
      if(!rule.name || !rule.calendars.length) {root.getElementById('editor-error').innerHTML=notice('Name und mindestens einen Kalender angeben.',{error:true});return;}
      if(editor.index===null) this.draft.calendar_rules.push({...rule,intervals:[{...freshInterval(),page:'wetter'}]});
      else this.draft.calendar_rules[editor.index]={...this.draft.calendar_rules[editor.index],...rule};
    }
    root.querySelector('#editor').close(); this.render();
  }
  handle({action,data,checked,value}) {
    if(this.busy) return;
    if(action==='menu') return this.dispatchEvent(new CustomEvent('hass-toggle-menu',{bubbles:true,composed:true}));
    if(action==='navigate') {this.tab=data.page;this.render();this.preview();return;}
    if(action==='schedule-toggle') {this.draft.schedule_enabled=checked;this.render();return;}
    if(action==='agenda-calendars') {this.draft.calendar_entities=value;this.dirty();return;}
    if(action==='weather-condition') {this.draft.weather_show_condition=checked;this.dirty();return;}
    if(action==='alternative-pages') {this.draft.alternative_pages=value;this.dirty();return;}
    if(action==='add-weather') return this.openWeather();
    if(action==='edit-weather') return this.openWeather(Number(data.index));
    if(action==='delete-weather') {if(this.draft.weather_fields.length>1)this.draft.weather_fields.splice(Number(data.index),1);this.render();return;}
    if(action==='move-weather') {const index=Number(data.index),target=index+Number(data.direction),fields=this.draft.weather_fields;if(target>=0&&target<fields.length){const [f]=fields.splice(index,1);fields.splice(target,0,f);}this.render();return;}
    if(action==='add-interval') return this.openInterval(data.group);
    if(action==='edit-interval' || action==='copy-interval') return this.openInterval(data.group,Number(data.index),action==='copy-interval');
    if(action==='delete-interval') {this.intervals(data.group).splice(Number(data.index),1);this.render();return;}
    if(action==='add-rule') return this.openRule();
    if(action==='edit-rule') return this.openRule(Number(data.index));
    if(action==='delete-rule') {this.draft.calendar_rules.splice(Number(data.index),1);this.render();return;}
    if(action==='move-rule') {const index=Number(data.index),target=index+Number(data.direction);if(target>=0&&target<this.draft.calendar_rules.length){const [rule]=this.draft.calendar_rules.splice(index,1);this.draft.calendar_rules.splice(target,0,rule);this.render();}return;}
    if(action==='commit-editor') return this.commitEditor();
    if(action==='cancel-editor') return this.shadowRoot.querySelector('#editor').close();
    if(action==='reload') return this.load();
    if(['save','refresh','firmware','weather-preview','resume'].includes(action)) return this.action(action);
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
      } else if(name==='weather-preview') {
        const result=await this.api('POST',`manage/${id}/weather_preview`,clone(this.draft));
        const img=this.shadowRoot.getElementById('weather-preview');
        if(img){img.src='data:image/png;base64,'+result.preview;img.hidden=false;this.shadowRoot.getElementById('weather-preview-message').textContent=(result.warnings||[]).join(' ')||'Vorschau des aktuellen Entwurfs. Nach Änderungen bitte erneut erzeugen.';}
      } else if(name==='resume') {
        const result=await this.api('POST',`manage/${id}/resume`);this.lastPreview=result;this.paintPreview(result);this.message('Alternative Anzeige beendet.');
      } else if(name==='refresh') {
        const result=await this.api('POST',`manage/${id}/refresh`);this.lastPreview=result;this.paintPreview(result);
        this.message('Anzeige aktualisiert.');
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
    finally {this.busy=false;controls.forEach(([node,disabled])=>node.disabled=disabled);this.dirty();}
  }
}
if(!customElements.get('eink-display-panel')) customElements.define('eink-display-panel',EinkDisplayPanel);
