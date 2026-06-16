#!/usr/bin/env python3
"""
Minoga Weather — okno szczegółów (popup GTK3 + WebKit2)
Logika dynamicznego skracania doby z zachowaniem minimum 7 wpisów 
oraz maksymalnym dociąganiem do 6 godzin z dnia następnego.
Naprawione: Sztywne wysokości wierszy oraz nazwy dni dla każdego wpisu godzinowego.

Uruchamiany samodzielnie lub przez skrót/aktywator.
"""

import json
import os
import time
from datetime import datetime
from pathlib import Path

CACHE_FILE = Path.home() / ".cache" / "minoga_weather.json"
CONFIG_FILE = Path.home() / ".config" / "minoga_weather.json"

CACHE_TTL = 1800

DEFAULT_LAT = 50.2449
DEFAULT_LON = 19.9002


def load_config():
    try:
        if CONFIG_FILE.exists():
            with open(CONFIG_FILE) as f:
                return json.load(f)
    except Exception:
        pass
    return {}


def save_config(cfg):
    try:
        CONFIG_FILE.parent.mkdir(parents=True, exist_ok=True)
        with open(CONFIG_FILE, "w") as f:
            json.dump(cfg, f)
    except Exception:
        pass


_cfg = load_config()
LAT = _cfg.get("lat", DEFAULT_LAT)
LON = _cfg.get("lon", DEFAULT_LON)

WMO_MAP = {
    0: ("clear", "☀️"),   1: ("clear", "☀️"),   2: ("partly_cloudy", "🌤️"),
    3: ("cloudy", "☁️"),  45: ("fog", "🌫️"),    48: ("fog", "🌫️"),
    51: ("drizzle", "🌦️"), 53: ("drizzle", "🌦️"), 55: ("drizzle", "🌦️"),
    61: ("rain", "🌧️"),   63: ("rain", "🌧️"),   65: ("rain", "🌧️"),
    71: ("snow", "❄️"),   73: ("snow", "🌨️"),   75: ("snow", "🌨️"),
    77: ("snow", "❄️"),   80: ("rain", "🌦️"),   81: ("rain", "🌧️"),
    82: ("rain", "🌧️"),   85: ("snow", "🌨️"),   86: ("snow", "🌨️"),
    95: ("thunderstorm", "⛈️"), 96: ("thunderstorm", "⛈️"), 99: ("thunderstorm", "⛈️"),
}

WMO_PL = {
    "clear": "Bezchmurnie", "partly_cloudy": "Częściowe zachmurzenie",
    "cloudy": "Zachmurzenie", "fog": "Mgła", "drizzle": "Mżawka",
    "rain": "Deszcz", "snow": "Śnieg", "thunderstorm": "Burza", "unknown": "—",
}

DOW_PL = ["Poniedziałek", "Wtorek", "Środa", "Czwartek", "Piątek", "Sobota", "Niedziela"]
DOW_SHORT = ["Pon", "Wt", "Śr", "Czw", "Pt", "Sob", "Nie"]


def get_api_moon_emoji(phase_value):
    if phase_value is None:
        return "🌑"
    val = phase_value % 360
    if val < 22.5 or val >= 337.5: return "🌑"
    elif 22.5 <= val < 67.5: return "🌒"
    elif 67.5 <= val < 112.5: return "🌓"
    elif 112.5 <= val < 157.5: return "🌔"
    elif 157.5 <= val < 202.5: return "🌕"
    elif 202.5 <= val < 247.5: return "🌖"
    elif 247.5 <= val < 292.5: return "🌗"
    else: return "🌘"


