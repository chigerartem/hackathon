"""Reference data: external organisations, legal catalogues, medical catalogue (English with German legal terms)."""
from __future__ import annotations

from common import CITIES, add, address, chance, city, fake, nid, phone, pick_city, r, slug

POOL: dict[str, list[dict]] = {}

KRANKENKASSEN = ["AOK Rheinland/Hamburg", "Techniker Krankenkasse", "BARMER", "DAK-Gesundheit", "IKK classic", "KKH Kaufmännische Krankenkasse"]
BANKS = [("Sparkasse KölnBonn", "COLSDE33XXX"), ("Kreissparkasse Köln", "COKSDE33XXX"), ("Volksbank Köln Bonn eG", "GENODED1VBK"),
         ("Postbank", "PBNKDEFFXXX"), ("Commerzbank", "COBADEFFXXX")]
HEIME = ["Seniorenzentrum Am Rheinpark", "Haus St. Anna", "Seniorenresidenz Sonnenhof", "Altenzentrum Lindenhof",
         "Pflegezentrum Am Stadtwald", "Haus Rosengarten", "Seniorenhaus St. Josef", "Pflegeheim Kastanienhof", "Wohnstift Rheinaue"]
WOHNHEIME = ["Wohnhaus Regenbogen", "Wohngemeinschaft Brücke", "Wohnheim Am Mühlenbach", "Haus Lebensweg",
             "Soziotherapeutisches Zentrum Neuanfang", "Wohnverbund Rheinblick"]
WFBM = ["Rheinwerk Werkstätten gGmbH", "Lindenhof-Werkstätten gGmbH", "Werkstatt Brückenschlag gGmbH"]
KLINIKEN = [("Klinikum Rheinufer", "Hospital"), ("St.-Elisabeth-Krankenhaus", "Hospital"), ("Evangelisches Klinikum Domblick", "Hospital"),
            ("Fachklinik für Psychiatrie und Psychotherapie Am Waldrand", "Psychiatric hospital"),
            ("Zentrum für seelische Gesundheit Rhein", "Psychiatric hospital")]
VERMIETER = ["Rheinische Wohnungsbau eG", "Wohnungsgenossenschaft Am Dom eG", "Stadtbau Wohnen GmbH",
             "Rheinblick Immobilien GmbH", "Siedlungsbau Nord eG", "Gemeinnützige Wohnstätten Rhein eG"]
SHOPS = ["REWE", "ALDI SÜD", "Lidl", "EDEKA", "Netto Marken-Discount", "PENNY", "dm-drogerie markt", "Rossmann", "Bäckerei Schmitz", "KiK", "Kiosk am Bahnhof"]
CREDITOR_FIRMS = [("Mobile phone contract", "FunkNetz Mobil GmbH"), ("Mail-order purchase", "Versandhaus Weststern GmbH"),
                  ("Debt collection", "Rhein-Ruhr Inkasso GmbH"), ("Debt collection", "Credita Forderungsmanagement GmbH"),
                  ("Consumer loan", "Sofortkredit Bank AG"), ("Gym membership", "FitPoint Studios GmbH")]

SCOPES = {
    "V": "Asset management (Vermögenssorge)",
    "G": "Health care (Gesundheitssorge)",
    "A": "Determination of residence (Aufenthaltsbestimmung)",
    "B": "Representation before authorities, insurers and benefit agencies (Behördenangelegenheiten)",
    "W": "Housing matters (Wohnungsangelegenheiten)",
    "H": "Dealings with care facilities (Heim- und Wohnvertragsangelegenheiten)",
    "P": "Receiving, opening and withholding mail (Postangelegenheiten)",
    "U": "Decisions on placement and measures depriving liberty (Unterbringung, § 1831 BGB)",
}

RESIDENCE = {
    "own": "Own flat",
    "assisted": "Assisted living (Betreutes Wohnen)",
    "home": "Nursing home (Pflegeheim)",
    "supported": "Supported housing (besondere Wohnform, Eingliederungshilfe)",
    "family": "Living with relatives",
    "homeless": "Homeless – emergency shelter (Notunterkunft)",
}

