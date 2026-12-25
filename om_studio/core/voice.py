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

# View name -> words that identify the page. Order matters (longer names first).
VIEW_KEYWORDS = [
    ("export", ("export manager", "export page", "एक्सपोर्ट मैनेजर", "एक्सपोर्ट पेज", "एक्सपोर्ट पेज")),
    ("psd", ("psd template", "template filler", "psd फिलर", "पीएसडी", "psd")),
    ("templates", ("template library", "टेम्पलेट लाइब्रेरी", "ટેમ્પલેટ લાઇબ્રેરી")),
    ("library", ("photo library", "library", "लाइब्रेरी", "લાઇબ્રેરી", "फोटो गैलरी")),
    ("creative", ("creative", "क्रिएटिव", "ક્રિએટિવ")),
    ("agents", ("agent control", "agents", "agent", "एजेंट", "એજન્ટ")),
    ("browser", ("browser", "ब्राउज़र", "બ્રાઉઝર")),
    ("photoshop", ("photoshop page", "photoshop integration", "फोटोशॉप पेज")),
    ("history", ("history", "हिस्ट्री", "હિસ્ટ્રી")),
    ("settings", ("settings", "setting", "सेटिंग", "સેટિંગ")),
    ("editor", ("editor", "एडिटर", "એડિટર")),
    ("dashboard", ("dashboard", "डैशबोर्ड", "ડેશબોર્ડ", "home page")),
]

_OPEN_WORDS = ("kholo", "khol", "open", "go to", "goto", "show", "dikhao", "खोलो", "खोल", "दिखाओ", "ખોલો", "ખોલ", "બતાવો", "જાઓ")
_CHANGE_WORDS = ("change", "badlo", "badal", "set", "karo", "करो", "कर दो", "बदलो", "बदल", "लगाओ", "બદલો", "બદલ", "કરો", "લગાવો")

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


def _style_in(t: str) -> str | None:
    for sid, words in STYLE_KEYWORDS:
        if _has(t, words):
            return sid
    return None


def _reply(lang: str, hi: str, gu: str, en: str) -> str:
    return {"hi": hi, "gu": gu, "en": en}[lang]