def fetch_weather():
    try:
        import urllib.request
        
        headers = {"User-Agent": "MinogaWeatherPopupApp/1.0 (contact: local_user)"}

        # 1. API LOKALIZACYJNE
        url_geo = f"https://nominatim.openstreetmap.org/reverse?lat={LAT}&lon={LON}&format=json&addressdetails=1"
        location_name = "Nieznana lokalizacja"
        region_info = "—"

        try:
            req_geo = urllib.request.Request(url_geo, headers=headers)
            with urllib.request.urlopen(req_geo, timeout=5) as r:
                geo_data = json.loads(r.read().decode())
                addr = geo_data.get("address", {})
                location_name = addr.get("village") or addr.get("town") or addr.get("city") or addr.get("suburb") or "Miejscowość"
                postcode = addr.get("postcode", "??-???")
                state = addr.get("state", "")
                region_info = f"{postcode} · {state}" if state else postcode
        except Exception:
            pass

        # 2. API POGODOWE
        url_forecast = (
            f"https://api.open-meteo.com/v1/forecast"
            f"?latitude={LAT}&longitude={LON}"
            f"&daily=weathercode,temperature_2m_max,temperature_2m_min,"
            f"precipitation_probability_max,precipitation_sum,windspeed_10m_max"
            f"&hourly=temperature_2m,weathercode,precipitation_probability,windspeed_10m"
            f"&current_weather=true"
            f"&timezone=Europe%2FWarsaw"
            f"&forecast_days=5"
        )
        
        # 3. API ASTRONOMICZNE
        url_astronomy = (
            f"https://api.open-meteo.com/v1/astronomy"
            f"?latitude={LAT}&longitude={LON}"
            f"&daily=sunrise,sunset,moon_phase"
            f"&timezone=Europe%2FWarsaw"
            f"&forecast_days=5"
        )

        with urllib.request.urlopen(url_forecast, timeout=8) as r:
            data_f = json.loads(r.read().decode())
            
        try:
            with urllib.request.urlopen(url_astronomy, timeout=8) as r:
                data_a = json.loads(r.read().decode())
                if "daily" in data_a:
                    data_f["daily"]["sunrise"] = data_a["daily"].get("sunrise", [])
                    data_f["daily"]["sunset"] = data_a["daily"].get("sunset", [])
                    data_f["daily"]["moon_phase"] = data_a["daily"].get("moon_phase", [])
        except Exception:
            data_f["daily"]["sunrise"] = []
            data_f["daily"]["sunset"] = []
            data_f["daily"]["moon_phase"] = []

        data_f["custom_location_name"] = location_name
        data_f["custom_region_info"] = region_info

        return data_f
    except Exception:
        return None


def load_or_fetch():
    try:
        if CACHE_FILE.exists():
            with open(CACHE_FILE) as f:
                cached = json.load(f)
            
            # Sprawdzamy czy dzień zapisu cache jest taki sam jak dzisiejszy dzień
            cache_time = cached.get("timestamp", 0)
            cache_date = datetime.fromtimestamp(cache_time).date()
            current_date = datetime.now().date()
            
            # Jeśli jest ten sam dzień i nie minęło 30 minut -> użyj cache
            if cache_date == current_date and (time.time() - cache_time < CACHE_TTL):
                d_data = cached.get("data", {})
                if "daily" in d_data and "moon_phase" in d_data["daily"] and "custom_location_name" in d_data:
                    return d_data
    except Exception:
        pass
        
    # W przeciwnym wypadku (minął czas lub nastał nowy dzień) pobierz świeże dane
    data = fetch_weather()
    if data:
        try:
            CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
            with open(CACHE_FILE, "w") as f:
                json.dump({"timestamp": time.time(), "data": data}, f)
        except Exception:
            pass
    return data

