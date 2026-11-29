# `kaomei/stickman-video-director` — इस प्रोजेक्ट के लिए कौन सा स्टाइल

जाँची गई चीज़: रिपो clone करके `skills/directing-stickman-videos/` पढ़ी —
`SKILL.md`, 85 reference docs, `scripts/`, bundled fonts और assets। लाइसेंस **MIT**।

## यह skill है क्या

| | A · Model Engine | B · Code Engine (पुराना नाम Autopilot) |
|---|---|---|
| तरीक़ा | storyboard + standalone prompts → **Google Flow** जैसे video model से क्लिप | **लोकल renderer** — Node (`@napi-rs/canvas` + `sharp`) और B8 में Python + PIL |
| स्टाइल | A1–A9 (Classic B&W, Modern Pop, Prehistoric, Cozy, Historical, Amber Noir, Rubber Hose, **Studio Ghibli**, Voxel) | B1–B8 (Minimal Line Art, Colorful Hand-Drawn, Retro TV, Survival Thriller, Avatar Explainer, Meme, Pixel Theater, **Greek Mythology**) |
| ख़र्च | video model credits — लंबी फ़िल्म में तेज़ी से बढ़ता है | **शून्य video credits**, सिर्फ़ लोकल रेंडर |

## हमारे लिए रैंकिंग

### 1. B8 · Greek Mythology — सबसे क़रीब, और वजह "Greek" नहीं है

`scripts/b8_scene.py` पढ़िए तो हैरानी होती है — वो **हमारे ही engine जैसा** है:
Python + PIL, "whole drawn cels", layer x/y/rotation, और **camera translation और zoom
जो layer की depth से attenuate होते हैं**। यानी वही parallax मॉडल जो हमारे
`backgrounds.Plate` + `ghibli.Camera` में है। दोनों एक-दूसरे को पढ़कर सुधर सकते हैं।

फ़िट होने की तीन वजहें:
- **विषय:** "myths, legends, and short stories about **power, fate, and difficult
  choices**" — हमारी फ़िल्म ठीक यही है, मिसाल की शक्ल में।
- **दिखना:** "consistent 2D cartoon cast, painterly settings, **warm golden light**" —
  हमारे painted स्टाइल का सगा भाई।
- **आवाज़:** यह इकलौता स्टाइल है जो साफ़ कहता है कि narration के बदले **"a full audio
  master"** दिया जा सकता है। हमारे पास वो पहले से है।

इसके पास जो हमारे पास नहीं: **state cels**, **material overlays**, deterministic replay,
और per-shot `quality_review` export.

### 2. A8 · Studio Ghibli — शक्ल हमारी, रास्ता ग़लत

इसका अपना description हमारी फ़िल्म का description है: *"textured gouache backgrounds,
rich blocks of color, crisp shadows… round heads, dot eyes, thin ink-line limbs"*.
मगर यह **Model Engine** है — यानी Google Flow से generate। वही तीन दिक़्क़तें जो पिछली
बार गिनाई थीं: किरदार खिसकते हैं, देवनागरी टूटती है, और हमारी `cues.json` से
फ़्रेम-दर-फ़्रेम सिंक नहीं होगा।

**इसका सही इस्तेमाल:** Flow वाले माहौल-शॉट्स के लिए **prompt का ढाँचा**
(`references/a8-production-guide.md`, `a8-summer-two-roles-prompts.md`) — रीढ़ के लिए नहीं।

### 3. A1.2 · Classic White-on-Black — हमारे छाया-नाटक का चचेरा भाई

काले कैनवस पर सफ़ेद किरदार। हमारा `shadow` स्टाइल इससे बेहतर बैठता है (लालटेन का घेरा,
कपड़े की बुनावट, गर्म स्क्रीन), मगर इसके composition नियम पढ़ने लायक़ हैं।

### 4. B1 / B2 / B5 — पैरेबल के लिए नहीं, मगर **दूसरी फ़िल्म** के लिए बढ़िया

- **B1 Minimal Line Art** — "near-white paper, lively hand-drawn marks, purposeful
  headline text". explainer के लिए बना है।
- **B2 Colorful Hand-Drawn** — रोज़मर्रा की मनोवैज्ञानिक कहानियाँ।
- **B5 Avatar Explainer** — presenter + expressive stickmen.

इनमें से कोई एक **"आपकी सोसाइटी की conveyance हुई है या नहीं?"** वाले सीधे-सादे
explainer के लिए सही रहेगा — जो इस फ़िल्म के बाद आना ही चाहिए।

### फ़िट नहीं
B3 Retro TV (रहस्य), B4 Survival Thriller (horror gates), B6 Meme, B7 Pixel,
A3 Prehistoric, A9 Voxel, A7 Rubber Hose.

## तीन रुकावटें — साफ़-साफ़

1. **देवनागरी कहीं नहीं है।** bundled fonts: Anton, Archivo Black, Caveat, Noto Sans
   (लैटिन), Nunito। पूरी रिपो में "Devanagari" या "Hindi" का एक भी ज़िक्र नहीं।
   हिंदी caption के लिए font डालना पड़ेगा + `caption_override` (B1/B2/B3) इस्तेमाल करना
   पड़ेगा। skill में "necessary language font fallback" और font-coverage check का
   ज़िक्र है, यानी उसूलन मुमकिन है — मगर हिंदी पर आज़माया हुआ नहीं। हर स्टाइल की
   typography लैटिन के हिसाब से tune है।
2. **यह library नहीं, agent workflow है।** 85 reference docs directing नियमों और QA
   gates के हैं। इसे अपनाने का मतलब है उसका पूरा workflow अपनाना (approval stages,
   acceptance protocols), सिर्फ़ एक renderer import करना नहीं।
3. **मुश्किल काम हम पहले ही कर चुके हैं** — आवाज़-पहले वाली cue sheet, lip-sync
   envelopes, छह pluggable स्टाइल, और perfect देवनागरी। ये skill हिंदी में हमें ये
   नहीं देगी।

## मेरी सलाह

**Engine मत बदलिए। चार चीज़ें उठा लीजिए:**

1. **B8 का cel/camera आर्किटेक्चर** — `scripts/b8_scene.py` पढ़कर अपने engine में
   state cels और material overlays जोड़ें। Act 2 और 3 में काम आएँगे।
2. **इनके QA gates** — ये सबसे क़ीमती हिस्सा है, और स्टाइल से आज़ाद है:
   - पहले **तीन सेकंड** में visual escalation
   - कोई भी principal picture **तीन सेकंड से ज़्यादा** न ठहरे (crop, zoom या subtitle
     बदलने से वो ठहराव रीसेट नहीं होता)
   - **semantic captions** — caption का मतलब तस्वीर से जुड़ा हो
   - **असली MP4 देखकर पास करना**, plan देखकर नहीं ("geometry and pixel change do not
     establish meaning")
3. **A8 का prompt ढाँचा** — Flow वाले माहौल-शॉट्स के लिए।
4. **Thumbnail / publishing kit** — प्रकाशन के वक़्त।

Clone यहाँ है: `/home/user/kaomei/stickman-video-director` (1.7 GB, प्रोजेक्ट से बाहर,
हटाया जा सकता है)।
