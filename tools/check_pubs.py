#!/usr/bin/env python3
"""Daily check of the Army Publishing Directorate (APD) and the DoD forms site.

Writes updates.json (newer editions of the manuals in the app) and forms.json
(the forms shelf), and keeps a copy of each public blank form in forms/.
Runs from .github/workflows/pubs.yml. Standard library only.
"""
import json, os, re, sys, time, html, datetime, urllib.request

APD = "https://armypubs.army.mil/ProductMaps/PubForm/Details.aspx?PUB_ID="
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"}
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# name in the app, APD PUB_ID, date of the edition the app uses (YYYY-MM-DD), note
TRACK = [
    ["TB MED 530", 1006236, "2019-03-01", ""],
    ["AR 30-22", 1004219, "2019-07-17", ""],
    ["DA Pam 30-22", 1005556, "2019-07-17", ""],
    ["ATP 4-41", 105894, "2015-12-31", ""],
    ["ATP 4-25.12", 104111, "2014-04-30", ""],
    ["AR 600-63", 1032874, "2026-04-15", ""],
    ["TC 4-02.3", 105251, "2015-05-06", ""],
    ["TM 10-7360-206-13", 32795, "2002-03-31", ""],
    ["TM 10-7360-226-13&P", 1027986, "2000-11-01", "The CK operator manual is now TM 10-7360-226-10, with field maintenance in TM 10-7360-226-23-1 and -23-2."],
    ["TM 10-7360-211-13&P", 68741, "2006-08-03", ""],
    ["TM 10-7310-281-13&P", 1033851, "2010-05-17", ""],
    ["TM 10-7360-230-13&P", 85410, "2014-12-20", ""],
]

# form, APD PUB_ID (DA) or None, title, direct PDF (DD forms)
FORMS = [
    ["DA Form 2028", 1004927, "Recommended Changes to Publications and Blank Forms", None],
    ["DA Form 2062", 1027889, "Hand Receipt/Shortage Listing", None],
    ["DA Form 2404", 1034422, "Equipment Inspection and Maintenance Worksheet", None],
    ["DA Form 2970", 80316, "Headcount Report", None],
    ["DA Form 3032", 7430, "Signature Headcount Sheet", None],
    ["DA Form 3034", 7432, "Production Schedule", None],
    ["DA Form 3034-2", 80315, "Disposition of Subsistence", None],
    ["DA Form 3161", 1027892, "Request for Issue or Turn-In", None],
    ["DA Form 3234", 80314, "Inventory Record", None],
    ["DA Form 3234-1", 80313, "Monthly Inventory Recap Sheet for DA Form 3234", None],
    ["DA Form 3294", 80317, "Ration Request/Issue/Turn-In Slip", None],
    ["DA Form 3546", 80311, "Control Record for Dining Facility - DD Form 1544", None],
    ["DA Form 3988", 80310, "Equipment Replacement Record", None],
    ["DA Form 4552", 80307, "Kitchen Requisition", None],
    ["DA Form 5457", 59145, "Potable Water Container Inspection", None],
    ["DA Form 5560", 65232, "No Smoking Except in Designated Smoking Areas", None],
    ["DA Form 5560-1", 65231, "Designated Smoking Area", None],
    ["DA Form 5913", 80301, "Strength and Feeder Report", None],
    ["DA Form 5914", 80300, "Ration Control Sheet", None],
    ["DA Form 7454", 80318, "Monthly Earnings and Expenditures Record", None],
    ["DA Form 7455", 80298, "Financial Summary", None],
    ["DA Form 7589", 83801, "Subsistence Vendor Contract Discrepancy Report", None],
    ["DA Form 7800", 1028376, "Risk Management Data Log: Cooking, Holding, Cooling, Reheating", None],
    ["DD Form 200", None, "Financial Liability Investigation of Property Loss", "https://www.esd.whs.mil/Portals/54/Documents/DD/forms/dd/dd0200.pdf"],
    ["DD Form 577", None, "Appointment/Termination Record - Authorized Signature", "https://www.esd.whs.mil/Portals/54/Documents/DD/forms/dd/dd0577.pdf"],
    ["DD Form 1131", None, "Cash Collection Voucher", "https://www.esd.whs.mil/Portals/54/Documents/DD/forms/dd/dd1131.pdf"],
    ["DD Form 1544", None, "Cash Meal Payment Book (controlled form: get it through your food operations sergeant)", ""],
]