def parse(data):
    sun_data = {}
    d_api = data["daily"]
    
    for i in range(len(d_api.get("time", []))):
        day_iso = d_api["time"][i]
        m_phase_val = d_api["moon_phase"][i] if (d_api.get("moon_phase") and i < len(d_api["moon_phase"])) else 0
        moon_emoji = get_api_moon_emoji(m_phase_val)
        
        sun_data[day_iso] = {
            "sunrise": d_api["sunrise"][i] if (d_api.get("sunrise") and i < len(d_api["sunrise"])) else f"{day_iso}T05:00",
            "sunset": d_api["sunset"][i] if (d_api.get("sunset") and i < len(d_api["sunset"])) else f"{day_iso}T21:00",
            "moon_emoji": moon_emoji
        }

    days = []
    for i in range(len(d_api["time"])):
        dt = datetime.strptime(d_api["time"][i], "%Y-%m-%d")
        wcode = d_api["weathercode"][i]
        cond, emoji = WMO_MAP.get(wcode, ("unknown", "❓"))
        days.append({
            "day_index": i,
            "date_iso": d_api["time"][i],
            "dt": dt,
            "dow_long": DOW_PL[dt.weekday()],
            "dow_short": DOW_SHORT[dt.weekday()],
            "date_str": dt.strftime("%d.%m"),
            "hi": round(d_api["temperature_2m_max"][i], 1),
            "lo": round(d_api["temperature_2m_min"][i], 1),
            "precip_pct": int(d_api["precipitation_probability_max"][i] or 0),
            "precip_mm": round(d_api["precipitation_sum"][i] or 0, 1),
            "wind": round(d_api.get("windspeed_10m_max", [0]*7)[i] or 0),
            "cond": cond,
            "cond_pl": WMO_PL.get(cond, "—"),
            "emoji": emoji,
        })
    current = data.get("current_weather", {})

    hourly_by_day = {}
    if "hourly" in data:
        h = data["hourly"]
        for i in range(len(h["time"])):
            time_raw = h["time"][i]
            day_key = time_raw.split("T")[0]
            time_str = time_raw.split("T")[1]
            hour_int = int(time_str.split(":")[0])
            
            if day_key not in hourly_by_day:
                hourly_by_day[day_key] = []
                
            wcode = h["weathercode"][i]
            cond, emoji = WMO_MAP.get(wcode, ("unknown", "❓"))
            
            is_night = False
            if day_key in sun_data:
                is_night = (time_raw < sun_data[day_key]["sunrise"]) or (time_raw > sun_data[day_key]["sunset"])
            else:
                is_night = (hour_int >= 21 or hour_int <= 4)
                
            if is_night:
                moon_ico = sun_data[day_key]["moon_emoji"] if day_key in sun_data else "🌑"
                if cond == "clear": emoji = moon_ico
                elif cond == "partly_cloudy": emoji = "🌛"
                elif emoji == "🌦️": emoji = "🌧️"

            hourly_by_day[day_key].append({
                "time_raw": time_raw,
                "time_str": time_str,
                "hour_int": hour_int,
                "temp": round(h["temperature_2m"][i], 1),
                "precip_pct": int(h["precipitation_probability"][i] or 0),
                "wind": round(h["windspeed_10m"][i]),
                "cond_pl": WMO_PL.get(cond, "—"),
                "emoji": emoji,
                "cond": cond
            })

    return days, current, hourly_by_day, sun_data