# ICD-10-GM -> (English description, treating specialty, [(drug, dose, schedule)])
ICD = {
    "G30.1": ("Alzheimer's disease with late onset", "Neurology", [("Donepezil", "10 mg", "0-0-1"), ("Memantine", "20 mg", "1-0-0")]),
    "F01.3": ("Mixed cortical and subcortical vascular dementia", "Neurology", [("Acetylsalicylic acid", "100 mg", "1-0-0")]),
    "F03": ("Unspecified dementia", "Neurology", [("Melperone", "25 mg", "0-0-1")]),
    "F06.7": ("Mild cognitive disorder", "Neurology", []),
    "I10.90": ("Essential hypertension", "General practice", [("Ramipril", "5 mg", "1-0-0"), ("Amlodipine", "5 mg", "1-0-0")]),
    "E11.90": ("Type 2 diabetes mellitus without complications", "General practice", [("Metformin", "1000 mg", "1-0-1")]),
    "I48.9": ("Atrial fibrillation, unspecified", "Internal medicine", [("Apixaban", "5 mg", "1-0-1"), ("Bisoprolol", "2.5 mg", "1-0-0")]),
    "E78.0": ("Pure hypercholesterolaemia", "General practice", [("Atorvastatin", "20 mg", "0-0-1")]),
    "J44.99": ("Chronic obstructive pulmonary disease", "Internal medicine", [("Tiotropium (inhaled)", "18 µg", "1-0-0")]),
    "M17.1": ("Primary bilateral gonarthrosis", "Orthopaedics", [("Metamizole", "500 mg", "as needed, max. 4x daily")]),
    "N39.48": ("Other specified urinary incontinence", "Urology", []),
    "H91.9": ("Hearing loss, unspecified", "General practice", []),
    "F20.0": ("Paranoid schizophrenia", "Psychiatry", [("Olanzapine", "10 mg", "0-0-1")]),
    "F31.6": ("Bipolar affective disorder, current episode mixed", "Psychiatry", [("Lithium carbonate", "450 mg", "1-0-1"), ("Quetiapine", "100 mg", "0-0-1")]),
    "F33.2": ("Recurrent depressive disorder, current episode severe", "Psychiatry", [("Sertraline", "100 mg", "1-0-0"), ("Mirtazapine", "15 mg", "0-0-1")]),
    "F60.31": ("Emotionally unstable personality disorder, borderline type", "Psychiatry", [("Quetiapine", "25 mg", "as needed")]),
    "F12.2": ("Cannabis dependence syndrome", "Psychiatry", []),
    "F17.2": ("Tobacco dependence syndrome", "General practice", []),
    "E66.90": ("Obesity", "General practice", []),
    "F10.2": ("Alcohol dependence syndrome", "Psychiatry", [("Thiamine (vitamin B1)", "100 mg", "1-0-0")]),
    "F10.6": ("Alcohol-induced amnesic syndrome (Korsakoff)", "Neurology", [("Thiamine (vitamin B1)", "100 mg", "1-0-1")]),
    "K70.3": ("Alcoholic cirrhosis of the liver", "Internal medicine", [("Spironolactone", "50 mg", "1-0-0"), ("Lactulose", "10 ml", "1-0-1")]),
    "F70.1": ("Mild intellectual disability with significant behavioural impairment", "Psychiatry", [("Risperidone", "1 mg", "0-0-1")]),
    "F71.0": ("Moderate intellectual disability", "Psychiatry", []),
    "F72.0": ("Severe intellectual disability", "Psychiatry", []),
    "Q90.9": ("Down syndrome, unspecified", "General practice", []),
    "E03.9": ("Hypothyroidism, unspecified", "General practice", [("Levothyroxine", "50 µg", "1-0-0 (fasting)")]),
    "G40.9": ("Epilepsy, unspecified", "Neurology", [("Levetiracetam", "500 mg", "1-0-1")]),
    "I69.3": ("Sequelae of cerebral infarction", "Neurology", [("Acetylsalicylic acid", "100 mg", "1-0-0"), ("Atorvastatin", "40 mg", "0-0-1")]),
    "T90.5": ("Sequelae of intracranial injury", "Neurology", [("Levetiracetam", "500 mg", "1-0-1")]),
    "R47.0": ("Dysphasia and aphasia", "Neurology", []),
    "G81.9": ("Hemiplegia, unspecified", "Neurology", [("Baclofen", "10 mg", "1-1-1")]),
}
GERIATRIC = ["I10.90", "E11.90", "I48.9", "E78.0", "M17.1", "N39.48", "H91.9", "J44.99"]
PFLEGEGELD = {0: 0, 1: 0, 2: 347, 3: 599, 4: 800, 5: 990}
AIDS = ["Rollator", "Care bed", "Incontinence supplies", "Hearing aid", "Wheelchair", "Shower chair", "Home emergency call system", "Glasses"]

