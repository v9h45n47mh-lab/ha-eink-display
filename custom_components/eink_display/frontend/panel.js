const escape = (value) => String(value ?? "").replace(/[&<>"']/g, (char) => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[char]));
const pages = {fahrplan:"Fahrplan", wetter:"Wetter", kalender:"Kalender", text:"Text", auto:"Seitenwechsel"};

class EinkDisplayPanel extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({mode:"open"});
    this.displays = [];
    this.loading = false;
    this.busy = false;
  }
  set hass(value) {
    this._hass = value;
    if (this.isConnected && !this.initialized && !this.loading) this.load();
  }
  connectedCallback() {
    if (this._hass && !this.initialized) this.load();
    this.timer = setInterval(() => { if (!this.busy && !document.hidden) this.preview(); }, 15000);
  }
  disconnectedCallback() { clearInterval(this.timer); }
  async api(method, path, body) {
    return this._hass.callApi(method, "eink_display/" + path, body);
  }
  async load() {
    this.loading = true;
    try {
      const result = await this.api("GET", "displays");
      this.displays = result.displays;
      this.selected = this.displays.find(item => item.id === this.selected?.id) || this.displays[0];
      this.initialized = true;
      this.render();
      await this.preview();
    } catch (error) {
      this.render();
      this.message("Verbindung zu Home Assistant fehlgeschlagen: " + (error.message || "Bitte Seite neu laden."), true);
    } finally { this.loading = false; }
  }
  message(text, error = false) {
    const node = this.shadowRoot.querySelector("#message");
    if (node) { node.textContent = text; node.className = error ? "error" : "success"; }
  }
  date(value) {
    return value ? new Date(value).toLocaleString("de-DE", {timeZone: this._hass.config.time_zone}) : "Noch nicht";
  }
  async preview() {
    if (!this.selected || this.previewing) return;
    const id = this.selected.id;
    this.previewing = true;
    try {
      const result = await this.api("GET", `manage/${id}/preview`);
      if (this.selected?.id !== id) return;
      const img = this.shadowRoot.querySelector("#preview");
      if (img && img.dataset.revision !== result.revision) {
        img.src = "data:image/png;base64," + result.preview;
        img.dataset.revision = result.revision;
      }
      this.shadowRoot.querySelector("#rendered").textContent = this.date(result.last_render);
      this.shadowRoot.querySelector("#confirmed").textContent = this.date(result.last_ack);
      this.shadowRoot.querySelector("#seen").textContent = this.date(result.last_seen);
      this.shadowRoot.querySelector("#active").textContent = pages[result.page];
      this.shadowRoot.querySelector("#warnings").textContent = result.warnings.join(" ");
    } catch (error) { this.message("Vorschau konnte nicht geladen werden: " + (error.message || "Verbindungsfehler"), true); }
    finally { this.previewing = false; }
  }
  entities(domain, selected, multiple = false) {
    const selectedIds = multiple ? selected : [selected];
    const entities = Object.entries(this._hass.states).filter(([id]) => id.startsWith(domain + "."));
    for (const id of selectedIds.filter(Boolean)) {
      if (!entities.some(([candidate]) => candidate === id)) entities.push([id, {attributes:{friendly_name:"Nicht verfügbar"}}]);
    }
    return (multiple ? "" : '<option value="">Keine</option>') + entities.sort(([a],[b]) => a.localeCompare(b)).map(([id,state]) =>
      `<option value="${escape(id)}" ${selectedIds.includes(id) ? "selected" : ""}>${escape(state.attributes.friendly_name || id)} · ${escape(id)}</option>`).join("");
  }
  formSettings() {
    const root = this.shadowRoot;
    const value = (name) => root.querySelector(`[name="${name}"]`).value;
    return {
      base_url:value("base_url"), page:value("page"), train_entity:value("train_entity"), weather_entity:value("weather_entity"),
      calendar_entities:[...root.querySelector('[name="calendar_entities"]').selectedOptions].map(item => item.value),
      text:value("text"), text_title:value("text_title"), fast_windows:value("fast_windows"),
      fast_interval:Number(value("fast_interval")), slow_interval:Number(value("slow_interval")),
      rotation_interval:Number(value("rotation_interval")), font_size:Number(value("font_size")),
    };
  }
  async action(name) {
    if (this.busy || !this.selected) return;
    this.busy = true;
    const id = this.selected.id;
    this.shadowRoot.querySelectorAll("button[data-action]").forEach(button => button.disabled = true);
    try {
      if (name === "save") {
        const settings = this.formSettings();
        await this.api("POST", `manage/${id}/settings`, settings);
        this.selected.settings = settings;
        this.message("Gespeichert. Das Display übernimmt die Änderung beim nächsten Statusabruf (innerhalb von etwa 15 Sekunden). ");
      } else if (name === "refresh") {
        await this.api("POST", `manage/${id}/refresh`);
        this.message("Neues Bild aus den vorhandenen Home-Assistant-Daten erzeugt.");
      } else if (name === "firmware") {
        const result = await this.api("GET", `manage/${id}/firmware`);
        let yaml = result.yaml;
        const ssid = this.shadowRoot.querySelector("#wifi-ssid").value;
        const password = this.shadowRoot.querySelector("#wifi-password").value;
        if (ssid) {
          yaml = yaml.replace("!secret wifi_ssid", JSON.stringify(ssid)).replace("!secret wifi_password", JSON.stringify(password));
        }
        const url = URL.createObjectURL(new Blob([yaml], {type:"application/yaml"}));
        const link = document.createElement("a");
        link.href = url;
        link.download = "eink-" + id.toLowerCase().slice(-10) + ".yaml";
        link.click();
        setTimeout(() => URL.revokeObjectURL(url), 10000);
        this.shadowRoot.querySelector("#wifi-password").value = "";
        this.message("Konfiguration heruntergeladen. Die Datei enthält den Geräteschlüssel und gegebenenfalls WLAN-Zugangsdaten.");
      }
      await this.preview();
    } catch (error) { this.message(error.message || "Aktion fehlgeschlagen.", true); }
    finally {
      this.busy = false;
      this.shadowRoot.querySelectorAll("button[data-action]").forEach(button => button.disabled = false);
    }
  }
  render() {
    const s = this.selected?.settings;
    const input = (key, label, type="text", attrs="") => `<label>${label}<input name="${key}" type="${type}" value="${escape(s[key])}" ${attrs}></label>`;
    this.shadowRoot.innerHTML = `<style>
      :host{display:block;color:var(--primary-text-color,#202124);background:var(--primary-background-color,#f6f7f9);min-height:100vh;font-family:var(--paper-font-body1_-_font-family,Arial,sans-serif)}
      *{box-sizing:border-box}header{height:64px;display:flex;align-items:center;gap:14px;padding:0 22px;background:var(--card-background-color,#fff);border-bottom:1px solid var(--divider-color,#ddd)}
      h1{font-size:21px;margin:0}h2{font-size:18px;margin:0 0 18px}main{max-width:1180px;margin:auto;padding:24px}.layout{display:grid;grid-template-columns:minmax(320px,1fr) minmax(360px,1.3fr);gap:22px;align-items:start}
      section{padding:22px;background:var(--card-background-color,#fff);border:1px solid var(--divider-color,#ddd);border-radius:16px;margin-bottom:20px}
      label{display:block;font-size:14px;font-weight:600;margin:0 0 16px}input,select,textarea{display:block;width:100%;margin-top:7px;padding:10px;border:1px solid var(--divider-color,#bbb);border-radius:8px;background:var(--card-background-color,#fff);color:inherit;font:inherit;font-weight:400}
      textarea{resize:vertical;min-height:120px}select[multiple]{min-height:130px}button{font:inherit;cursor:pointer;border:1px solid var(--divider-color,#ccc);border-radius:9px;padding:10px 15px;background:var(--card-background-color,#fff);color:inherit}button.primary{background:var(--primary-color,#0078b8);color:#fff;border-color:transparent}button:disabled{opacity:.5;cursor:wait}
      .buttons{display:flex;gap:10px;flex-wrap:wrap}.pair{display:grid;grid-template-columns:1fr 1fr;gap:12px}.muted,p,small{font-size:14px;line-height:1.55;color:var(--secondary-text-color,#62676d)}small{display:block;margin-top:-8px;margin-bottom:16px}
      #preview{width:100%;aspect-ratio:5/3;object-fit:contain;background:white;border:1px solid #bbb;image-rendering:pixelated}.preview-box{padding:16px;background:#d8d9d3;border-radius:12px;margin-bottom:20px}
      dl{display:grid;grid-template-columns:1fr 1fr;gap:12px;font-size:13px}dt{color:var(--secondary-text-color,#62676d)}dd{margin:0;text-align:right}details{margin-top:15px}summary{cursor:pointer;font-weight:600;margin-bottom:16px}
      #message{margin-bottom:20px;line-height:1.5;min-height:22px}.error,#warnings{color:var(--error-color,#b00020)}.success{color:var(--primary-text-color,#202124)}#menu{border:0;font-size:24px;padding:4px 8px}
      @media(max-width:850px){.layout{grid-template-columns:1fr}main{padding:15px}.preview-column{grid-row:1}header{padding:0 12px}.pair{grid-template-columns:1fr}section{padding:18px}}
    </style><header><button id="menu" aria-label="Seitenleiste öffnen">☰</button><h1>E-Ink Display Manager</h1></header><main>
      <div id="message" role="status" aria-live="polite"></div>
      ${!s ? `<section><p>${this.loading ? "Displays werden geladen …" : "Noch kein Display eingerichtet. Füge E-Ink Display Manager unter Einstellungen → Geräte & Dienste hinzu."}</p><button id="retry">Erneut laden</button></section>` : `
      <label>Display<select id="device">${this.displays.map(d => `<option value="${escape(d.id)}" ${d.id === this.selected.id ? "selected" : ""}>${escape(d.name)}</option>`).join("")}</select></label>
      <div class="layout"><div><section><h2>Anzeige</h2>
        <label>Seite<select name="page">${Object.entries(pages).map(([key,label]) => `<option value="${key}" ${s.page === key ? "selected" : ""}>${label}</option>`).join("")}</select></label>
        ${input("font_size","Schriftgröße","number",'min="22" max="38"')}
        ${input("rotation_interval","Seitenwechsel alle … Sekunden","number",'min="60" max="86400"')}
        <small>Im Modus Seitenwechsel werden die konfigurierten Inhalte abwechselnd angezeigt.</small>
        <label>Fahrplan-Entität<select name="train_entity">${this.entities("sensor",s.train_entity)}</select></label>
        <small>Unterstützt die Integration VRN Schulbahn mit dem Attribut display_trips.</small>
        <label>Wetter<select name="weather_entity">${this.entities("weather",s.weather_entity)}</select></label>
        <label>Kalender<select name="calendar_entities" multiple>${this.entities("calendar",s.calendar_entities,true)}</select></label>
        <small>Mehrere Kalender mit Strg/Cmd auswählen. Anzeige der kommenden sieben Tage.</small>
        ${input("text_title","Titel der Textseite","text",'maxlength="80"')}
        <label>Freier Text<textarea name="text" maxlength="3000" rows="6">${escape(s.text)}</textarea></label>
      </section><section><h2>Aktualisierung</h2>
        ${input("fast_windows","Zeitfenster für häufige Aktualisierung")}
        <small>Zum Beispiel 06:00-08:00,12:00-16:00. Zeiten gelten in der Zeitzone von Home Assistant.</small>
        <div class="pair">${input("fast_interval","Im Zeitfenster: Sekunden","number",'min="60" max="86400"')}${input("slow_interval","Sonst: Sekunden","number",'min="60" max="86400"')}</div>
        <p>Der Zeitplan steuert die Bilderzeugung. VRN, Wetter und Kalender behalten ihre eigenen Datenabrufintervalle.</p>
        <button class="primary" data-action="save">Einstellungen speichern</button>
      </section></div><div class="preview-column"><section><h2>Display-Vorschau · 800 × 480</h2><div class="preview-box"><img id="preview" alt="Aktuelle Display-Vorschau"></div>
        <dl><dt>Aktuelle Seite</dt><dd id="active">–</dd><dt>Bild erzeugt</dt><dd id="rendered">–</dd><dt>Display zuletzt verbunden</dt><dd id="seen">–</dd><dt>Bild vom Gerät bestätigt</dt><dd id="confirmed">–</dd></dl>
        <p id="warnings"></p><button data-action="refresh">Bild jetzt aktualisieren</button>
        <p>Das Display fragt alle 15 Sekunden nach Änderungen. Es lädt und zeichnet nur neue Bilder. Die Bestätigung meldet den ausgeführten Zeichenbefehl; sie prüft nicht die sichtbaren Pixel.</p>
      </section><section><h2>Display einmalig verbinden</h2>
        <p>Die Empfänger-Konfiguration einmal in ESPHome installieren. Danach genügt diese Oberfläche für Inhalt und Zeitplan.</p>
        ${input("base_url","Lokale Home-Assistant-Adresse","url")}
        <small>Eine Änderung dieser Adresse zuerst speichern und anschließend eine neue Empfänger-Konfiguration installieren.</small>
        <details><summary>WLAN in die heruntergeladene Datei eintragen</summary>
          <label>WLAN-Name<input id="wifi-ssid" autocomplete="off"></label>
          <label>WLAN-Passwort<input id="wifi-password" type="password" autocomplete="new-password"></label>
          <p>Diese Angaben werden nur im Browser in die Datei eingesetzt. Ohne WLAN-Name verwendet die Datei die ESPHome-Secrets wifi_ssid und wifi_password.</p>
        </details><button data-action="firmware">Empfänger-Konfiguration herunterladen</button>
        <p>Beim Wechsel von deiner bisherigen Firmware kann einmal USB nötig sein, falls das bisherige OTA-Passwort abweicht. Die genaue Anleitung steht im Repository.</p>
      </section></div></div>`}
    </main>`;
    this.shadowRoot.querySelector("#menu").onclick = () => this.dispatchEvent(new CustomEvent("hass-toggle-menu", {bubbles:true,composed:true}));
    this.shadowRoot.querySelector("#retry")?.addEventListener("click", () => this.load());
    this.shadowRoot.querySelector("#device")?.addEventListener("change", async (event) => {
      this.selected = this.displays.find(d => d.id === event.target.value);
      this.render(); await this.preview();
    });
    this.shadowRoot.querySelectorAll("button[data-action]").forEach(button => button.addEventListener("click", () => this.action(button.dataset.action)));
  }
}
if (!customElements.get("eink-display-panel")) customElements.define("eink-display-panel", EinkDisplayPanel);