def build_html(days, current, hourly_by_day, sun_data, location_name, region_info):
    temp_now = round(current.get("temperature", days[0]["hi"] if days else 0))
    wind_now = round(current.get("windspeed", 0))
    today = days[0] if days else {}
    
    current_date_iso = today.get("date_iso", "")
    now_dt = datetime.now()
    current_hour = now_dt.hour
    
    main_icon = today.get("emoji", "☀️")
    
    now_str_iso = now_dt.strftime("%Y-%m-%dT%H:%M")
    is_night_now = False
    if current_date_iso in sun_data:
        is_night_now = (now_str_iso < sun_data[current_date_iso]["sunrise"]) or (now_str_iso > sun_data[current_date_iso]["sunset"])
    else:
        is_night_now = (current_hour >= 21 or current_hour <= 4)

    if is_night_now:
        current_wcode = current.get("weathercode", 0)
        cond, default_emoji = WMO_MAP.get(current_wcode, ("unknown", "❓"))
        moon_ico = sun_data[current_date_iso]["moon_emoji"] if current_date_iso in sun_data else "🌑"
        if cond == "clear": main_icon = moon_ico
        elif cond == "partly_cloudy": main_icon = "🌛"
        elif default_emoji == "🌦️": main_icon = "🌧️"

    cards_html = ""
    for i, d in enumerate(days):
        active_cls = ' active' if i == 0 else ''
        if d["precip_pct"] >= 10:
            color = "#b8d8f5" if d["cond"] == "snow" else "#74b3f5"
            precip_html = f'<div class="precip" style="color:{color}">● {d["precip_pct"]}%</div>'
        else:
            precip_html = '<div class="precip" style="opacity:0"> </div>'

        cards_html += f"""
        <div class="card{active_cls}" data-day="{d["date_iso"]}" onclick="switchDay(this)">
          <div class="dow">{d["dow_short"]}</div>
          <div class="date">{d["date_str"]}</div>
          <div class="ico">{d["emoji"]}</div>
          <div class="temps">
            <span class="hi">{d["hi"]}°</span>
            <span class="sep">/</span>
            <span class="lo">{d["lo"]}°</span>
          </div>
          {precip_html}
          <div class="wind-lbl">{d["wind"]} km/h</div>
        </div>"""

    detail_rows = ""
    all_hours_flat = []
    sorted_days = sorted(hourly_by_day.keys())
    for day_iso in sorted_days:
        for h in hourly_by_day[day_iso]:
            all_hours_flat.append((day_iso, h))
            
    for idx, (day_iso, h) in enumerate(all_hours_flat):
        bar_w = h["precip_pct"]
        bar_color = "#b8d8f5" if h["cond"] == "snow" else "#74b3f5" if h["precip_pct"] >= 30 else "#f5c84a"
        
        # Ustalamy skróconą nazwę dnia dla KAŻDEGO wpisu godzinowego
        short_day = "Pogoda"
        for d in days:
            if d["date_iso"] == day_iso:
                short_day = d["dow_short"]
                
        time_display = f'<span class="dl-dow-lbl">{short_day}</span>{h["time_str"]}'

        detail_rows += f"""
        <tr class="hourly-row" data-day="{day_iso}" data-hour="{h["hour_int"]}" data-global-idx="{idx}" style="display: none;">
          <td class="dl-dow">{time_display}</td>
          <td class="dl-ico">{h["emoji"]}</td>
          <td class="dl-cond">{h["cond_pl"]}</td>
          <td class="dl-temp"><span class="dhi">{h["temp"]}°</span></td>
          <td class="dl-bar">
            <div class="bar-bg"><div class="bar-fg" style="width:{bar_w}%;background:{bar_color}"></div></div>
            <span class="bar-pct">{h["precip_pct"]}%</span>
          </td>
          <td class="dl-wind">{h["wind"]} km/h</td>
        </tr>"""

    upd_time = now_dt.strftime("%H:%M, %d.%m.%Y")

    return f"""<!DOCTYPE html>
<html>
<head>
<meta charset="UTF-8">
<style>
@import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@300;400;500&family=IBM+Plex+Sans:wght@300;400;500&display=swap');
*{{box-sizing:border-box;margin:0;padding:0;}}
body{{background:#0f1923;color:#d8e4f0;font-family:'IBM Plex Sans',sans-serif;font-size:14px;padding:20px 22px 18px;min-height:100vh;}}
.header{{display:flex;justify-content:space-between;align-items:flex-start;margin-bottom:18px;}}
.loc{{font-size:11px;letter-spacing:.14em;text-transform:uppercase;color:#7eb8f7;font-family:'IBM Plex Mono',monospace;opacity:.85;}}
.loc small{{color:#4a6278;letter-spacing:.06em;}}
.now-row{{display:flex;align-items:flex-end;gap:10px;margin-top:8px;}}
.now-temp{{font-family:'IBM Plex Mono',monospace;font-size:56px;font-weight:300;color:#d8e4f0;line-height:1;letter-spacing:-3px;}}
.now-temp sup{{font-size:20px;opacity:.4;vertical-align:super;}}
.now-meta{{padding-bottom:8px;}}
.now-cond{{font-size:14px;color:#7a99b8;}}
.now-sub{{font-size:11px;color:#4a6278;font-family:'IBM Plex Mono',monospace;margin-top:3px;}}
.now-ico{{font-size:50px;line-height:1;}}
.div{{border:none;border-top:.5px solid rgba(255,255,255,.08);margin:14px 0;}}
.cards{{display:grid;grid-template-columns:repeat(5,1fr);gap:8px;margin-bottom:18px;}}
.card{{background:rgba(255,255,255,.03);border-radius:11px;padding:10px 6px 9px;text-align:center;border:.5px solid rgba(255,255,255,.06);cursor:pointer;transition: all 0.15s ease-in-out;}}
.card:hover{{background:rgba(255,255,255,.06);border-color:rgba(126,184,247,.20);}}
.card.active{{background:rgba(126,184,247,.12);border-color:rgba(126,184,247,.45);box-shadow: 0 0 10px rgba(126,184,247,.05);}}
.dow{{font-size:9px;font-weight:500;letter-spacing:.12em;text-transform:uppercase;color:#4a6278;font-family:'IBM Plex Mono',monospace;margin-bottom:2px;}}
.card.active .dow{{color:#7eb8f7;}}
.date{{font-size:9px;color:#4a6278;font-family:'IBM Plex Mono',monospace;margin-bottom:7px;}}
.ico{{font-size:24px;margin-bottom:7px;line-height:1;}}
.temps{{font-family:'IBM Plex Mono',monospace;font-size:13px;margin-bottom:5px;}}
.hi{{color:#f5c84a;font-weight:500;}}
.sep{{color:#4a6278;margin:0 2px;}}
.lo{{color:#7eb8f7;font-weight:300;}}
.precip{{font-size:9px;margin-bottom:3px;font-family:'IBM Plex Mono',monospace;}}
.wind-lbl{{font-size:9px;color:#4a6278;font-family:'IBM Plex Mono',monospace;}}

/* --- SFORMATOWANA I ZABLOKOWANA SZTYWNA TABELA --- */
.table-wrapper{{max-height: 275px; overflow-y: auto; padding-right: 4px;}}
.table-wrapper::-webkit-scrollbar {{ width: 4px; }}
.table-wrapper::-webkit-scrollbar-track {{ background: rgba(255,255,255,.01); }}
.table-wrapper::-webkit-scrollbar-thumb {{ background: rgba(126,184,247,.2); border-radius: 2px; }}
.detail-title{{font-size:10px;letter-spacing:.12em;text-transform:uppercase;color:#4a6278;font-family:'IBM Plex Mono',monospace;margin-bottom:8px;}}
table{{width:100%;border-collapse:collapse;table-layout: fixed;}}
tr{{border-bottom:.5px solid rgba(255,255,255,.05); height: 38px; max-height: 38px;}}
tr:last-child{{border-bottom:none;}}
td{{padding: 0 4px; vertical-align:middle; height: 38px; overflow: hidden; white-space: nowrap;}}

.dl-dow{{font-size:12px;color:#7eb8f7;font-family:'IBM Plex Mono',monospace;width:100px;line-height:1.1;}}
.dl-dow-lbl{{font-size:9px;opacity:0.55;display:block;line-height:1;margin-bottom:1px;color:#d8e4f0;}}
.dl-ico{{font-size:18px;text-align:center;width:32px;line-height:38px;}}
.dl-cond{{font-size:12px;color:#7a99b8;width:165px;}}
.dl-temp{{font-family:'IBM Plex Mono',monospace;font-size:12px;width:100px;}}
.dhi{{color:#f5c84a;font-weight:500;}}
.dl-bar{{white-space:nowrap;}}
.bar-bg{{display:inline-block;width:60px;height:3px;background:rgba(255,255,255,.07);border-radius:2px;vertical-align:middle;margin-right:4px;}}
.bar-fg{{height:100%;border-radius:2px;opacity:.7;}}
.bar-pct{{font-size:10px;font-family:'IBM Plex Mono',monospace;color:#7a99b8;}}
.dl-wind{{font-size:11px;color:#4a6278;font-family:'IBM Plex Mono',monospace;text-align:right;}}

.footer{{margin-top:16px;display:flex;justify-content:space-between;align-items:center;}}
.upd{{font-size:9px;color:#4a6278;font-family:'IBM Plex Mono',monospace;}}
.src{{font-size:9px;color:#4a6278;font-family:'IBM Plex Mono',monospace;}}
.close-btn{{font-size:10px;font-family:'IBM Plex Mono',monospace;color:#7eb8f7;cursor:pointer;border:.5px solid rgba(126,184,247,.30);border-radius:5px;padding:3px 10px;background:transparent;}}
.close-btn:hover{{background:rgba(126,184,247,.10);}}
.src-link{{color:#4a6278;text-decoration:underline;text-decoration-style:dotted;cursor:pointer;}}
</style>

<script>
var todayIso = "{current_date_iso}";
var currentHour = {current_hour};

function switchDay(cardElement) {{
    var cards = document.querySelectorAll('.card');
    for (var i = 0; i < cards.length; i++) {{ cards[i].classList.remove('active'); }}
    cardElement.classList.add('active');
    
    var selectedDay = cardElement.getAttribute('data-day');
    var rows = document.querySelectorAll('.hourly-row');
    
    // Ukrywamy wszystkie wiersze na start
    for (var j = 0; j < rows.length; j++) {{
        rows[j].style.display = 'none';
    }}

    if (selectedDay === todayIso) {{
        // --- LOGIKA DLA DNIA DZISIEJSZEGO ---
        var todayStartIdx = -1;
        
        // Szukamy indeksu globalnego dla dzisiejszej bieżącej godziny
        for (var j = 0; j < rows.length; j++) {{
            var rDay = rows[j].getAttribute('data-day');
            var rHour = parseInt(rows[j].getAttribute('data-hour'));
            if (rDay === todayIso && rHour === currentHour) {{
                todayStartIdx = parseInt(rows[j].getAttribute('data-global-idx'));
                break;
            }}
        }}
        
        if (todayStartIdx !== -1) {{
            // Obliczamy ile godzin zostało z dzisiejszej doby
            var hoursLeftToday = 24 - currentHour;
            var totalToDisplay = hoursLeftToday;
            
            if (hoursLeftToday < 7) {{
                // Pod wieczór dopełniamy do 7, ale max +6 godzin z jutra
                var extraHoursNeeded = 7 - hoursLeftToday;
                if (extraHoursNeeded > 6) {{
                    extraHoursNeeded = 6;
                }}
                totalToDisplay = hoursLeftToday + extraHoursNeeded;
            }}
            
            // Wyświetlamy sekwencyjnie wyliczone wiersze
            for (var k = 0; k < rows.length; k++) {{
                var gIdx = parseInt(rows[k].getAttribute('data-global-idx'));
                if (gIdx >= todayStartIdx && gIdx < (todayStartIdx + totalToDisplay)) {{
                    rows[k].style.display = '';
                }}
            }}
        }}
        document.querySelector('.detail-title').innerText = "Prognoza godzinowa (dzisiejsza doba)";
    }} else {{
        // --- LOGIKA DLA DNI PRZYSZŁYCH ---
        // Pokazuje pełne 24 godziny z wybranej doby
        for (var j = 0; j < rows.length; j++) {{
            var rowDay = rows[j].getAttribute('data-day');
            if (rowDay === selectedDay) {{
                rows[j].style.display = '';
            }}
        }}
        document.querySelector('.detail-title').innerText = "Pełna prognoza na wybraną dobę (24h)";
    }}
    
    // Reset pozycji suwaka na górę
    document.querySelector('.table-wrapper').scrollTop = 0;
}}

window.onload = function() {{
    var activeCard = document.querySelector('.card.active');
    if (activeCard) {{ switchDay(activeCard); }}
}};
</script>
</head>
<body>
<div class="header">
  <div>
    <div class="loc">{location_name} <small>· {region_info}</small></div>
    <div class="now-row">
      <div class="now-temp">{temp_now}<sup>°C</sup></div>
      <div class="now-meta">
        <div class="now-cond">{today.get("cond_pl","—")}</div>
        <div class="now-sub">wiatr {wind_now} km/h · dziś ↑{today.get("hi","?")}° ↓{today.get("lo","?")}°</div>
      </div>
    </div>
  </div>
  <div class="now-ico">{main_icon}</div>
</div>

<hr class="div">
<div class="cards">{cards_html}</div>
<hr class="div">

<div class="detail-title">Prognoza godzinowa</div>
<div class="table-wrapper">
  <table>
    <thead>
      <tr style="height: 20px; border-bottom: .5px solid rgba(255,255,255,.1);">
        <td style="font-size:9px;color:#4a6278;font-family:'IBM Plex Mono',monospace;padding-bottom:4px;width:100px;">godzina</td>
        <td style="width:32px;"></td>
        <td style="font-size:9px;color:#4a6278;font-family:'IBM Plex Mono',monospace;padding-bottom:4px;width:165px;">warunki</td>
        <td style="font-size:9px;color:#4a6278;font-family:'IBM Plex Mono',monospace;padding-bottom:4px;width:100px;">temp</td>
        <td style="font-size:9px;color:#4a6278;font-family:'IBM Plex Mono',monospace;padding-bottom:4px;">szansa opadu</td>
        <td style="font-size:9px;color:#4a6278;font-family:'IBM Plex Mono',monospace;padding-bottom:4px;text-align:right;">wiatr</td>
      </tr>
    </thead>
    <tbody>{detail_rows}</tbody>
  </table>
</div>

<div class="footer">
  <div class="upd">aktualizacja {upd_time}</div>
  <div class="src"><a class="src-link" href="https://open-meteo.com">Open-Meteo</a> &amp; <a class="src-link" href="https://www.openstreetmap.org">OpenStreetMap</a> · bezpłatne API</div>
  <div style="display:flex;gap:8px;">
    <button class="close-btn" onclick="changeLocation()">📍 lokalizacja</button>
    <button class="close-btn" onclick="window.close()">zamknij ✕</button>
  </div>
</div>
<script>
function changeLocation() {{
  window.location.href = 'minoga://change-location';
}}
</script>
</body>
</html>"""


