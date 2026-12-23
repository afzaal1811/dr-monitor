import datetime as dt
import os
import gspread
from google.oauth2.service_account import Credentials

SCOPES = ["https://www.googleapis.com/auth/spreadsheets"]
creds = Credentials.from_service_account_file("service_account.json", scopes=SCOPES)
sheet = gspread.authorize(creds).open_by_key(os.environ["SHEET_ID"])

sites_ws = sheet.worksheet("Sites")
hist_ws = sheet.worksheet("DR_History")

today = dt.date.today().isoformat()
rows = hist_ws.get_all_values()
seen_today = {(r[1], r[0]) for r in rows[1:] if len(r) >= 2}

last_dr = {}
for r in rows[1:]:
    if len(r) >= 4 and r[2] != "":
        try:
            dr_val = float(r[2])
            dr4_val = float(r[3]) if r[3] != "" else None
            last_dr[r[1]] = (dr_val, dr4_val)
        except ValueError:
            pass


def fetch_dr_dr4(domain: str):
    # Pehla test run Sheet connection check ke liye hai;
    # baad mein getmelinks.com/dr4-checker/ ka parser yahan add hoga.
    return None, None, "PENDING_CHECKER"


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