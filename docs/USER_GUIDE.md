# Om Studio AI Album — यूज़र गाइड (हिंदी)

## 1. ऐप कैसे चलाएँ

- **Windows:** GitHub → **Actions** → **Build Windows EXE** → नवीनतम हरे रन → artifact **OmStudioAIAlbum-Windows** डाउनलोड करें (ZIP)। ZIP खोलें और `OmStudioAIAlbum.exe` चलाएँ।
- EXE अपने आप Edge/Chrome की एक साफ विंडो में ऐप खोलता है। इंटरनेट की ज़रूरत नहीं है — सब कुछ आपके PC पर चलता है।
- विंडो बंद करने पर ऐप बंद हो जाता है (या नीचे बाएँ **Quit** दबाएँ)।
- आपका डेटा `%LOCALAPPDATA%\OmStudioAIAlbum` में रहता है। आपकी ओरिजिनल फोटो कभी बदली या हटाई नहीं जाती।

## 2. नया प्रोजेक्ट बनाएँ

1. **Dashboard** खोलें।
2. **Album / project name** लिखें (जैसे `Aarav & Ananya Wedding`)।
3. **Wedding photo folder** में शादी की फोटो वाला फोल्डर चुनें — **Browse** दबाएँ या पूरा रास्ता टाइप करें (जैसे `D:\Wedding\Aarav`)।
4. Style चुनें (बाद में भी बदल सकते हैं)। Spread size डिफ़ॉल्ट **36 × 12 inch**, DPI **300** (पूरी स्प्रेड = 10800 × 3600 px)।
5. **Bleed** डिफ़ॉल्ट 0 है। प्रिंटर के लिए अक्सर 0.125 inch चाहिए — तब डालें।
6. **Create Project** दबाएँ।

फोटो का फोल्डर अंदर से पढ़ा जाता है। "Copy originals" टिक करने पर ही फोटो प्रोजेक्ट फोल्डर में कॉपी होंगी (जगह लगेगी)।

## 3. Auto Album (सबसे आसान तरीका)

1. **Scan & Analyze Photos** दबाएँ। ऐप हर फोटो की शार्पनेस, रोशनी, रंग, रिज़ॉल्यूशन जाँचता है, चेहरे ढूँढता है, एक जैसी (duplicate) और धुंधली फोटो अलग करता है, और समय के हिसाब से इवेंट बनाता है।
2. **Select Best Photos** — चाहें तो Target count डालें (जैसे 200), वरना खाली छोड़ दें (Auto)।
3. **AI Style Suggestion** दबाकर सुझाव लें या खुद style चुनें।
4. **Generate Design** दबाएँ — एल्बम टाइटल लिखें।
   या सीधे **One-click Auto Album** दबाएँ: Scan → Select → Design → QC सब एक बार में।

## 4. फोटो जाँचना (Photo Library)

- **Photo Library** में सभी फोटो दिखते हैं। ऊपर से status / event / नाम से फ़िल्टर करें।
- हर कार्ड पर: **✓** = select, **✕** = reject, **↺** = reset।
- आपकी मैन्युअल पसंद **locked** हो जाती है — दोबारा selection चलाने पर वह नहीं बदलती।
- कार्ड पर Q (quality score), चेहरों की संख्या और कारण दिखता है (जैसे `Near-duplicate of ...`, `Low quality (soft or blurry)`).

## 5. Album Editor

- बाएँ: सभी स्प्रेड के थंबनेल (क्लिक करके बदलें)।
- बीच: स्प्रेड का प्रीव्यू। ऊपर Prev / Next, Undo / Redo, QC Check, Export…, Auto Album।
- दाएँ: **Slot** पैनल और **Photos** लिस्ट।
- काम करने का तरीका:
  - किसी भी फोटो को दाएँ लिस्ट से पकड़कर स्प्रेड के खाली/भरे बॉक्स (slot) पर छोड़ें — फोटो बदल जाएगी।
  - Slot पर क्लिक करें → उसका पैनल खुलेगा: **Zoom**, **Auto face focus**, **Focus X / Y**, **Apply**, **Remove**।
  - चुने हुए slot के अंदर माउस दबाकर खींचें — फोटो का क्रॉप घूमता है (छोड़ने पर लागू)।
  - नीचे टाइटल, सबटाइटल और Style बदल सकते हैं।
  - हर बदलाव तुरंत सेव होता है। गलती हो तो **Undo** दबाएँ।
- **QC Check** दबाने पर रिपोर्ट दिखती है: रिज़ॉल्यूशन, धुंधलापन, चेहरा कटना, सेंटर गटर पर चेहरा, खाली slot, दोहराई फोटो, safe margin, टाइटल लंबा, bleed, ICC।

## 6. AI Creative Designer

8 styles के कार्ड दिखते हैं — रंग, विवरण और फोटो स्लॉट की संख्या के साथ। कार्ड चुनें, टाइटल लिखें, **Generate Design** दबाएँ।
Styles: Royal Editorial, Pastel Minimal, Cinematic Split, Traditional Floral, Pre-Wedding Diagonal, Editorial Monochrome, Romantic Circles, Modern Geometric.

## 7. PSD Template Filler

1. **PSD Template Filler** खोलें। अपने PSD/PSB टेम्पलेट का रास्ता दें, **Browse** करें या फ़ाइल **Upload** करें।
2. **Inspect Template** दबाएँ। ऐप बताएगा कितनी layers और कितने photo placeholders मिले (Smart Object layers, या `Photo 1`, `Image 1` जैसे नाम वाली layers)।
3. **Fill with Selected Photos** दबाएँ। ऐसा होगा:
   - एक फ्लैट प्रीव्यू (JPG) बनेगा — यह सिर्फ देखने के लिए है, PSD नहीं।
   - Photoshop 2023 के लिए एक JSX स्क्रिप्ट बनेगी (डाउनलोड कर सकते हैं)।
