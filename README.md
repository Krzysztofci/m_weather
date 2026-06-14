# m_weather

A lightweight GTK3 weather popup for Linux desktops — designed to be triggered from a panel applet (e.g. XFCE Genmon), showing a polished dark-themed forecast window right above the system tray.

![screenshot placeholder](m_weather.png)

---

## Features

- **Current conditions** — temperature, wind speed, weather description, day/night icon
- **5-day forecast** — high/low temps, precipitation chance, wind, weather icon per day
- **Hourly breakdown** — click any day card to expand the hourly table; today's view starts from the current hour and dynamically extends into the next day when fewer than 7 hours remain
- **Moon phases from API** — real moon phase data from Open-Meteo's astronomy endpoint; night hours display the correct moon emoji (🌑🌒🌓🌔🌕🌖🌗🌘) instead of the sun icon
- **Sunrise/sunset awareness** — icons and hourly rows switch between day and night variants based on actual sunrise/sunset times for your location
- **Location by coordinates** — set any location with a latitude/longitude pair; the place name and region are resolved automatically via reverse geocoding (OpenStreetMap Nominatim)
- **GUI location picker** — change location at any time from within the app, no code editing required
- **Config persistence** — location and window geometry (size + position) are saved across sessions in `~/.config/m_weather.json`
- **Data caching** — weather data is cached for 30 minutes to avoid unnecessary API calls on repeated opens
- **Tray-friendly positioning** — window opens in the bottom-right corner of the screen above the system tray; position is remembered after the first move
- **External links** — Open-Meteo and OpenStreetMap attributions in the footer are clickable, opening in your default browser

---

## Requirements

- Python 3.8+
- GTK3 (`python3-gi`, `gir1.2-gtk-3.0`)
- WebKit2 (`gir1.2-webkit2-4.0` or `gir1.2-webkit2-4.1`)
- Internet access for weather data (Open-Meteo) and reverse geocoding (Nominatim)

On Debian/Ubuntu/Mint:

```bash
sudo apt install python3-gi gir1.2-gtk-3.0 gir1.2-webkit2-4.1
```

If `4.1` is not available:

```bash
sudo apt install gir1.2-webkit2-4.0
```

---

## Usage

Run directly:

```bash
python3 m_weather.py
```

Or bind to a keyboard shortcut / panel button for instant access.

### Genmon (XFCE panel applet)

In the Genmon plugin settings, set the command to:

```bash
python3 /path/to/m_weather.py
```

Set a refresh interval — the script itself handles caching, so the interval only controls how often the applet can trigger a fresh open. Clicking the applet label launches the popup.

---

## Configuration

### Setting your location

By default the app is centered on **Poland** (LAT: 52.068, LON: 19.480).

**Option 1 — from within the app:** click the `📍 lokalizacja` button in the bottom footer. Enter your coordinates and press *Zastosuj*. The window will reload with the new location.

**Option 2 — edit the config file directly:**

```bash
nano ~/.config/m_weather.json
```

```json
{
  "lat": 50.0614,
  "lon": 19.9366
}
```

To find coordinates for any location, go to [openstreetmap.org](https://www.openstreetmap.org), right-click on the map and choose *Show address* — the coordinates appear in the URL or the popup.

### Config file reference

`~/.config/m_weather.json` stores all persistent settings:

| Key | Type | Description |
|-----|------|-------------|
| `lat` | float | Latitude (-90 to 90) |
| `lon` | float | Longitude (-180 to 180) |
| `win_x` | int | Window X position (saved automatically) |
| `win_y` | int | Window Y position (saved automatically) |
| `win_w` | int | Window width (saved automatically) |
| `win_h` | int | Window height (saved automatically) |

Window geometry is saved every time you close the app. Delete the file to reset everything to defaults.

### Cache

Weather data is cached at `~/.cache/m_weather.json` for 30 minutes. To force a fresh fetch:

```bash
rm ~/.cache/m_weather.json
```

The cache is also cleared automatically when you change the location.

---

## Data sources

- **[Open-Meteo](https://open-meteo.com)** — weather forecast and astronomy data (free, no API key required)
- **[OpenStreetMap Nominatim](https://nominatim.openstreetmap.org)** — reverse geocoding for place names (free, no API key required)

---

## License

MIT
