#!/usr/bin/env python3
"""Seed L4: crops + universal nutrient/abiotic templates."""
import os, json, csv, io, requests

SUPA_URL = os.environ.get("SUPABASE_URL", "https://pxvtvtwlpzwlkdoxjrep.supabase.co")
SVC_KEY  = os.environ.get("SUPABASE_SERVICE_KEY", "")
HEADERS = {"apikey": SVC_KEY, "Authorization": "Bearer " + SVC_KEY,
           "Content-Type": "application/json", "Prefer": "resolution=merge-duplicates,return=representation"}

CROPS_CSV = """crop_key,common_name,scientific_name,taxon_group
maize,Maize,Zea mays,cereals
rice,Rice,Oryza sativa,cereals
wheat,Wheat,Triticum aestivum,cereals
sorghum,Sorghum,Sorghum bicolor,cereals
pearl_millet,Pearl Millet,Cenchrus americanus,cereals
barley,Barley,Hordeum vulgare,cereals
cassava,Cassava,Manihot esculenta,roots_tubers
potato,Potato,Solanum tuberosum,roots_tubers
yam,Yam,Dioscorea rotundata,roots_tubers
sweet_potato,Sweet Potato,Ipomoea batatas,roots_tubers
soybean,Soybean,Glycine max,legumes
cowpea,Cowpea,Vigna unguiculata,legumes
groundnut,Groundnut,Arachis hypogaea,legumes
common_bean,Common Bean,Phaseolus vulgaris,legumes
chickpea,Chickpea,Cicer arietinum,legumes
oil_palm,Oil Palm,Elaeis guineensis,oilseeds
rapeseed,Rapeseed,Brassica napus,oilseeds
sunflower,Sunflower,Helianthus annuus,oilseeds
cocoa,Cocoa,Theobroma cacao,plantation
coffee_arabica,Coffee Arabica,Coffea arabica,plantation
sugarcane,Sugarcane,Saccharum officinarum,industrial
cotton,Cotton,Gossypium hirsutum,fiber
tomato,Tomato,Solanum lycopersicum,vegetables
chili_pepper,Chili Pepper,Capsicum annuum,vegetables
onion,Onion,Allium cepa,vegetables
cabbage,Cabbage,Brassica oleracea,vegetables
okra,Okra,Abelmoschus esculentus,vegetables
banana_plantain,Banana/Plantain,Musa spp.,fruits
mango,Mango,Mangifera indica,fruits
citrus_sweet,Citrus Sweet,Carica papaya,fruits
"""