# Simplified monthly flat rates in EUR, modelled on the VBVG annex (Table C: university-qualified guardians).
# Keys: (residence: "stationary"/"ambulant", means: "mittellos"/"vermoegend") -> rates for months 1-3, 4-6, 7-12, 13-24, 25+
VBVG_RATES = {
    ("ambulant", "vermoegend"): [706, 550, 482, 402, 381],
    ("ambulant", "mittellos"): [532, 401, 355, 299, 279],
    ("stationary", "vermoegend"): [513, 367, 325, 268, 247],
    ("stationary", "mittellos"): [389, 282, 247, 206, 190],
}


def org(name: str, kind: str, c: dict | None = None, specialty: str = "") -> dict:
    c = c or pick_city()
    a = address(c)
    o = add("organizations", {
        "id": nid("ORG"), "name": name, "type": kind, "specialty": specialty,
        "street": a["street"], "postcode": a["plz"], "city": a["city"], "phone": phone(c),
        "email": f"{'praxis' if kind == 'Medical practice' else 'kontakt'}@{slug(name)[:40]}.example",
    })
    POOL.setdefault(specialty or kind, []).append(o)
    return o


def near(kind: str, city_name: str) -> dict:
    cands = [o for o in POOL[kind] if o["city"] == city_name] or POOL[kind]
    return r.choice(cands)


def by_name(name: str) -> dict:
    from common import DB
    return next(o for o in DB["organizations"] if o["name"] == name)


def build_reference() -> None:
    for c in CITIES:
        a = address(c)
        add("courts", {
            "id": nid("CRT", 2), "name": f"Amtsgericht {c['name']} – Betreuungsgericht", "city": c["name"],
            "street": a["street"], "postcode": a["plz"], "phone": phone(c),
            "email": f"betreuung@ag-{slug(c['name'])}.example",
            "judges": [f"{fake.first_name()} {fake.last_name()}" for _ in range(3)],
            "rechtspfleger": [f"{fake.first_name()} {fake.last_name()}" for _ in range(2)],
            "case_prefix": r.randint(10, 79),
        })
        for kind, name in [("Jobcenter", f"Jobcenter {c['name']}"), ("Social welfare office", f"Stadt {c['name']} – Amt für Soziales"),
                           ("Housing benefit office", f"Stadt {c['name']} – Wohngeldstelle"),
                           ("Guardianship authority", f"Stadt {c['name']} – Betreuungsbehörde"),
                           ("Disability office", f"Stadt {c['name']} – Schwerbehindertenangelegenheiten"),
                           ("Residents' registration office", f"Stadt {c['name']} – Bürgeramt"),
                           ("Energy supplier", f"Stadtwerke {c['name']}"), ("Fines office", f"Stadt {c['name']} – Bußgeldstelle"),
                           ("Emergency shelter", f"Stadt {c['name']} – Wohnungslosenhilfe")]:
            org(name, kind, c)
    org("Deutsche Rentenversicherung Rheinland", "Pension insurance", city("Köln"))
    for n in KRANKENKASSEN:
        org(n, "Health insurance")
    for n, bic in BANKS:
        o = org(n, "Bank")
        o["specialty"] = bic
    org("Landschaftsverband Rheinland (LVR)", "Integration assistance agency", city("Köln"))
    org("ARD ZDF Deutschlandradio Beitragsservice", "Broadcasting fee service", city("Köln"))
    org("Medizinischer Dienst Nordrhein", "Medical service", city("Köln"))
    for spec, n in [("General practice", 16), ("Psychiatry", 7), ("Neurology", 5), ("Internal medicine", 4), ("Orthopaedics", 2), ("Urology", 2)]:
        for _ in range(n):
            org(f"Praxis Dr. med. {fake.first_name()} {fake.last_name()}", "Medical practice", specialty=spec)
    for _ in range(9):
        org(r.choice(["Ambulanter Pflegedienst ", "Pflegeteam ", "Häusliche Krankenpflege "]) + fake.last_name(), "Home care service")
    for n in HEIME:
        org(n, "Nursing home")
    for n in WOHNHEIME:
        org(n, "Supported housing")
    for n in WFBM:
        org(n, "Sheltered workshop (WfbM)")
    for n, t in KLINIKEN:
        org(n, t, city("Köln") if chance(0.6) else None)
    for n in VERMIETER:
        org(n, "Landlord")
    for _, n in CREDITOR_FIRMS:
        org(n, "Creditor")
    org("Rheinland Versicherung AG", "Insurer", city("Köln"))
    org("Sozialpsychiatrischer Dienst (SpDi)", "Social psychiatric service", city("Köln"))
    org("Schuldnerberatung der Stadt Köln", "Debt counselling", city("Köln"))


def court_for(city_name: str) -> dict:
    from common import DB
    return next(c for c in DB["courts"] if c["city"] == city_name)
