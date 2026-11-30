import os
import time
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from datetime import datetime

# 1. Lista över 18 europeiska skidorter (namn, land, lat, lon, högsta åkhöjd m ö.h.)
RESORTS = [
    {"name": "Chamonix", "country": "Frankrike", "lat": 45.9237, "lon": 6.8694, "elev": 3275},
    {"name": "Val d'Isère", "country": "Frankrike", "lat": 45.4480, "lon": 6.9800, "elev": 3456},
    {"name": "Val Thorens", "country": "Frankrike", "lat": 45.2980, "lon": 6.5800, "elev": 3230},
    {"name": "La Grave", "country": "Frankrike", "lat": 45.0467, "lon": 6.3056, "elev": 3550},
    {"name": "St. Anton", "country": "Österrike", "lat": 47.1296, "lon": 10.2682, "elev": 2811},
    {"name": "Ischgl", "country": "Österrike", "lat": 47.0103, "lon": 10.2881, "elev": 2872},
    {"name": "Sölden", "country": "Österrike", "lat": 46.9655, "lon": 11.0076, "elev": 3340},
    {"name": "Obertauern", "country": "Österrike", "lat": 47.2483, "lon": 13.5586, "elev": 2313},
    {"name": "Engelberg", "country": "Schweiz", "lat": 46.8211, "lon": 8.4013, "elev": 3020},
    {"name": "Verbier", "country": "Schweiz", "lat": 46.0961, "lon": 7.2286, "elev": 3330},
    {"name": "Zermatt", "country": "Schweiz", "lat": 46.0207, "lon": 7.7491, "elev": 3883},
    {"name": "Andermatt", "country": "Schweiz", "lat": 46.6347, "lon": 8.5936, "elev": 2961},
    {"name": "Cervinia", "country": "Italien", "lat": 45.9344, "lon": 7.6311, "elev": 3480},
    {"name": "Cortina d'Ampezzo", "country": "Italien", "lat": 46.5405, "lon": 12.1357, "elev": 2930},
    {"name": "Alagna / Monterosa", "country": "Italien", "lat": 45.8539, "lon": 7.9372, "elev": 3275},
    {"name": "Åre", "country": "Sverige", "lat": 63.3990, "lon": 13.0815, "elev": 1274},
    {"name": "Riksgränsen", "country": "Sverige", "lat": 68.4267, "lon": 18.1264, "elev": 909},
    {"name": "Hemsedal", "country": "Norge", "lat": 60.8628, "lon": 8.5519, "elev": 1450},
]

DASHBOARD_URL = "https://<broryd-star>.github.io/alpinradar-bot/"

def get_session():
    session = requests.Session()
    retry = Retry(
        total=3,
        backoff_factor=2,
        status_forcelist=[429, 500, 502, 503, 504],
    )
    adapter = HTTPAdapter(max_retries=retry)
    session.mount("https://", adapter)
    return session

def fetch_weather_data():
    session = get_session()
    all_data = []
    batch_size = 6  # Hämtar 6 orter åt gången för snabba, stabila svar

    for i in range(0, len(RESORTS), batch_size):
        batch = RESORTS[i:i + batch_size]
        lats = ",".join(str(r["lat"]) for r in batch)
        lons = ",".join(str(r["lon"]) for r in batch)
        elevs = ",".join(str(r["elev"]) for r in batch)

        url = (
            f"https://api.open-meteo.com/v1/forecast?"
            f"latitude={lats}&longitude={lons}&elevation={elevs}"
            f"&daily=snowfall_sum,temperature_2m_max,temperature_2m_min,wind_speed_10m_max,sunshine_duration"
            f"&current=snow_depth"
            f"&past_days=3&forecast_days=4&timezone=Europe%2FBerlin"
        )
        print(f"Hämtar batch {i // batch_size + 1} av {len(RESORTS) // batch_size}...")
        response = session.get(url, timeout=45)
        response.raise_for_status()
        batch_json = response.json()
        
        if isinstance(batch_json, list):
            all_data.extend(batch_json)
        else:
            all_data.append(batch_json)
            
        time.sleep(0.5)  # Liten paus så vi är snälla mot API:et

    return all_data

