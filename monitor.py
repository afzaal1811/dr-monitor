import datetime as dt
import json
import os
import random
import time
import gspread
import requests
from google.oauth2.service_account import Credentials

SCOPES = ["https://www.googleapis.com/auth/spreadsheets"]


def load_credentials() -> Credentials:
    raw_json = os.environ.get("GCP_SA_JSON", "").strip()
    if raw_json:
        info = json.loads(raw_json)
        return Credentials.from_service_account_info(info, scopes=SCOPES)
    return Credentials.from_service_account_file("service_account.json", scopes=SCOPES)


creds = load_credentials()
sheet = gspread.authorize(creds).open_by_key(os.environ["SHEET_ID"])

sites_ws = sheet.worksheet("Sites")
hist_ws = sheet.worksheet("DR_History")

today = dt.date.today().isoformat()
rows = hist_ws.get_all_values()
seen_today = {(r[1], r[0]) for r in rows[1:] if len(r) >= 2 and r[6] == "OK"}

last_dr = {}
for r in rows[1:]:
    if len(r) >= 4 and r[2] != "":
        try:
            dr_val = float(r[2])
            dr4_val = float(r[3]) if r[3] != "" else None
            last_dr[r[1]] = (dr_val, dr4_val)
        except ValueError:
            pass

API_URL = "https://getmelinks.com/api/dr-check"
HEADERS = {
    "Content-Type": "application/json",
    "Accept": "application/json, text/plain, */*",
    "Origin": "https://getmelinks.com",
    "Referer": "https://getmelinks.com/dr4-checker/",
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/131.0.0.0 Safari/537.36"
    ),
}


def fetch_dr_dr4(domain: str):
    for attempt in range(3):
        try:
            resp = requests.post(
                API_URL, json={"domain": domain}, headers=HEADERS, timeout=25
            )
            if resp.status_code == 429:
                time.sleep(60 * (attempt + 1))
                continue
            if resp.status_code != 200:
                return None, None, f"HTTP_{resp.status_code}"

            data = resp.json()
            dr3 = data.get("dr3")
            dr4 = data.get("dr4")
            if dr3 is None and dr4 is None:
                return None, None, "EMPTY_RESPONSE"

            return (
                float(dr3) if dr3 is not None else None,
                float(dr4) if dr4 is not None else None,
                "OK",
            )
        except Exception as exc:
            return None, None, f"ERROR: {type(exc).__name__}"

    return None, None, "HTTP_429"


for site in sites_ws.get_all_records():
    domain = str(site.get("domain", "")).strip()
    active = str(site.get("active", "TRUE")).strip().upper() == "TRUE"
    if not domain or not active or (domain, today) in seen_today:
        continue

    dr, dr4, status = fetch_dr_dr4(domain)
    prev_dr, prev_dr4 = last_dr.get(domain, (None, None))
    delta_dr = round(dr - prev_dr, 2) if (dr is not None and prev_dr is not None) else ""
    delta_dr4 = round(dr4 - prev_dr4, 2) if (dr4 is not None and prev_dr4 is not None) else ""

    hist_ws.append_row([
        today,
        domain,
        "" if dr is None else dr,
        "" if dr4 is None else dr4,
        delta_dr,
        delta_dr4,
        status,
        dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
    ])

    if dr is not None:
        last_dr[domain] = (dr, dr4)

    time.sleep(random.uniform(6.0, 12.0))
