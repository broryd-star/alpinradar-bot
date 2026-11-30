import os
import time
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from datetime import datetime

# Länk till din GitHub Pages-dashboard
DASHBOARD_URL = "https://broryd-star.github.io/alpinradar-bot/"

# Lista över 18 europeiska skidorter med både pisthöjd (piste_elev) och topphöjd (top_elev)
RESORTS = [
    {"name": "Chamonix", "country": "Frankrike", "lat": 45.9237, "lon": 6.8694, "piste_elev": 2000, "top_elev": 3275},
    {"name": "Val d'Isère", "country": "Frankrike", "lat": 45.4480, "lon": 6.9800, "piste_elev": 2300, "top_elev": 3456},
    {"name": "Val Thorens", "country": "Frankrike", "lat": 45.2980, "lon": 6.5800, "piste_elev": 2300, "top_elev": 3230},
    {"name": "La Grave", "country": "Frankrike", "lat": 45.0467, "lon": 6.3056, "piste_elev": 2100, "top_elev": 3550},
    {"name": "St. Anton", "country": "Österrike", "lat": 47.1296, "lon": 10.2682, "piste_elev": 1850, "top_elev": 2811},
    {"name": "Ischgl", "country": "Österrike", "lat": 47.0103, "lon": 10.2881, "piste_elev": 2000, "top_elev": 2872},
    {"name": "Sölden", "country": "Österrike", "lat": 46.9655, "lon": 11.0076, "piste_elev": 2100, "top_elev": 3340},
    {"name": "Obertauern", "country": "Österrike", "lat": 47.2483, "lon": 13.5586, "piste_elev": 1750, "top_elev": 2313},
    {"name": "Engelberg", "country": "Schweiz", "lat": 46.8211, "lon": 8.4013, "piste_elev": 1800, "top_elev": 3020},
    {"name": "Verbier", "country": "Schweiz", "lat": 46.0961, "lon": 7.2286, "piste_elev": 2200, "top_elev": 3330},
    {"name": "Zermatt", "country": "Schweiz", "lat": 46.0207, "lon": 7.7491, "piste_elev": 2500, "top_elev": 3883},
    {"name": "Andermatt", "country": "Schweiz", "lat": 46.6347, "lon": 8.5936, "piste_elev": 1900, "top_elev": 2961},
    {"name": "Cervinia", "country": "Italien", "lat": 45.9344, "lon": 7.6311, "piste_elev": 2300, "top_elev": 3480},
    {"name": "Cortina d'Ampezzo", "country": "Italien", "lat": 46.5405, "lon": 12.1357, "piste_elev": 1800, "top_elev": 2930},
    {"name": "Alagna / Monterosa", "country": "Italien", "lat": 45.8539, "lon": 7.9372, "piste_elev": 2050, "top_elev": 3275},
    {"name": "Åre", "country": "Sverige", "lat": 63.3990, "lon": 13.0815, "piste_elev": 750, "top_elev": 1274},
    {"name": "Riksgränsen", "country": "Sverige", "lat": 68.4267, "lon": 18.1264, "piste_elev": 600, "top_elev": 909},
    {"name": "def send_email(html_content, top_resort, top_snow):
    api_key = os.environ["RESEND_API_KEY"]
    recipients = [email.strip() for email in os.environ["RECIPIENT_EMAIL"].split(",") if email.strip()]

    res = requests.post(
        "https://api.resend.com/emails",
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json"
        },
        json={
            "from": "Go2snow <onboarding@resend.dev>",
            "to": recipients,
            "subject": f"❄️ Snörapport: {top_resort} toppar med {top_snow} cm snö (6d)",
            "html": html_content
        },
        timeout=20
    )
    if not res.ok:
        print("Fel från Resend:", res.status_code, res.text)
    res.raise_for_status()
    print("Mejl skickat! Svar:", res.json())Hemsedal", "country": "Norge", "lat": 60.8628, "lon": 8.5519, "piste_elev": 950, "top_elev": 1450},
]

