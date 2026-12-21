#!/usr/bin/env python3
"""Seed L4: crops + universal + all disease cards + edges."""
import os, json, csv, io, requests, pathlib

SUPA_URL = os.environ.get("SUPABASE_URL", "https://pxvtvuwlpzwlkdoxjrep.supabase.co")
SVC_KEY  = os.environ.get("SUPABASE_SERVICE_KEY", "")
HEADERS = {"apikey": SVC_KEY, "Authorization": "Bearer " + SVC_KEY,
           "Content-Type": "application/json",
           "Prefer": "resolution=merge-duplicates,return=representation"}

MANIFESTS = json.loads(pathlib.Path("scripts/l4_manifests.json").read_text())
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

def post(path, payload):
    r = requests.post(f"{SUPA_URL}/rest/v1/{path}", headers=HEADERS,
                      data=json.dumps(payload), timeout=60)
    if r.status_code >= 400:
        print(f"[{path}] HTTP {r.status_code}: {r.text[:250]}")
        return False
    return True

def parse_manifest(crop_key, rows):
    out = []
    for row in rows:
        (suffix, cat, name, agent, eppo, quar, myco,
         stages, views, for_t, against_t, lab) = row
        out.append({
            "card_id": f"{crop_key}:{suffix}",
            "crop_key": crop_key,
            "category": cat,
            "common_name": name,
            "causal_agent": agent,
            "eppo_code": eppo,
            "quarantine_flag": bool(quar),
            "mycotoxin_risk": bool(myco),
            "growth_stages": [s.strip() for s in stages.split(",") if s.strip()],
            "required_views": [v.strip() for v in views.split(",") if v.strip()],
            "discriminators": {
                "for_traits": [t.strip() for t in for_t.split("|") if t.strip()],
                "against_traits": [t.strip() for t in against_t.split("|") if t.strip()],
                "lab_confirm": lab,
            },
            "clamp_cap_single": 70,
        })
    return out

def seed_all():
    # 1. crops
    crops = []
    for row in csv.DictReader(io.StringIO(CROPS_CSV.strip())):
        crops.append({
            "crop_key": row["crop_key"].strip(),
            "common_name": row["common_name"].strip(),
            "scientific_name": row["scientific_name"].strip(),
            "taxon_group": row["taxon_group"].strip(),
            "region_priors": {},
            "required_organs": ["upper_blade"],
        })
    post("kb_crops", crops)
    print(f"[crops] {len(crops)}")

    # 2. all cards
    all_cards = []
    for crop_key, rows in MANIFESTS['anchor'].items():
        all_cards.extend(parse_manifest(crop_key, rows))
    for crop_key, rows in MANIFESTS['starter'].items():
        all_cards.extend(parse_manifest(crop_key, rows))

    # Insert in batches of 100
    total = 0
    for i in range(0, len(all_cards), 100):
        batch = all_cards[i:i+100]
        if post("kb_cards", batch):
            total += len(batch)
            print(f"  cards batch {i//100+1}: {len(batch)}")
    print(f"[cards] {total} total")

    # 3. edges — programmatic
    edges = []
    # 3a. mimics_deficiency: nutrient/abiotic cards ↔ chlorotic disease cards
    nutrient_ids = [c['card_id'] for c in all_cards if c['category'] == 'nutrient_def']
    # Nutrient cards with universal crop_key
    universal_nutrient_ids = [f"abiotic:{suffix}" for suffix in
        ['def_n','def_p','def_k','def_mg','def_ca','def_s','def_fe','def_zn',
         'def_mn','def_b','def_cu','def_mo']]

    # For each crop, link virus/mosaic diseases to N/K/Mg deficiency mimics
    all_nutrients = universal_nutrient_ids
    for card in all_cards:
        if card['category'] in ('viral', 'nutrient_def') and card['crop_key']:
            # Get universal nutrients
            for nut_id in all_nutrients:
                edges.append({
                    "src_card_id": card['card_id'],
                    "dst_card_id": nut_id,
                    "edge_type": "mimics_deficiency",
                    "weight": 0.6,
                    "key_differentiator": f"N deficiency shows uniform chlorosis; {card['common_name']} shows mosaic/pattern"
                })

    # 3b. confusable_with: same crop, same category, similar names
    for crop_key in list(MANIFESTS['anchor'].keys()) + list(MANIFESTS['starter'].keys()):
        crop_cards = [c for c in all_cards if c['crop_key'] == crop_key]
        by_cat = {}
        for c in crop_cards:
            by_cat.setdefault(c['category'], []).append(c)
        for cat, cards in by_cat.items():
            if len(cards) > 1:
                # All-pairs in same category (limit to first 20 per cat)
                for i, src in enumerate(cards[:20]):
                    for dst in cards[i+1:20]:
                        edges.append({
                            "src_card_id": src['card_id'],
                            "dst_card_id": dst['card_id'],
                            "edge_type": "confusable_with",
                            "weight": 0.5,
                            "key_differentiator": f"Check {src['common_name']} vs {dst['common_name']} discriminant traits"
                        })

    # Insert edges in batches
    total_e = 0
    for i in range(0, len(edges), 200):
        batch = edges[i:i+200]
        if post("kb_edges", batch):
            total_e += len(batch)
            print(f"  edges batch {i//200+1}: {len(batch)}")
    print(f"[edges] {total_e} total")

if __name__ == "__main__":
    seed_all()
