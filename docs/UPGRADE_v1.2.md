# Om Studio AI Album — v1.2.0 अपग्रेड गाइड (नया Layered PSD Engine)

## क्या बदला

पहले PSD में 4-6 लेयर होती थीं और सारा टेक्स्ट, फ्रेम, शैडो एक ही "Graphics" लेयर में चिपके होते थे। इसलिए Photoshop में layer by layer काम नहीं हो पाता था।

अब हर चीज़ अपनी अलग लेयर में है, और लेयर **groups** में बँटी हैं (नीचे से ऊपर):

| Group | Layers |
| --- | --- |
| **Background** | Gradient + vignette + decor (एक लेयर) |
| **Photos** | हर फोटो की अपनी लेयर, नाम में फ़ाइल का नाम (जैसे `Photo 01 - wedding_012.jpg`) |
| **Overlays** | `Scrim - Title Shade`, हर स्लॉट का `Frame 01`, `Frame 02`, खाली स्लॉट पर `Frame 03 - Empty Photo Slot` |
| **Text** | `Title - Aarav & Ananya` और `Subtitle - Wedding` अलग-अलग लेयर |

Photoshop के Layers पैनल में ऊपर से नीचे: **Text → Overlays → Photos → Background** दिखेगा।

## और सुधार

- **Unicode नाम:** हिंदी/गुजराती फ़ाइल नाम PSD में सही दिखते हैं (`luni` block)।
- **Unique Layer ID:** हर लेयर को Photoshop layer ID मिलती है (`lyid` block)।
- **छोटी फ़ाइल:** लेयर pixels ZIP से compress होते हैं। 36 × 12 in, 300 DPI स्प्रेड अब लगभग 160 MB (पहले ~450 MB) और ~4 सेकंड में लिखा जाता है (build VM पर मापा गया)।
- **Preview = PSD composite:** PSD की composite image और ऐप का preview 1 level के अंदर ही मैच करते हैं (test से चेक)।
- यही नया engine Export और "Open in Photoshop" दोनों जगह लगता है।

## जो अभी नहीं है (ईमानदारी से)

- **Text live Type layer नहीं है:** Title/Subtitle की अलग raster लेयर है और टेक्स्ट उसके नाम में है। Photoshop में टेक्स्ट बदलने के लिए नई टाइप लेयर बनानी होगी (या ऐप से title बदलकर फिर export करें)।
- **Layer mask नहीं:** फोटो का आकार (frame shape) लेयर की transparency में है।
- **Real Photoshop में खोलकर नहीं देखा:** build VM पर Photoshop नहीं है। PSD `psd-tools` से verify किया गया (layer tree, group, names, IDs, pixels)। ZIP लेयर compression PSD spec के मुताबिक Photoshop CS और उसके बाद के संस्करण पढ़ते हैं। अगर आपके Photoshop में कोई दिक्कत आए तो बताइए।

## दूसरे सॉफ़्टवेयर का code क्यों नहीं लिया

किसी दूसरे (बंद/प्रोप्राइटरी) सॉफ़्टवेयर को reverse-engineer करके उसका code अपने ऐप में डालना कॉपीराइट का उल्लंघन है। इसलिए यह अपग्रेड हमारे अपने code पर किया गया है।