def get_session():
    session = requests.Session()
    retry = Retry(total=3, backoff_factor=2, status_forcelist=[429, 500, 502, 503, 504])
    session.mount("https://", HTTPAdapter(max_retries=retry))
    return session

def fetch_batch(session, elev_key, include_daily):
    all_data = []
    batch_size = 6
    for i in range(0, len(RESORTS), batch_size):
        batch = RESORTS[i:i + batch_size]
        lats = ",".join(str(r["lat"]) for r in batch)
        lons = ",".join(str(r["lon"]) for r in batch)
        elevs = ",".join(str(r[elev_key]) for r in batch)

        params = (
            "daily=snowfall_sum,temperature_2m_max,wind_speed_10m_max&current=snow_depth&past_days=3&forecast_days=4&timezone=Europe%2FBerlin"
            if include_daily else "current=snow_depth"
        )
        url = f"https://api.open-meteo.com/v1/forecast?latitude={lats}&longitude={lons}&elevation={elevs}&{params}"
        res = session.get(url, timeout=45)
        res.raise_for_status()
        json_data = res.json()
        all_data.extend(json_data if isinstance(json_data, list) else [json_data])
        time.sleep(0.4)
    return all_data

def analyze_resorts():
    session = get_session()
    top_data = fetch_batch(session, "top_elev", include_daily=True)
    piste_data = fetch_batch(session, "piste_elev", include_daily=False)

    results = []
    for idx, resort in enumerate(RESORTS):
        daily = top_data[idx]["daily"]
        past_3d_snow = round(sum(v or 0 for v in daily["snowfall_sum"][0:3]), 1)
        next_3d_snow = round(sum(v or 0 for v in daily["snowfall_sum"][3:6]), 1)
        total_6d_snow = round(past_3d_snow + next_3d_snow, 1)

        offpiste_depth_cm = round((top_data[idx].get("current", {}).get("snow_depth") or 0) * 100)
        piste_depth_cm = round((piste_data[idx].get("current", {}).get("snow_depth") or 0) * 100)

        temps = [v for v in daily["temperature_2m_max"][3:6] if v is not None]
        winds = [v for v in daily["wind_speed_10m_max"][3:6] if v is not None]
        avg_temp = round(sum(temps) / len(temps), 1) if temps else 0.0
        max_wind = round(max(winds), 1) if winds else 0.0

        results.append({
            **resort,
            "past_3d_snow": past_3d_snow,
            "next_3d_snow": next_3d_snow,
            "total_6d_snow": total_6d_snow,
            "piste_depth_cm": piste_depth_cm,
            "offpiste_depth_cm": offpiste_depth_cm,
            "temp": avg_temp,
            "wind": max_wind,
        })
    return results

