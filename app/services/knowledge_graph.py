"""Extract entities + relations from text using Groq LLM."""
import os, json, requests
from typing import Dict, List

GROQ_API_KEY = os.environ.get('GROQ_API_KEY', '')
GROQ_MODEL = os.environ.get('GROQ_MODEL', 'llama-3.3-70b-versatile')

SYSTEM_PROMPT = """You extract structured agricultural knowledge from text.

Extract ENTITIES (specific nouns with types):
- crop (maize, tomato, cassava)
- disease (leaf blight, rust, mosaic virus)
- pest (fall armyworm, aphids, stem borer)
- chemical (NPK 15-15-15, chlorpyrifos, copper sulfate)
- practice (crop rotation, drip irrigation, mulching)
- location (Nigeria, Kano, Sahel, northern region)
- organization (IITA, FAO, CGIAR)
- person (named researchers)
- measurement (3 kg/ha, 0.6 NDVI, 25°C)

Extract RELATIONS (how entities connect):
- treats (chemical/practice → disease)
- causes (pathogen/pest → disease)
- affects (disease/pest → crop)
- prevents (practice → disease)
- requires (crop → nutrient/condition)
- occurs_in (any → location)
- recommends (source → practice/chemical)
- symptom_of (symptom → disease)

RULES:
- Max 15 entities per chunk
- Max 12 relations per chunk
- Only extract entities with explicit evidence in the text
- Confidence: 1.0 if directly stated, 0.7 if implied, 0.4 if uncertain
- Skip generic terms: farm, field, plant, water, soil, farmer, agriculture, crop (alone)
- Skip pronouns and vague references

Return JSON ONLY with this exact shape:
{
  "entities": [
    {"name": "string", "type": "crop|disease|pest|chemical|practice|location|organization|person|measurement", "description": "string (short, <=100 chars)", "confidence": 0.0-1.0}
  ],
  "relations": [
    {"source": "entity name", "source_type": "type", "target": "entity name", "target_type": "type", "relation": "treats|causes|affects|prevents|requires|occurs_in|recommends|symptom_of", "confidence": 0.0-1.0}
  ]
}"""


def extract_entities_and_relations(text: str) -> Dict:
    """Call Groq to extract entities + relations from a chunk of text."""
    if not GROQ_API_KEY:
        return {'entities': [], 'relations': []}

    text = (text or '').strip()
    if len(text) < 50:
        return {'entities': [], 'relations': []}

    try:
        r = requests.post(
            'https://api.groq.com/openai/v1/chat/completions',
            headers={
                'Authorization': f'Bearer {GROQ_API_KEY}',
                'Content-Type': 'application/json',
            },
            json={
                'model': GROQ_MODEL,
                'messages': [
                    {'role': 'system', 'content': SYSTEM_PROMPT},
                    {'role': 'user', 'content': text[:7000]},
                ],
                'temperature': 0.1,
                'max_tokens': 1500,
                'response_format': {'type': 'json_object'},
            },
            timeout=60,
        )

        if r.status_code != 200:
            print(f"[graph] Groq error {r.status_code}: {r.text[:200]}")
            return {'entities': [], 'relations': []}

        content = r.json()['choices'][0]['message']['content']
        data = json.loads(content)

        # Sanitize
        entities = []
        for e in (data.get('entities') or [])[:20]:
            name = (e.get('name') or '').strip()
            etype = (e.get('type') or '').strip().lower()
            if not name or not etype or len(name) > 120:
                continue
            entities.append({
                'name': name,
                'type': etype,
                'description': (e.get('description') or '')[:200],
                'confidence': float(e.get('confidence', 0.7)),
            })

        relations = []
        for rel in (data.get('relations') or [])[:20]:
            src = (rel.get('source') or '').strip()
            tgt = (rel.get('target') or '').strip()
            rtype = (rel.get('relation') or '').strip().lower()
            if not src or not tgt or not rtype:
                continue
            relations.append({
                'source': src,
                'source_type': (rel.get('source_type') or '').lower(),
                'target': tgt,
                'target_type': (rel.get('target_type') or '').lower(),
                'relation': rtype,
                'confidence': float(rel.get('confidence', 0.7)),
            })

        return {'entities': entities, 'relations': relations}

    except Exception as e:
        print(f"[graph] extraction error: {e}")
        return {'entities': [], 'relations': []}