def show_location_dialog(parent_win):
    """Dialog do wpisania nowych współrzędnych lub nazwy miejscowości."""
    import gi
    gi.require_version("Gtk", "3.0")
    from gi.repository import Gtk

    dialog = Gtk.Dialog(
        title="Zmień lokalizację",
        transient_for=parent_win,
        modal=True,
    )
    dialog.set_default_size(360, 1)
    dialog.add_buttons("Anuluj", Gtk.ResponseType.CANCEL, "Zastosuj", Gtk.ResponseType.OK)
    dialog.set_default_response(Gtk.ResponseType.OK)

    box = dialog.get_content_area()
    box.set_spacing(8)
    box.set_margin_top(16)
    box.set_margin_bottom(8)
    box.set_margin_start(16)
    box.set_margin_end(16)

    lbl_info = Gtk.Label(label="Wpisz szerokość i długość geograficzną\nlub skorzystaj z mapy na openstreetmap.org")
    lbl_info.set_xalign(0)
    lbl_info.set_line_wrap(True)
    box.pack_start(lbl_info, False, False, 0)

    grid = Gtk.Grid(row_spacing=6, column_spacing=10)
    box.pack_start(grid, False, False, 4)

    lat_lbl = Gtk.Label(label="Szerokość (LAT):")
    lat_lbl.set_xalign(0)
    grid.attach(lat_lbl, 0, 0, 1, 1)
    lat_entry = Gtk.Entry()
    lat_entry.set_text(str(LAT))
    lat_entry.set_activates_default(True)
    lat_entry.set_hexpand(True)
    grid.attach(lat_entry, 1, 0, 1, 1)

    lon_lbl = Gtk.Label(label="Długość (LON):")
    lon_lbl.set_xalign(0)
    grid.attach(lon_lbl, 0, 1, 1, 1)
    lon_entry = Gtk.Entry()
    lon_entry.set_text(str(LON))
    lon_entry.set_activates_default(True)
    lon_entry.set_hexpand(True)
    grid.attach(lon_entry, 1, 1, 1, 1)

    hint = Gtk.Label()
    hint.set_markup('<small><span foreground="#888">Wskazówka: na openstreetmap.org kliknij prawym na mapę → "Pokaż adres"</span></small>')
    hint.set_xalign(0)
    hint.set_line_wrap(True)
    box.pack_start(hint, False, False, 0)

    box.show_all()
    response = dialog.run()

    new_lat, new_lon = None, None
    if response == Gtk.ResponseType.OK:
        try:
            new_lat = float(lat_entry.get_text().replace(",", ".").strip())
            new_lon = float(lon_entry.get_text().replace(",", ".").strip())
            if not (-90 <= new_lat <= 90) or not (-180 <= new_lon <= 180):
                raise ValueError("Zakres współrzędnych poza normą")
        except ValueError as e:
            err = Gtk.MessageDialog(
                transient_for=dialog,
                modal=True,
                message_type=Gtk.MessageType.ERROR,
                buttons=Gtk.ButtonsType.OK,
                text=f"Nieprawidłowe współrzędne:\n{e}",
            )
            err.run()
            err.destroy()
            new_lat, new_lon = None, None

    dialog.destroy()
    return new_lat, new_lon