4. असली PSD बनाने के लिए **Run in Photoshop (beta)** दबाएँ (या JSX स्क्रिप्ट Photoshop में चलाएँ)। फाइल प्रोजेक्ट के `photoshop/` फोल्डर में `*_filled.psd` बनेगी।
   - Photoshop इंस्टॉल/चालू न हो तो Settings में `Photoshop.exe` का रास्ता डालें।
   - यह हिस्सा **beta** है और असली Photoshop में अभी टेस्ट नहीं हुआ है। गलती आए तो `photoshop/` फोल्डर की `ps_script_log.txt` भेजें।

## 8. Export Manager

- Formats टिक करें: **JPG**, **PNG**, **PDF** (हर स्प्रेड का एक पेज), **Layered PSD** (Background + हर फोटो की अलग layer + Graphics), **Project backup ZIP**।
- पहले **Run QC** कर लें। QC में warnings दिख सकते हैं, जैसे:
  - `Bleed is 0 in` → प्रिंट के लिए ब्लीड सेट करें।
  - `...% of the pixels needed for 300 DPI print` → फोटो का रिज़ॉल्यूशन कम है।
  - `No ICC profile configured` → कलर प्रोफ़ाइल सेट नहीं है।
- **Export Album** दबाएँ। 300 DPI फुल-साइज एक्सपोर्ट में समय लग सकता है (Progress दिखेगा)।
- नीचे एक्सपोर्ट फाइलों की लिस्ट आती है — **Download** दबाकर सेव करें (फाइलें `exports/` फोल्डर में भी रहती हैं)।
- **CMYK** चाहिए तो Settings में ICC फाइल (`.icc`/`.icm`) का रास्ता दें; CMYK सिर्फ JPG में मिलता है।

## 9. AI Agent Control Center

- 11 एजेंट के कार्ड और उनकी आखिरी गतिविधि दिखती है। **Activity Log** में सब कुछ दर्ज होता है।
- ऊपर से पूरा pipeline चला सकते हैं।
- **AI Assistant** बॉक्स में कमांड टाइप करें या 🎙 दबाकर बोलें (Edge/Chrome में वॉइस काम करती है)।

उदाहरण कमांड:
- `Is wedding ki best 200 photos select karo`
- `Royal theme mein album banao`
- `Is page ka background change karo` (Editor खुला हो)
- `Photoshop mein ye spread open karo` (Editor खुला हो)
- `Bride aur groom ki best photos ko highlight karo`
- `Complete album export karo`
- हिंदी: `रॉयल थीम में एल्बम बनाओ`, `200 बेस्ट फोटो चुनो`, `पूरा एल्बम एक्सपोर्ट करो`
- ગુજરાતી: `રોયલ થીમમાં આલ્બમ બનાવો`, `આખું આલ્બમ એક્સપોર્ટ કરો`

> नोट: "Bride/groom highlight" उन बेहतरीन फोटो को चुनता है जिनमें 2 या अधिक चेहरे मिले हों। दुल्हन/दूल्हे को नाम से पहचानने की सुविधा अभी नहीं है।

## 10. Browser Agent

- Edge/Chrome को रिमोट डिबगिंग के साथ शुरू करें:
  `msedge.exe --remote-debugging-port=9222 --user-data-dir=C:\temp\edge-cdp`
- **Browser Agent** पेज में CDP URL (`http://127.0.0.1:9222`) सेव करें और **Test** दबाएँ।
- फिर query लिखकर **Research** दबाएँ — डिज़ाइन रेफरेंस के लिंक मिलेंगे। ऐजेंट कोई फाइल अपलोड/डाउनलोड नहीं करता।

## 11. Photoshop Integration

- स्टेटस देखें: Photoshop मिला या नहीं, रास्ता और वर्ज़न।
- कोई भी स्प्रेड चुनकर **Open in Photoshop** दबाएँ — पहले layered PSD बनती है, फिर Photoshop में खुलती है (Windows + Photoshop 2023, beta)।

## 12. Settings

- **AI Provider**: `Built-in rules` (मुफ्त, ऑफलाइन) / `Ollama` (लोकल) / `OpenAI-compatible` (बाद में मनचाहा)। यह सिर्फ style सुझाव के लिए है।
- **Photoshop.exe path**, **ICC profile**, **Browser CDP URL**।
- नीचे **System Check** — OS, CPU, RAM, GPU, डिस्क, Photoshop, Node की जानकारी।
- भाषा ऊपर दाएँ ड्रॉपडाउन से बदलें (English / हिंदी / ગુજરાતી)।

## 13. आम समस्याएँ

| समस्या | हल |
| --- | --- |
| "Create Project" पर फोल्डर नहीं मिला | रास्ता जाँचें; फोल्डर में JPG/PNG/WEBP/TIFF फोटो होने चाहिए। |
| Preview धीमा | बहुत बड़ी फोटो में थोड़ा समय लगता है; पहली बार के बाद कैश तेज़ होता है। |
| "No selected photos" | पहले Scan → Select Best Photos चलाएँ। |
| Export में समय लग रहा है | 300 DPI फुल रिज़ॉल्यूशन के लिए सामान्य है। Progress बार देखें। |
| Photoshop नहीं खुला | Settings में `Photoshop.exe` का सही रास्ता दें। पेज का नोट पढ़ें। |
| Voice काम नहीं कर रहा | नीचे वाली पट्टी में कमांड टाइप करके Send दबाएँ; Edge/Chrome में माइक की अनुमति दें। |
| Windows "unknown publisher" दिखाता है | EXE अभी signed नहीं है। "More info" → "Run anyway" दबाएँ। |
