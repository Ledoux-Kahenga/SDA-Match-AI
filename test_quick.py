"""Test rapide du chargement des catalogues."""
from sda_match.utils import build_hymn_catalog
from sda_match.config import EN_META_FILE, EN_JSON_DIR, EN_MIDI_DIR, FR_META_FILE, FR_JSON_DIR, FR_MIDI_DIR

en = build_hymn_catalog(EN_META_FILE, EN_JSON_DIR, EN_MIDI_DIR)
fr = build_hymn_catalog(FR_META_FILE, FR_JSON_DIR, FR_MIDI_DIR)

print(f"EN: {len(en)} hymnes, FR: {len(fr)} hymnes")
print(f"EN[0]: {en[0]['number']} - {en[0]['title']} - midi: {en[0]['midi_path']}")
print(f"FR[0]: {fr[0]['number']} - {fr[0]['title']} - midi: {fr[0]['midi_path']}")
print(f"\nEN[0] text (50 chars): {en[0]['text'][:50]}...")
print(f"FR[0] text (50 chars): {fr[0]['text'][:50]}...")
print("\n✅ Catalogues chargés avec succès !")