def get(url, binary=False, tries=3):
    last = None
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
                b = r.read()
                return (b, r.headers.get("Last-Modified")) if binary else b.decode("utf-8", "replace")
        except Exception as e:  # noqa
            last = e
            time.sleep(3 * (i + 1))
    raise last


def details(pub_id):
    raw = get(APD + str(pub_id))
    text = html.unescape(re.sub(r"<[^>]+>", " ", raw))
    text = re.sub(r"\s+", " ", text)
    m = re.search(r"Pub/Form Date\s*(\d{2})/(\d{2})/(\d{4})", text)
    date = f"{m.group(3)}-{m.group(1)}-{m.group(2)}" if m else None
    pdfs = re.findall(r"""href=['"]((?:\.\./\.\./|/)(?:pub/eforms|epubs/DR_pubs)/[^'"]+\.pdf)['"]""", raw, re.I)
    pdf = None
    if pdfs:
        p = pdfs[0].replace("../../", "/")
        pdf = "https://armypubs.army.mil" + urllib.request.quote(p)
    sup = re.search(r"(SS:[^.]{0,300}\.)", text)
    loc = re.search(r"This publication is located at:\s*(\S+)", text)
    return date, pdf, (sup.group(1).strip() if sup else ""), (loc.group(1) if loc else "")


def nice(d):
    if not d:
        return ""
    y, m, dd = d.split("-")
    return f"{int(dd)} {datetime.date(int(y), int(m), 1).strftime('%B')} {y}"


def load(name, default):
    try:
        with open(os.path.join(ROOT, name)) as f:
            return json.load(f)
    except Exception:
        return default


def main():
    old = load("updates.json", {"items": {}})
    oldf = {f[0]: f for f in load("forms.json", {"forms": []}).get("forms", [])}
    items, errors = {}, []
    for name, pid, appd, note in TRACK:
        prev = old.get("items", {}).get(name, {})
        try:
            date, pdf, sup, loc = details(pid)
        except Exception as e:
            errors.append(f"{name}: {e}")
            if prev:
                items[name] = prev
            continue
        base = prev.get("base") or pdf or ""
        newer = bool(date and date > appd) or bool(pdf and base and pdf != base)
        items[name] = {"date": nice(date), "iso": date, "newer": newer, "url": APD + str(pid),
                       "pdf": pdf or "", "base": base, "note": note or sup, "where": loc}
    os.makedirs(os.path.join(ROOT, "forms"), exist_ok=True)
    forms = []
    for num, pid, title, direct in FORMS:
        slug = num.replace(" ", "_")
        rel = f"forms/{slug}.pdf"
        prev = oldf.get(num)
        date, src = "", direct
        try:
            if pid:
                d, pdf, _, _ = details(pid)
                date, src = nice(d), pdf
            if src:
                need = not os.path.exists(os.path.join(ROOT, rel)) or not prev or prev[4] != src or (pid and prev[3] != date)
                if need:
                    b, lm = get(src, binary=True)
                    if not b.startswith(b"%PDF"):
                        raise ValueError("not a PDF")
                    with open(os.path.join(ROOT, rel), "wb") as f:
                        f.write(b)
                    if not date and lm:
                        date = nice(datetime.datetime.strptime(lm, "%a, %d %b %Y %H:%M:%S %Z").strftime("%Y-%m-%d"))
                elif prev and not date:
                    date = prev[3]
            forms.append([num, title, rel if src and os.path.exists(os.path.join(ROOT, rel)) else "", date, src or ""])
        except Exception as e:
            errors.append(f"{num}: {e}")
            forms.append(prev if prev else [num, title, "", "", src or ""])
    now = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=-5)))
    out = {"checked": now.strftime("%-d %b %Y, %-I:%M %p ET"), "items": items, "errors": errors}
    with open(os.path.join(ROOT, "updates.json"), "w") as f:
        json.dump(out, f, indent=1)
    with open(os.path.join(ROOT, "forms.json"), "w") as f:
        json.dump({"forms": forms}, f, indent=1)
    print(json.dumps(out, indent=1))
    print(f"{len(forms)} forms, {len(errors)} errors")


if __name__ == "__main__":
    main()