def analyze_resorts(api_data):
    results = []
    for idx, resort in enumerate(RESORTS):
        data = api_data[idx]
        daily = data["daily"]
        
        # Index 0, 1, 2 = 3 senaste dagarna | Index 3, 4, 5 = 3 kommande dagarna
        past_3d_snow = round(sum(v or 0 for v in daily["snowfall_sum"][0:3]), 1)
        next_3d_snow = round(sum(v or 0 for v in daily["snowfall_sum"][3:6]), 1)
        total_6d_snow = round(past_3d_snow + next_3d_snow, 1)

        # Aktuellt snödjup från 'current' (omvandlas från meter till cm)
        raw_depth = data.get("current", {}).get("snow_depth") or 0
        current_depth_cm = round(raw_depth * 100)

        # Snitt-maxtemperatur och maxvind kommande 3 dagar
        temps = [v for v in daily["temperature_2m_max"][3:6] if v is not None]
        winds = [v for v in daily["wind_speed_10m_max"][3:6] if v is not None]
        avg_max_temp = round(sum(temps) / len(temps), 1) if temps else 0.0
        max_wind = round(max(winds), 1) if winds else 0.0

        # Offpist-poäng (0-100): belönar nysnö + kallsnö, drar av vid stormvind
        offpiste_score = min(100, round(
            (past_3d_snow * 1.4) +
            (next_3d_snow * 1.6) +
            (15 if avg_max_temp < -2 else (5 if avg_max_temp < 1 else -10)) -
            (15 if max_wind > 50 else 0)
        ))
        offpiste_score = max(0, offpiste_score)

        # Pist-poäng (0-100): belönar bra snöbas, minusgrader och måttlig vind
        piste_score = min(100, round(
            min(45, current_depth_cm / 3.5) +
            min(30, total_6d_snow * 0.8) +
            (15 if avg_max_temp < 0 else 0) +
            (10 if max_wind < 30 else 0)
        ))

        # Drevsnö/lavin-indikator
        wind_slab_warning = "⚠️ Hög vindtransport (drevsnö)" if (total_6d_snow > 25 and max_wind > 40) else "Normal vindbild"

        results.append({
            **resort,
            "past_3d_snow": past_3d_snow,
            "next_3d_snow": next_3d_snow,
            "total_6d_snow": total_6d_snow,
            "depth_cm": current_depth_cm,
            "temp": avg_max_temp,
            "wind": max_wind,
            "offpiste_score": offpiste_score,
            "piste_score": piste_score,
            "warning": wind_slab_warning
        })
    return results