def build_html_email(results):
    # Sortera fram vinnarna för toppkorten och topp 10-listan
    by_total_snow = sorted(results, key=lambda x: x["total_6d_snow"], reverse=True)
    most_next_3d = sorted(results, key=lambda x: x["next_3d_snow"], reverse=True)[0]
    deepest_offpiste = sorted(results, key=lambda x: x["offpiste_depth_cm"], reverse=True)[0]
    deepest_piste = sorted(results, key=lambda x: x["piste_depth_cm"], reverse=True)[0]

    date_str = datetime.now().strftime("%Y-%m-%d")

    rows = ""
    for i, r in enumerate(by_total_snow[:10], 1):
        bg_color = "#ffffff" if i % 2 == 1 else "#f8fafc"
        rows += f"""
        <tr style="background-color: {bg_color}; border-bottom: 1px solid #e2e8f0;">
            <td style="padding: 12px 8px;">
                <strong style="color: #0f172a; font-size: 14px;">{i}. {r['name']}</strong><br>
                <span style="color: #64748b; font-size: 11px;">{r['country']} • Pist {r['piste_elev']}m / Topp {r['top_elev']}m</span>
            </td>
            <td style="padding: 12px 6px; text-align: right; color: #059669; font-weight: bold;">{r['piste_depth_cm']} cm</td>
            <td style="padding: 12px 6px; text-align: right; color: #4f46e5; font-weight: bold;">{r['offpiste_depth_cm']} cm</td>
            <td style="padding: 12px 6px; text-align: right; color: #475569;">+{r['past_3d_snow']} cm</td>
            <td style="padding: 12px 6px; text-align: right; color: #0284c7; font-weight: bold;">+{r['next_3d_snow']} cm</td>
            <td style="padding: 12px 8px; text-align: right; color: #475569; font-size: 12px;">{r['temp']}°C<br>{r['wind']} km/h</td>
        </tr>
        """

    # Varningstext om mycket snö + hård vind på toppvalet
    top_resort = by_total_snow[0]
    wind_note = (
        f"⚠️ <strong>Drevsnövarning i {top_resort['name']}:</strong> Kraftig vind ({top_resort['wind']} km/h) i kombination med nysnö skapar instabila drevsnöflak utanför pist."
        if (top_resort["total_6d_snow"] > 25 and top_resort["wind"] > 40)
        else f"ℹ️ <strong>Vindbild i {top_resort['name']}:</strong> Maxvind {top_resort['wind']} km/h kommande 3 dagar."
    )

    html = f"""
    <div style="font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif; max-width: 680px; margin: 0 auto; background-color: #f1f5f9; padding: 16px;">
        <div style="background-color: #ffffff; border-radius: 14px; overflow: hidden; box-shadow: 0 4px 12px rgba(15, 23, 42, 0.08);">
            
            <!-- Header -->
            <div style="background: linear-gradient(135deg, #0f172a 0%, #1e293b 100%); color: #ffffff; padding: 28px 24px;">
                <div style="color: #38bdf8; font-size: 11px; font-weight: bold; letter-spacing: 1px; text-transform: uppercase;">AlpinRadar Europa • Veckorapport</div>
                <h1 style="margin: 6px 0 4px; font-size: 24px; font-weight: 800;">❄️ Snöläget i Alperna & Skandinavien</h1>
                <p style="margin: 0; color: #94a3b8; font-size: 13px;">Uppdaterad {date_str} • Snödjup i/utanför pist samt 6-dagars snöfönster</p>
            </div>

            <!-- 3 Highlight-kort -->
            <div style="padding: 20px 24px 8px;">
                <table style="width: 100%; border-collapse: separate; border-spacing: 8px 0; margin: 0 -8px;">
                    <tr>
                        <td style="width: 33%; background: #f0f9ff; border: 1px solid #bae6fd; border-radius: 10px; padding: 12px; vertical-align: top;">
                            <div style="font-size: 11px; font-weight: bold; color: #0284c7; text-transform: uppercase;">❄️ Mest Snö (3d)</div>
                            <div style="font-size: 16px; font-weight: 800; color: #0f172a; margin-top: 4px;">{most_next_3d['name']}</div>
                            <div style="font-size: 13px; color: #0369a1; font-weight: bold;">+{most_next_3d['next_3d_snow']} cm</div>
                        </td>
                        <td style="width: 33%; background: #eef2ff; border: 1px solid #c7d2fe; border-radius: 10px; padding: 12px; vertical-align: top;">
                            <div style="font-size: 11px; font-weight: bold; color: #4f46e5; text-transform: uppercase;">🏔️ Djupast Offpist</div>
                            <div style="font-size: 16px; font-weight: 800; color: #0f172a; margin-top: 4px;">{deepest_offpiste['name']}</div>
                            <div style="font-size: 13px; color: #4338ca; font-weight: bold;">{deepest_offpiste['offpiste_depth_cm']} cm</div>
                        </td>
                        <td style="width: 33%; background: #ecfdf5; border: 1px solid #a7f3d0; border-radius: 10px; padding: 12px; vertical-align: top;">
                            <div style="font-size: 11px; font-weight: bold; color: #059669; text-transform: uppercase;">🎿 Djupast i Pist</div>
                            <div style="font-size: 16px; font-weight: 800; color: #0f172a; margin-top: 4px;">{deepest_piste['name']}</div>
                            <div style="font-size: 13px; color: #047857; font-weight: bold;">{deepest_piste['piste_depth_cm']} cm</div>
                        </td>
                    </tr>
                </table>
            </div>

            <!-- Huvudtabell -->
            <div style="padding: 16px 24px;">
                <h2 style="font-size: 16px; color: #0f172a; margin: 0 0 12px;">Topp 10: Mest nysnö (senaste 3 + kommande 3 dagar)</h2>
                <table style="width: 100%; border-collapse: collapse; font-size: 13px;">
                    <thead>
                        <tr style="background-color: #f1f5f9; color: #475569; font-size: 11px; text-transform: uppercase;">
                            <th style="padding: 10px 8px; text-align: left;">Skidort</th>
                            <th style="padding: 10px 6px; text-align: right;">I pist</th>
                            <th style="padding: 10px 6px; text-align: right;">Utanför</th>
                            <th style="padding: 10px 6px; text-align: right;">Senaste 3d</th>
                            <th style="padding: 10px 6px; text-align: right;">Kommande 3d</th>
                            <th style="padding: 10px 8px; text-align: right;">Temp/Vind</th>
                        </tr>
                    </thead>
                    <tbody>
                        {rows}
                    </tbody>
                </table>

                <!-- CTA-knapp till Live Dashboard -->
                <div style="text-align: center; margin: 28px 0 20px;">
                    <a href="{DASHBOARD_URL}" style="background-color: #0284c7; color: #ffffff; text-decoration: none; padding: 14px 28px; border-radius: 10px; font-weight: bold; font-size: 15px; display: inline-block;">
                        📊 Öppna Live Dashboard & Alla 18 Orter →
                    </a>
                </div>

                <!-- Lavin- & vindnotis -->
                <div style="background-color: #f8fafc; border-left: 3px solid #94a3b8; padding: 12px 14px; font-size: 12px; color: #475569; border-radius: 0 8px 8px 0;">
                    {wind_note}<br>
                    <span style="color: #64748b;">Kontrollera alltid lokal lavinprognos (EAWS / Varsom) innan du lämnar pistade nedfarter.</span>
                </div>
            </div>

        </div>
    </div>
    """
    return html, top_resort["name"], top_resort["total_6d_snow"]