def parse_command(text: str) -> dict:
    raw = (text or "").strip()
    t = raw.lower()
    lang = detect_lang(raw)
    params: dict = {}
    if not t:
        return {"intent": "unknown", "params": {}, "lang": lang,
                "reply": "Say or type a command, for example: 'Select best 200 photos'."}

    # Help
    if _has(t, ("help", "madad", "मदद", "kya kar sakta", "what can you do", "commands", "कमांड", "શું કરી શકો", "મદદ")):
        return {"intent": "help", "params": params, "lang": lang,
                "reply": _reply(lang, "मैं ऐप का पूरा काम चला सकता हूँ: फोटो स्कैन, बेस्ट फोटो चुनना, एल्बम डिज़ाइन, QC, PSD टेम्पलेट भरना, एक्सपोर्ट और फोटोशॉप। बस बोलिए: 'पूरा एल्बम ऑटो बनाओ'।",
                                "હું આખી એપ ચલાવી શકું છું: ફોટો સ્કેન, શ્રેષ્ઠ ફોટો પસંદ, આલ્બમ ડિઝાઇન, QC, PSD ટેમ્પલેટ ભરવું, એક્સપોર્ટ અને ફોટોશોપ. કહો: 'આખું આલ્બમ ઓટો બનાવો'.",
                                "I can run the whole app: scan photos, select the best ones, design the album, QC, fill PSD templates, export and open Photoshop. Try: 'Run the full auto album'.")}

    # Create a new project
    if _has(t, ("new project", "naya project", "नया प्रोजेक्ट", "नया प्रोजेक्ट", "નવો પ્રોજેક્ટ", "નવું પ્રોજેક્ટ")):
        m = re.search(r"(?:name|naam|नाम|નામ)\s*[:=]?\s*(.+)$", raw, re.IGNORECASE)
        name = (m.group(1).strip(" .।") if m else "")[:80]
        name = re.split(r"\s*(?:new project|naya project|नया प्रोजेक्ट|नया प्रोजेक्ट|નવો પ્રોજેક્ટ|નવું પ્રોજેક્ટ|banao|bana do|बनाओ|बनाएं|બનાવો|બનાવ|create)\b", name, maxsplit=1, flags=re.IGNORECASE)[0].strip(" .।")[:80]
        if name:
            params["name"] = name
        style = _style_in(t)
        if style:
            params["style"] = style
        reply = _reply(lang, f"ठीक है, नया प्रोजेक्ट बना रहा हूँ: {name}।" if name else "प्रोजेक्ट का नाम बताइए, जैसे: 'नाम Aarav Ananya नया प्रोजेक्ट बनाओ'।",
                       f"ઠીક છે, નવો પ્રોજેક્ટ બનાવું છું: {name}." if name else "પ્રોજેક્ટનું નામ કહો, જેમ કે: 'નામ Aarav Ananya નવો પ્રોજેક્ટ બનાવો'.",
                       f"Creating a new project: {name}." if name else "Tell me the project name, for example: 'Create new project named Aarav Ananya'.")
        return {"intent": "create_project", "params": params, "lang": lang, "reply": reply}

    # Project status
    if _has(t, ("status", "kitni photo", "कितनी फोटो", "कितने फोटो", "कितनी तस्वीर", "સ્થિતિ", "કેટલા ફોટો", "progress", "कहां तक", "ક્યાં સુધી")):
        return {"intent": "status", "params": params, "lang": lang, "reply": ""}

    # Open a page / view
    if _has(t, _OPEN_WORDS):
        for view, words in VIEW_KEYWORDS:
            if _has(t, words):
                params["view"] = view
                return {"intent": "open_view", "params": params, "lang": lang,
                        "reply": _reply(lang, f"{view} पेज खोल रहा हूँ।", f"{view} પેજ ખોલું છું.", f"Opening the {view} page.")}

    # Open current spread in Photoshop
    if _has(t, ("photoshop", "फोटोशॉप", "ફોટોશોપ")) and _has(t, ("open", "खोलो", "खोल", "ખોલો", "ખોલ")):
        return {"intent": "open_photoshop", "params": params, "lang": lang,
                "reply": _reply(lang, "ठीक है, मौजूदा स्प्रेड को फोटोशॉप में खोल रहा हूँ।",
                                "ઠીક છે, હાલનું સ્પ્રેડ ફોટોશોપમાં ખોલું છું.",
                                "Opening the current spread in Photoshop.")}

    # Export
    if _has(t, ("export", "एक्सपोर्ट", "निर्यात", "એક્સપોર્ટ", "સંગ્રહ")):
        formats = []
        for key in ("pdf", "jpg", "jpeg", "png", "psd", "backup"):
            if key in t or (key == "jpg" and _has(t, ("jpeg",))):
                formats.append("jpg" if key == "jpeg" else key)
        if _has(t, ("complete", "full", "all", "पूरा", "पूरी", "સંપૂર્ણ", "બધું", "આખું")):
            formats = ["jpg", "pdf", "psd", "backup"]
        formats = list(dict.fromkeys(formats)) or ["jpg", "pdf", "backup"]
        params["formats"] = formats
        return {"intent": "export", "params": params, "lang": lang,
                "reply": _reply(lang, f"ठीक है, पूरा एल्बम एक्सपोर्ट कर रहा हूँ ({', '.join(formats)})।",
                                f"ઠીક છે, આખું આલ્બમ એક્સપોર્ટ કરું છું ({', '.join(formats)}).",
                                f"Exporting the album ({', '.join(formats)}).")}

    # Full auto pipeline ("sab kuch karo" / "auto album banao")
    if _has(t, ("auto", "full workflow", "sab kuch", "sara kaam", "sab kaam", "poora kaam", "pura kaam", "सब कुछ", "पूरा काम", "सारा काम", "સબ કંઈ", "આખું કામ", "બધું કામ")):
        m = re.search(_NUM + r"\s*(?:best\s+)?" + _PHOTO_WORD, t)
        if m:
            params["target"] = max(1, min(5000, int(m.group(1))))
        style = _style_in(t)
        if style:
            params["style"] = style
        return {"intent": "auto", "params": params, "lang": lang,
                "reply": _reply(lang, "ठीक है, पूरा ऑटो एल्बम चला रहा हूँ: स्कैन, बेस्ट फोटो चुनना, डिज़ाइन और QC।",
                                "ઠીક છે, આખું ઓટો આલ્બમ ચલાવું છું: સ્કેન, શ્રેષ્ઠ ફોટો પસંદ, ડિઝાઇન અને QC.",
                                "Running the full auto album: scan, best-photo selection, design and QC.")}

    # Scan / analyze folder
    if _has(t, ("scan", "analyze", "analyse", "analysis", "स्कैन", "विश्लेषण", "સ્કેન", "વિશ્લેષણ")):
        params["force"] = _has(t, ("re-scan", "rescan", "full", "force", "दोबारा", "ફરી"))
        return {"intent": "scan", "params": params, "lang": lang,
                "reply": _reply(lang, "ठीक है, फोटो फोल्डर स्कैन और एनालाइज़ कर रहा हूँ।",
                                "ઠીક છે, ફોટો ફોલ્ડર સ્કેન અને એનાલિઝ કરું છું.",
                                "Scanning and analyzing the photo folder.")}

    # Quality check
    if _has(t, ("quality check", "quality control", "qc", "जांच", "जाँच", "क्वालिटी", "ક્વોલિટી", "ચેક કરો", "check karo", "check करो")):
        return {"intent": "qc", "params": params, "lang": lang,
                "reply": _reply(lang, "ठीक है, एल्बम की क्वालिटी चेक कर रहा हूँ।",
                                "ઠીક છે, આલ્બમની ક્વોલિટી ચેક કરું છું.",
                                "Running quality control on the album.")}

    # Style suggestion
    if _has(t, ("suggest", "suggestion", "kaun sa style", "which style", "सुझाव", "कौन सा स्टाइल", "સૂચન", "કઈ સ્ટાઇલ")):
        return {"intent": "suggest_style", "params": params, "lang": lang,
                "reply": _reply(lang, "ठीक है, आपकी फोटोज़ के लिए सबसे अच्छा स्टाइल सुझा रहा हूँ।",
                                "ઠીક છે, તમારા ફોટો માટે શ્રેષ્ઠ સ્ટાઇલ સૂચવું છું.",
                                "Suggesting the best style for your photos.")}

    # Folder path in the command (for example C:\\Templates or /home/me/psd)
    _path_m = re.search(r"([A-Za-z]:[\\/][^\n\"']+|/(?:[\w .-]+/)+[\w .-]*)", raw)
    if _path_m:
        params["folder"] = _path_m.group(1).strip().rstrip(".,।")

    # PSD template folder browsing (whole folder, all templates)
    if (_has(t, ("template folder", "psd folder", "psd फोल्डर", "टेम्पलेट फोल्डर", "टेम्पलेट फ़ोल्डर", "ટેમ્પલેટ ફોલ્ડર"))
            and _has(t, ("browse", "dekho", "dekh", "scan", "load", "dikhao", "ब्राउज़", "देखो", "देख", "खोलो", "સ્કેન", "બ્રાઉઝ", "જુઓ"))) \
            or (_has(t, ("template", "टेम्पलेट", "ટેમ્પલેટ")) and "folder" in t
                and _has(t, ("browse", "dekho", "scan", "load", "browse", "ब्राउज़", "देखो", "સ્કેન"))):
        return {"intent": "browse_templates", "params": params, "lang": lang,
                "reply": _reply(lang, "ठीक है, PSD टेम्पलेट फोल्डर ब्राउज़ करके सारे टेम्पलेट देख रहा हूँ।",
                                "ઠીક છે, PSD ટેમ્પલેટ ફોલ્ડર બ્રાઉઝ કરીને બધા ટેમ્પલેટ જોઈ રહ્યો છું.",
                                "Browsing the PSD template folder and inspecting every template.")}

    # Live agent (always on)
    if _has(t, ("live", "लाइव", "લાઇવ", "हमेशा चालू", "auto agent", "agent live", "live karo", "live करो", "live કરો", "live mode")):
        off = _has(t, ("band", "off", "stop", "बंद", "બંધ", "रोको", "બંધ કરો"))
        params["enabled"] = not off
        return {"intent": "agent_live", "params": params, "lang": lang,
                "reply": _reply(lang, "ठीक है, स्मार्ट एजेंट को बंद कर रहा हूँ।" if off else "ठीक है, स्मार्ट एजेंट लाइव है। अब जो भी टेम्पलेट फोल्डर में आएगा, वो अपने आप भर देगा।",
                                "ઠીક છે, સ્માર્ટ એજન્ટ બંધ કરું છું." if off else "ઠીક છે, સ્માર્ટ એજન્ટ લાઇવ છે. હવે ફોલ્ડરમાં આવતું દરેક ટેમ્પલેટ જાતે ભરાઈ જશે.",
                                "Turning the smart agent off." if off else "The smart agent is live now. New templates in the folder will be filled automatically.")}

    # Fill all templates in the folder
    if (_has(t, ("all template", "all the template", "saare template", "sare template", "sab template", "poora folder", "pura folder", "saare psd", "सारे टेम्पलेट", "सभी टेम्पलेट", "पूरा फोल्डर", "બધા ટેમ્પલેટ", "આખું ફોલ્ડર"))
            and _has(t, ("bhar", "fill", "भर", "ભર"))):
        return {"intent": "fill_folder", "params": params, "lang": lang,
                "reply": _reply(lang, "ठीक है, फोल्डर के सारे टेम्पलेट में स्मार्ट तरीके से फोटो भर रहा हूँ।",
                                "ઠીક છે, ફોલ્ડરના બધા ટેમ્પલેટમાં સ્માર્ટ રીતે ફોટો ભરું છું.",
                                "Smart-filling every template in the folder with the client photos.")}

    # Fill PSD template
    if _has(t, ("template fill", "psd fill", "fill template", "fill the template", "template bharo", "टेम्पलेट भरो", "टेम्पलेट भर", "ટેમ્પલેટ ભરો", "ટેમ્પલેટ ભર")):
        return {"intent": "fill_template", "params": params, "lang": lang,
                "reply": _reply(lang, "ठीक है, PSD टेम्पलेट को चुनी हुई फोटोज़ से भर रहा हूँ।",
                                "ઠીક છે, PSD ટેમ્પલેટને પસંદ કરેલા ફોટોથી ભરું છું.",
                                "Filling the PSD template with the selected photos.")}

    # Change background / style of the current spread
    style_hit = _style_in(t)
    if (_has(t, ("background", "बैकग्राउंड", "बैकग्राउन्ड", "બેકગ્રાઉન્ડ", "style", "स्टाइल", "સ્ટાઇલ", "थीम"))
            and _has(t, _CHANGE_WORDS)):
        if style_hit:
            params["style"] = style_hit
        return {"intent": "change_style", "params": params, "lang": lang,
                "reply": _reply(lang, f"ठीक है, इस स्प्रेड का स्टाइल {style_hit or 'बदल'} रहा हूँ।",
                                f"ઠીક છે, આ સ્પ્રેડની સ્ટાઇલ {style_hit or 'બદલું'} છું.",
                                f"Changing the style of this spread to {style_hit or 'the next style'}.")}

    # Highlight couple / bride & groom photos
    if _has(t, ("bride", "groom", "couple", "दुल्हन", "दूल्हा", "जोड़ी", "દુલ્હન", "દુલ્હા", "કપલ")) and _has(
            t, ("highlight", "best", "हाइलाइट", "दिखाओ", "બતાવો", "હાઇલાઇટ")):
        return {"intent": "highlight_couple", "params": params, "lang": lang,
                "reply": _reply(lang, "ठीक है, जोड़े वाली सबसे अच्छी फोटोज़ चुनकर हाइलाइट कर रहा हूँ।",
                                "ઠીક છે, યુગલની શ્રેષ્ઠ ફોટો પસંદ કરી હાઇલાઇટ કરું છું.",
                                "Selecting and highlighting the best couple photos.")}

    # Page navigation
    if _has(t, ("next page", "next spread", "अगला पेज", "अगला स्प्रेड", "આગલું પેજ", "આગળનું")):
        return {"intent": "next_page", "params": params, "lang": lang,
                "reply": _reply(lang, "अगला पेज खोल रहा हूँ।", "આગલું પેજ ખોલું છું.", "Next page.")}
    if _has(t, ("previous page", "prev page", "last page", "पिछला पेज", "पिछला", "પાછલું પેજ", "ગયું પેજ")):
        return {"intent": "prev_page", "params": params, "lang": lang,
                "reply": _reply(lang, "पिछला पेज खोल रहा हूँ।", "પાછલું પેજ ખોલું છું.", "Previous page.")}

    # Select best photos
    m = re.search(_NUM + r"\s*(?:best\s+)?" + _PHOTO_WORD, t)
    if m and _has(t, ("select", "choose", "pick", "best", "चुनो", "चुन", "छांट", "पसंद", "સિલેક્ટ", "પસંદ", "શ્રેષ્ઠ")):
        n = max(1, min(5000, int(m.group(1))))
        params["target"] = n
        return {"intent": "select_photos", "params": params, "lang": lang,
                "reply": _reply(lang, f"ठीक है, इस वेडिंग की सबसे अच्छी {n} फोटोज़ चुन रहा हूँ।",
                                f"ઠીક છે, આ લગ્નની શ્રેષ્ઠ {n} ફોટો પસંદ કરું છું.",
                                f"Selecting the best {n} photos.")}

    # Build album / design (with optional style)
    if _has(t, ("album", "design", "spread", "एल्बम", "डिजाइन", "आल्बम", "આલ્બમ", "ડિઝાઇન")) and _has(
            t, ("banao", "bana", "create", "build", "make", "generate", "बनाओ", "बना", "बनाएं", "બનાવો", "બનાવ")):
        if style_hit:
            params["style"] = style_hit
        return {"intent": "design", "params": params, "lang": lang,
                "reply": _reply(lang, f"ठीक है, {('स्टाइल ' + style_hit) if style_hit else 'आपके चुने हुए स्टाइल'} में एल्बम बना रहा हूँ।",
                                f"ઠીક છે, {('સ્ટાઇલ ' + style_hit) if style_hit else 'પસંદ કરેલી સ્ટાઇલ'}માં આલ્બમ બનાવું છું.",
                                f"Building the album in style: {style_hit or 'current style'}.")}

    # Style keyword with "theme/style" word but no build/change word
    if style_hit and _has(t, ("theme", "style", "थीम", "स्टाइल", "સ્ટાઇલ")):
        params["style"] = style_hit
        return {"intent": "design", "params": params, "lang": lang,
                "reply": _reply(lang, f"ठीक है, {style_hit} स्टाइल में एल्बम बना रहा हूँ।",
                                f"ઠીક છે, {style_hit} સ્ટાઇલમાં આલ્બમ બનાવું છું.",
                                f"Building the album in style: {style_hit}.")}

    return {
        "intent": "unknown", "params": {}, "lang": lang,
        "reply": _reply(lang,
                        "कमांड समझ नहीं आया। उदाहरण: '200 बेस्ट फोटो चुनो', 'रॉयल थीम में एल्बम बनाओ', 'पूरा एल्बम ऑटो बनाओ', 'पूरा एल्बम एक्सपोर्ट करो'।",
                        "કમાન્ડ સમજાયો નહીં. ઉદાહરણ: '200 શ્રેષ્ઠ ફોટો પસંદ કરો', 'રોયલ થીમમાં આલ્બમ બનાવો', 'આખું આલ્બમ ઓટો બનાવો', 'આખું આલ્બમ એક્સપોર્ટ કરો'.",
                        "I did not understand that command. Try: 'Select best 200 photos', 'Build the album in royal theme', 'Run the full auto album', 'Export the complete album'."),
    }