UNIVERSAL = [('def_n', 'nutrient_def', 'Nitrogen Deficiency', None, None, 'V4_V8,VT_R1', 'upper_blade,underside_shade', 'uniform pale yellow-green older leaves|V-shaped yellowing from leaf tip|stunted growth|chlorosis starts lower', 'interveinal chlorosis with green veins|young leaf chlorosis|distinct lesion edges', 'tissue N analysis below 2.5%'), ('def_p', 'nutrient_def', 'Phosphorus Deficiency', None, None, 'VE_V3,V4_V8', 'upper_blade,underside_shade', 'purple-reddish tint on older leaves|stunted root system|delayed maturity|dark green leaves', 'leaf yellowing|interveinal pattern|lesion formation', 'tissue P below 0.2%'), ('def_k', 'nutrient_def', 'Potassium Deficiency', None, None, 'V4_V8,VT_R1,R2_R5', 'upper_blade,underside_shade', 'marginal leaf scorch on older leaves|brown edges progressing inward|weak stalks|lodging', 'interveinal chlorosis|young leaf symptoms|lesion centers', 'tissue K below 1.5%'), ('def_mg', 'nutrient_def', 'Magnesium Deficiency', None, None, 'V4_V8,VT_R1', 'upper_blade,underside_shade', 'interveinal chlorosis of older leaves|green midrib|purple-red margins in severe cases', 'uniform chlorosis|lower leaf yellowing without interveinal pattern|lesion edges', 'tissue Mg below 0.15%'), ('def_ca', 'nutrient_def', 'Calcium Deficiency', None, None, 'VE_V3,V4_V8', 'upper_blade,underside_shade', 'new leaf tip necrosis|distorted new growth|blossom-end rot in fruit crops', 'symptoms on older leaves|uniform yellowing|no tip necrosis', 'tissue Ca below 0.2%'), ('def_s', 'nutrient_def', 'Sulfur Deficiency', None, None, 'V4_V8,VT_R1', 'upper_blade,underside_shade', 'uniform yellowing of YOUNG leaves|similar to nitrogen but on young tissue|pale veins', 'symptoms on OLDER leaves|interveinal pattern|lesions', 'tissue S below 0.15%'), ('def_fe', 'nutrient_def', 'Iron Deficiency', None, None, 'VE_V3,V4_V8', 'upper_blade,underside_shade', 'interveinal chlorosis of YOUNG leaves|green veins|severe cases turn almost white', 'older leaf chlorosis|uniform yellowing|lesion formation', 'tissue Fe below 40 ppm'), ('def_zn', 'nutrient_def', 'Zinc Deficiency', None, None, 'VE_V3,V4_V8', 'upper_blade,underside_shade', 'interveinal chlorosis with white bands|shortened internodes|small leaves|bleached leaf base', 'uniform chlorosis|older leaf pattern|lesion formation', 'tissue Zn below 15 ppm'), ('def_mn', 'nutrient_def', 'Manganese Deficiency', None, None, 'V4_V8,VT_R1', 'upper_blade,underside_shade', 'interveinal chlorosis with GREY/BROWN spots|necrotic spots within chlorotic areas|mid-green veins', 'no necrotic spots|uniform yellowing|lesion edges', 'tissue Mn below 20 ppm'), ('def_b', 'nutrient_def', 'Boron Deficiency', None, None, 'VT_R1,R2_R5', 'upper_blade,underside_shade', 'distorted growing points|hollow stems|poor fruit set|malformed fruit', 'leaf chlorosis|no distorted growth|no hollow stems', 'tissue B below 15 ppm'), ('def_cu', 'nutrient_def', 'Copper Deficiency', None, None, 'V4_V8,VT_R1', 'upper_blade,underside_shade', 'young leaf tip wilting|pale young leaves|distorted leaf margins|dieback', 'older leaf symptoms|lesion formation|no tip wilting', 'tissue Cu below 4 ppm'), ('def_mo', 'nutrient_def', 'Molybdenum Deficiency', None, None, 'V4_V8,VT_R1', 'upper_blade,underside_shade', 'pale leaves similar to N def|marginal scorch on young leaves|whiptail in brassicas', 'symptoms on older leaves|interveinal pattern|lesion formation', 'tissue Mo below 0.1 ppm'), ('drought', 'abiotic', 'Drought Stress', None, None, 'VE_V3,V4_V8,VT_R1,R2_R5,R6_STORAGE', 'upper_blade,underside_shade', 'leaf rolling|wilting|grey-green color|firing of lower leaves|delayed growth', 'lesions with defined borders|lesion centers|pathogen signs (spores, mycelium)', 'soil moisture below 40% + field history'), ('waterlogging', 'abiotic', 'Waterlogging Stress', None, None, 'VE_V3,V4_V8,VT_R1', 'upper_blade,underside_shade', 'chlorosis from roots up|wilting despite wet soil|root browning|stunted plants', 'yellowing without root browning|lesions on leaves|fungal signs', 'soil saturation > 3 days + root exam'), ('salinity', 'abiotic', 'Salinity Stress', None, None, 'VE_V3,V4_V8', 'upper_blade,underside_shade', 'marginal leaf burn|white salt crust on soil|stunted uniform plants|leaf tip necrosis', 'lesion edges|spores|specific disease signs', 'soil EC above 4 dS/m'), ('herbicide_drift', 'abiotic', 'Herbicide Drift Injury', None, None, 'V4_V8,VT_R1', 'upper_blade,underside_shade', 'epinasty|twisted new growth|chlorotic mottling|symptoms on one side of field|leaf cupping', 'uniform symptoms across field|pathogen signs|no herbicide history', 'herbicide spray records for adjacent plots')]


def post(path, payload):
    r = requests.post(f"{SUPA_URL}/rest/v1/{path}", headers=HEADERS,
                      data=json.dumps(payload), timeout=30)
    if r.status_code >= 400:
        print(f"[{path}] HTTP {r.status_code}: {r.text[:200]}")
    else:
        print(f"[{path}] {len(payload) if isinstance(payload, list) else 1} upserted")
    return r


def seed_crops():
    rows = []
    for row in csv.DictReader(io.StringIO(CROPS_CSV.strip())):
        rows.append({
            "crop_key": row["crop_key"].strip(),
            "common_name": row["common_name"].strip(),
            "scientific_name": row["scientific_name"].strip(),
            "taxon_group": row["taxon_group"].strip(),
            "region_priors": {},
            "required_organs": ["upper_blade"],
        })
    post("kb_crops", rows)
    return len(rows)


def seed_universal():
    rows = []
    for (suffix, cat, name, agent, eppo, stages, views,
         for_t, against_t, lab) in UNIVERSAL:
        rows.append({
            "card_id": f"abiotic:{suffix}",
            "crop_key": None,
            "category": cat,
            "common_name": name,
            "causal_agent": agent,
            "eppo_code": eppo,
            "quarantine_flag": False,
            "mycotoxin_risk": False,
            "growth_stages": [s.strip() for s in stages.split(",") if s.strip()],
            "required_views": [v.strip() for v in views.split(",") if v.strip()],
            "discriminators": {
                "for_traits": [t.strip() for t in for_t.split("|") if t.strip()],
                "against_traits": [t.strip() for t in against_t.split("|") if t.strip()],
                "lab_confirm": lab,
            },
            "clamp_cap_single": 70,
        })
    post("kb_cards", rows)
    return len(rows)


if __name__ == "__main__":
    print("=== Seeding L4: crops + universal templates ===")
    n_crops = seed_crops()
    n_uni = seed_universal()
    print(f"\n✅ {n_crops} crops + {n_uni} universal templates seeded")
