"""Voice / text command parser for Hindi, Gujarati and English (Hinglish too)."""
from __future__ import annotations

import re

STYLE_KEYWORDS = [
    ("royal_editorial", ("royal", "रॉयल", "शाही", "રોયલ")),
    ("pastel_minimal", ("pastel", "minimal", "पेस्टल", "मिनिमल", "પેસ્ટલ")),
    ("cinematic_split", ("cinematic", "सिनेमैटिक", "સિનેમેટિક")),
    ("traditional_floral", ("traditional", "floral", "ट्रेडिशनल", "फ्लोरल", "પરંપરાગત", "ફ્લોરલ")),
    ("pre_wedding_diagonal", ("pre-wedding", "pre wedding", "prewedding", "diagonal", "प्री-वेडिंग", "डायगोनल", "પ્રી-વેડિંગ")),
    ("editorial_monochrome", ("monochrome", "mono", "black and white", "b&w", "मोनोक्रोम", "ब्लैक एंड व्हाइट")),
    ("romantic_circles", ("romantic", "circles", "circle", "रोमांटिक", "सर्कल", "રોમેન્ટિક")),
    ("modern_geometric", ("geometric", "modern", "जियोमेट्रिक", "मॉडर्न", "જિયોમેટ્રિક")),
]

_NUM = r"(\d{1,5})"
_PHOTO_WORD = r"(?:photos?|pics?|pictures?|images?|फोटो|फ़ोटो|तस्वीर(?:ें)?|તસવીર(?:ો)?|ફોટો|ફોટા)"


def detect_lang(text: str) -> str:
    if re.search(r"[\u0900-\u097F]", text or ""):
        return "hi"
    if re.search(r"[\u0A80-\u0AFF]", text or ""):
        return "gu"
    return "en"


def _has(text: str, words) -> bool:
    return any(w in text for w in words)