def build_html_email(results):
    top_offpiste = sorted(results, key=lambda x: x["offpiste_score"], reverse=True)[:5]
    top_piste = sorted(results, key=lambda x: x["piste_score"], reverse=True)[:5]
    date_str = datetime.now().strftime("%Y-%m-%d")

    def make_rows(items, score_key):
        rows = ""
        for i, r in enumerate(items, 1):
            rows += f"""
            <tr style="border-bottom: 1px solid #e2e8f0;">
                <td style="padding: 10px 8px;"><strong>#{i} {r['name']}</strong><br><span style="color:#64748b;font-size:12px;">{r['country']} ({r['elev']} m)</span></td>
                <td style="padding: 10px 8px; text-align:right;">+{r['past_3d_snow']} cm</td>
                <td style="padding: 10px 8px; text-align:right; color:#0284c7;"><strong>+{r['next_3d_snow']} cm</strong></td>
                <td style="padding: 10px 8px; text-align:right;">{r['temp']}°C / {r['wind']} km/h</td>
                <td style="padding: 10px 8px; text-align:right;"><span style="background:#0f172a;color:#fff;padding:3px 8px;border-radius:12px;font-weight:bold;">{r[score_key]}/100</span></td>
            </tr>
            """
        return rows

    html = f"""
    <div style="font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; max-width: 650px; margin: 0 auto; color: #1e293b;">
        <div style="background: #0f172a; color: white; padding: 24px; border-radius: 12px 12px 0 0;">
            <h1 style="margin: 0; font-size: 22px;">❄️ AlpinRadar Europa – Söndagsrapport</h1>
            <p style="margin: 6px 0 0; color: #94a3b8; font-size: 14px;">Genererad {date_str} • 3 dagar historik + 3 dagars prognos</p>
        </div>
        
        <div style="padding: 20px; border: 1px solid #e2e8f0; border-top: none; border-radius: 0 0 12px 12px;">
            <h2 style="font-size: 18px; color: #0284c7; margin-top: 0;">🏔️ Topp 5: Bäst för Offpist & Puder</h2>
            <table style="width: 100%; border-collapse: collapse; font-size: 14px; margin-bottom: 28px;">
                <thead>
                    <tr style="background: #f8fafc; text-align: left; color: #475569; font-size: 12px;">
                        <th style="padding: 8px;">Ort</th>
                        <th style="padding: 8px; text-align:right;">Senaste 3d</th>
                        <th style="padding: 8px; text-align:right;">Kommande 3d</th>
                        <th style="padding: 8px; text-align:right;">Temp / Vind</th>
                        <th style="padding: 8px; text-align:right;">Index</th>
                    </tr>
                </thead>
                <tbody>{make_rows(top_offpiste, 'offpiste_score')}</tbody>
            </table>

            <h2 style="font-size: 18px; color: #059669;">🎿 Topp 5: Bäst för Piståkning</h2>
            <table style="width: 100%; border-collapse: collapse; font-size: 14px; margin-bottom: 20px;">
                <thead>
                    <tr style="background: #f8fafc; text-align: left; color: #475569; font-size: 12px;">
                        <th style="padding: 8px;">Ort</th>
                        <th style="padding: 8px; text-align:right;">Senaste 3d</th>
                        <th style="padding: 8px; text-align:right;">Kommande 3d</th>
                        <th style="padding: 8px; text-align:right;">Temp / Vind</th>
                        <th style="padding: 8px; text-align:right;">Index</th>
                    </tr>
                </thead>
                <tbody>{make_rows(top_piste, 'piste_score')}</tbody>
            </table>

        <div style="text-align: center; margin: 24px 0;">
                <a href="{DASHBOARD_URL}" style="background: #0284c7; color: #ffffff; text-decoration: none; padding: 12px 24px; border-radius: 8px; font-weight: bold; font-size: 15px; display: inline-block;">
                    📊 Öppna Live Dashboard & Grafer →
                </a>
            </div>

            <p style="font-size: 12px; color: #64748b; border-top: 1px solid #e2e8f0; padding-top: 14px;">
                <strong>Obs för offpist:</strong> Kontrollera alltid lokal lavinprognos (EAWS / Varsom) innan du lämnar pistade nedfarter. Drevsnövarning för toppvalet ({top_offpiste[0]['name']}): <em>{top_offpiste[0]['warning']}</em>.
            </p>
        </div>
    </div>
    """
    return html, top_offpiste[0]["name"], top_offpiste[0]["total_6d_snow"]

def send_email(html_content, top_resort, top_snow):
    api_key = os.environ["RESEND_API_KEY"]
    recipient = os.environ["RECIPIENT_EMAIL"]

    res = requests.post(
        "https://api.resend.com/emails",
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json"
        },
        json={
            "from": "AlpinRadar <onboarding@resend.dev>",
            "to": [recipient],
            "subject": f"❄️ Snörapport: {top_resort} toppar med {top_snow} cm snö",
            "html": html_content
        },
        timeout=20
    )
    if not res.ok:
        print("Fel från Resend:", res.status_code, res.text)
    res.raise_for_status()
    print("Mejl skickat! Svar:", res.json())

if __name__ == "__main__":
    raw_data = fetch_weather_data()
    analyzed = analyze_resorts(raw_data)
    html, winner, snow = build_html_email(analyzed)
    send_email(html, winner, snow)