def show_popup(html, location_name):
    import gi
    gi.require_version("Gtk", "3.0")
    try:
        gi.require_version("WebKit2", "4.1")
    except ValueError:
        gi.require_version("WebKit2", "4.0")
    from gi.repository import Gtk, WebKit2, GLib

    win = Gtk.Window(title=f"Pogoda — {location_name}")
    win.set_resizable(True)

    from gi.repository import Gdk
    display = Gdk.Display.get_default()
    monitor = display.get_primary_monitor() or display.get_monitor(0)
    geo = monitor.get_geometry()
    screen_w = geo.width
    screen_h = geo.height

    cfg = load_config()

    # Odczyt zapisanej geometrii lub wartosci domyslne
    win_w = cfg.get("win_w", 720)
    win_h = cfg.get("win_h", 660)

    # Domyslna pozycja: prawy dolny rog (nad trayem), 8px margines
    tray_margin = 8
    default_x = screen_w - win_w - tray_margin
    default_y = screen_h - win_h - tray_margin

    pos_x = cfg.get("win_x", default_x)
    pos_y = cfg.get("win_y", default_y)

    # Zabezpieczenie przed wyjsciem poza ekran po zmianie rozdzielczosci
    pos_x = max(0, min(pos_x, screen_w - win_w))
    pos_y = max(0, min(pos_y, screen_h - win_h))

    win.set_default_size(win_w, win_h)
    win.move(pos_x, pos_y)

    _last_geometry = {}

    def _on_configure(widget, event):
        _last_geometry["x"] = event.x
        _last_geometry["y"] = event.y
        _last_geometry["w"] = event.width
        _last_geometry["h"] = event.height

    def _save_geometry():
        if _last_geometry:
            c = load_config()
            c.update({
                "win_x": _last_geometry["x"],
                "win_y": _last_geometry["y"],
                "win_w": _last_geometry["w"],
                "win_h": _last_geometry["h"],
            })
            save_config(c)

    win.connect("configure-event", _on_configure)
    win.connect("destroy", lambda _: (_save_geometry(), Gtk.main_quit()))

    webview = WebKit2.WebView()
    webview.load_html(html, "file:///")
    webview.connect("close", lambda w: win.destroy())

    def on_decide_policy(wv, decision, decision_type):
        if decision_type == WebKit2.PolicyDecisionType.NAVIGATION_ACTION:
            uri = decision.get_navigation_action().get_request().get_uri()
            if uri.startswith("minoga://change-location"):
                decision.ignore()
                GLib.idle_add(_handle_change_location, wv)
                return True
            if uri.startswith("http://") or uri.startswith("https://"):
                decision.ignore()
                import subprocess
                subprocess.Popen(["xdg-open", uri])
                return True
        return False

    def _handle_change_location(wv):
        new_lat, new_lon = show_location_dialog(win)
        if new_lat is not None:
            global LAT, LON
            LAT, LON = new_lat, new_lon
            c = load_config()
            c.update({"lat": LAT, "lon": LON})
            save_config(c)
            try:
                CACHE_FILE.unlink(missing_ok=True)
            except Exception:
                pass
            _save_geometry()
            win.destroy()
            GLib.idle_add(_restart)
        return False

    def _restart():
        data = load_or_fetch()
        if data:
            loc_name = data.get("custom_location_name", "Nieznana")
            reg_info = data.get("custom_region_info", "—")
            days, current, hourly_by_day, sun_data = parse(data)
            new_html = build_html(days, current, hourly_by_day, sun_data, loc_name, reg_info)
            show_popup(new_html, loc_name)
        return False

    webview.connect("decide-policy", on_decide_policy)

    win.add(webview)
    win.show_all()
    Gtk.main()


def main():
    data = load_or_fetch()
    if data is None:
        try:
            import gi
            gi.require_version("Gtk", "3.0")
            from gi.repository import Gtk
            d = Gtk.MessageDialog(
                message_type=Gtk.MessageType.ERROR,
                buttons=Gtk.ButtonsType.OK,
                text="Nie można pobrać danych.\nSprawdź połączenie sieciowe."
            )
            d.run()
            d.destroy()
        except Exception:
            print("Błąd: brak danych.")
        return

    loc_name = data.get("custom_location_name", "Nieznana")
    reg_info = data.get("custom_region_info", "—")

    days, current, hourly_by_day, sun_data = parse(data)
    html = build_html(days, current, hourly_by_day, sun_data, loc_name, reg_info)
    show_popup(html, loc_name)


if __name__ == "__main__":
    main()