def send_email(html_content, top_resort, top_snow):
    api_key = os.environ["BREVO_API_KEY"]
    list_id = 2  # ID på din kontaktlista i Brevo
    sender_email = "DIN_EGEN_EPOST@GMAIL.COM"  # Byt till din registrerade e-post i Brevo

    headers = {
        "api-key": api_key,
        "Content-Type": "application/json",
        "Accept": "application/json"
    }

    # 1. Hämta alla aktiva prenumeranter från din Brevo-lista
    contacts_res = requests.get(f"https://api.brevo.com/v3/contacts/lists/{list_id}/contacts", headers=headers, timeout=15)
    contacts_res.raise_for_status()
    subscribers = [{"email": c["email"]} for c in contacts_res.json().get("contacts", []) if not c.get("emailBlacklisted")]

    if not subscribers:
        print("Inga prenumeranter i listan än.")
        return

    # 2. Skicka mejlet till alla i listan (med BCC så ingen ser varandras adresser)
    payload = {
        "sender": {"name": "AlpinRadar Europa", "email": sender_email},
        "to": [{"email": sender_email}],
        "bcc": subscribers,
        "subject": f"❄️ Snörapport: {top_resort} toppar med {top_snow} cm snö (6d)",
        "htmlContent": html_content
    }

    res = requests.post("https://api.brevo.com/v3/smtp/email", headers=headers, json=payload, timeout=20)
    if not res.ok:
        print("Fel från Brevo:", res.status_code, res.text)
    res.raise_for_status()
    print(f"Mejl skickat till {len(subscribers)} prenumeranter!")
        },
        timeout=20
    )
    if not res.ok:
        print("Fel från Resend:", res.status_code, res.text)
    res.raise_for_status()
    print("Mejl skickat! Svar:", res.json())

if __name__ == "__main__":
    analyzed = analyze_resorts()
    html, winner, snow = build_html_email(analyzed)
    send_email(html, winner, snow)