def parse_command(text: str) -> dict:
    raw = (text or "").strip()
    t = raw.lower()
    lang = detect_lang(raw)
    params: dict = {}
    if not t:
        return {"intent": "unknown", "params": {}, "lang": lang,
                "reply": "Say or type a command, for example: 'Select best 200 photos'."}

    # Photoshop: open current spread
    if _has(t, ("photoshop", "फोटोशॉप", "ફોટોશોપ")) and _has(t, ("open", "खोलो", "खोल", "ખોલો", "ખોલ")):
        reply = {
            "hi": "ठीक है, मौजूदा स्प्रेड को फोटोशॉप में खोल रहा हूँ।",
            "gu": "ઠીક છે, હાલનું સ્પ્રેડ ફોટોશોપમાં ખોલું છું.",
            "en": "Opening the current spread in Photoshop.",
        }[lang]
        return {"intent": "open_photoshop", "params": params, "lang": lang, "reply": reply}

    # Export
    if _has(t, ("export", "एक्सपोर्ट", "निर्यात", "એક્સપોર્ટ", "સંગ્રહ")):
        formats = []
        for key in ("pdf", "jpg", "jpeg", "png", "psd", "backup"):
            if key in t or (key == "jpg" and _has(t, ("jpeg",))):
                formats.append("jpg" if key == "jpeg" else key)
        if _has(t, ("complete", "full", "all", "पूरा", "पूरा", "બધું", "આખું")):
            formats = ["jpg", "pdf", "psd", "backup"]
        formats = list(dict.fromkeys(formats)) or ["jpg", "pdf", "backup"]
        params["formats"] = formats
        reply = {
            "hi": f"ठीक है, पूरा एल्बम एक्सपोर्ट कर रहा हूँ ({', '.join(formats)})।",
            "gu": f"ઠીક છે, આખું આલ્બમ એક્સપોર્ટ કરું છું ({', '.join(formats)}).",
            "en": f"Exporting the album ({', '.join(formats)}).",
        }[lang]
        return {"intent": "export", "params": params, "lang": lang, "reply": reply}

    # Change background (style of the current spread)
    if _has(t, ("background", "बैकग्राउंड", "बैकग्राउन्ड", "બેકગ્રાઉન્ડ")) and _has(
            t, ("change", "बदलो", "बदल", "બદલો", "બદલ")):
        reply = {
            "hi": "ठीक है, इस स्प्रेड का स्टाइल बदल रहा हूँ।",
            "gu": "ઠીક છે, આ સ્પ્રેડની સ્ટાઇલ બદલું છું.",
            "en": "Changing the style of this spread.",
        }[lang]
        return {"intent": "change_style", "params": params, "lang": lang, "reply": reply}

    # Highlight couple / bride & groom photos
    if _has(t, ("bride", "groom", "couple", "दुल्हन", "दूल्हा", "जोड़ी", "દુલ્હન", "દુલ્હા", "કપલ")) and _has(
            t, ("highlight", "best", "हाइलाइट", "दिखाओ", "બતાવો", "હાઇલાઇટ")):
        reply = {
            "hi": "ठीक है, जोड़े वाली सबसे अच्छी फोटोज़ चुनकर हाइलाइट कर रहा हूँ।",
            "gu": "ઠીક છે, યુગલની શ્રેષ્ઠ ફોટો પસંદ કરી હાઇલાઇટ કરું છું.",
            "en": "Selecting and highlighting the best couple photos.",
        }[lang]
        return {"intent": "highlight_couple", "params": params, "lang": lang, "reply": reply}

    # Page navigation
    if _has(t, ("next page", "next spread", "अगला पेज", "अगला स्प्रेड", "આગલું પેજ", "આગળનું")):
        return {"intent": "next_page", "params": params, "lang": lang,
                "reply": {"hi": "अगला पेज खोल रहा हूँ।", "gu": "આગલું પેજ ખોલું છું.", "en": "Next page."}[lang]}
    if _has(t, ("previous page", "prev page", "last page", "पिछला पेज", "पिछला", "આગલું નહીં", "પાછલું પેજ")):
        return {"intent": "prev_page", "params": params, "lang": lang,
                "reply": {"hi": "पिछला पेज खोल रहा हूँ।", "gu": "પાછલું પેજ ખોલું છું.", "en": "Previous page."}[lang]}

    # Select best photos
    m = re.search(_NUM + r"\s*(?:best\s+)?" + _PHOTO_WORD, t)
    if m and _has(t, ("select", "choose", "pick", "best", "चुनो", "चुन", "छांट", "पसंद", "સિલેક્ટ", "પસંદ", "શ્રેષ્ઠ")):
        n = max(1, min(5000, int(m.group(1))))
        params["target"] = n
        reply = {
            "hi": f"ठीक है, इस वेडिंग की सबसे अच्छी {n} फोटोज़ चुन रहा हूँ।",
            "gu": f"ઠીક છે, આ લગ્નની શ્રેષ્ઠ {n} ફોટો પસંદ કરું છું.",
            "en": f"Selecting the best {n} photos.",
        }[lang]
        return {"intent": "select_photos", "params": params, "lang": lang, "reply": reply}

    # Build album / design (with optional style)
    if _has(t, ("album", "design", "spread", "एल्बम", "डिजाइन", "आल्बम", "આલ્બમ", "ડિઝાઇન")) and _has(
            t, ("banao", "bana", "create", "build", "make", "generate", "बनाओ", "बना", "बनाएं", "બનાવો", "બનાવ")):
        style_id = None
        for sid, words in STYLE_KEYWORDS:
            if _has(t, words):
                style_id = sid
                break
        if style_id:
            params["style"] = style_id
        reply = {
            "hi": f"ठीक है, {('स्टाइल ' + style_id) if style_id else 'आपके चुने हुए स्टाइल'} में एल्बम बना रहा हूँ।",
            "gu": f"ઠીક છે, {('સ્ટાઇલ ' + style_id) if style_id else 'પસંદ કરેલી સ્ટાઇલ'}માં આલ્બમ બનાવું છું.",
            "en": f"Building the album in style: {style_id or 'current style'}.",
        }[lang]
        return {"intent": "design", "params": params, "lang": lang, "reply": reply}

    # Design with style keyword but no "album" word
    for sid, words in STYLE_KEYWORDS:
        if _has(t, words) and _has(t, ("theme", "style", "थीम", "स्टाइल", "થીમ", "સ્ટાઇલ")):
            params["style"] = sid
            return {"intent": "design", "params": params, "lang": lang,
                    "reply": {"hi": f"ठीक है, {sid} स्टाइल में एल्बम बना रहा हूँ।",
                              "gu": f"ઠીક છે, {sid} સ્ટાઇલમાં આલ્બમ બનાવું છું.",
                              "en": f"Building the album in style: {sid}."}[lang]}

    return {
        "intent": "unknown", "params": {}, "lang": lang,
        "reply": {
            "hi": "कमांड समझ नहीं आया। उदाहरण: '200 बेस्ट फोटो चुनो', 'रॉयल थीम में एल्बम बनाओ', 'पूरा एल्बम एक्सपोर्ट करो'।",
            "gu": "કમાન્ડ સમજાયો નહીં. ઉદાહરણ: '200 શ્રેષ્ઠ ફોટો પસંદ કરો', 'રોયલ થીમમાં આલ્બમ બનાવો', 'આખું આલ્બમ એક્સપોર્ટ કરો'.",
            "en": "I did not understand that command. Try: 'Select best 200 photos', "
                  "'Build the album in royal theme', 'Export the complete album'.",
        }[lang],
    }
