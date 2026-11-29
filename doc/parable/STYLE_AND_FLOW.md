# स्टाइल का मेन्यू, और Flow कहाँ फ़ायदा देगा कहाँ नुक़सान

ट्रायल रील (`out/Kal_Aa_Jao_trial_480p.mp4`) के बाद के दो फ़ैसले।

---

## भाग 1 — कौन-कौन से स्टाइल इस फ़िल्म में डाले जा सकते हैं

एक ही फ़िल्म में कई स्टाइल तभी चलते हैं जब हर स्टाइल का **एक मतलब** तय हो। दर्शक
स्टाइल बदलते ही समझ जाता है कि अब बात का दर्जा बदल गया। इसलिए नीचे हर स्टाइल के
साथ उसका "काम" लिखा है — सजावट नहीं।

| # | स्टाइल | दिखता कैसा है | इस फ़िल्म में उसका काम | कोड से बनेगा? |
|---|---|---|---|---|
| **A** | **पेंटेड 2.5D (Ghibli-अंदाज़)** — *अभी यही है* | गौश आसमान, सेल-शेडेड बादल, सपाट भराव + एक सख़्त छाया, परतों वाला parallax | **मिसाल / कहानी** — पूरा Act 1 और 2। फ़िल्म की मुख्य ज़ुबान | हाँ, बना हुआ है |
| **B** | **छाया-नाटक / कठपुतली** | लालटेन के पीछे काले सिल्हूट, दिखते हुए जोड़, किरण में धूल | **काज़ी की पंचायत (Act 2)** — इंसाफ़ का हिस्सा। चेहरे ग़ायब, आवाज़ पर पूरा ज़ोर | हाँ, आसान — मौजूदा figures को backlight कर दें |
| **C** | **वुडकट / लिनोकट (लोक-छाप)** | 2–3 रंग, मोटी काली लाइन, काग़ज़ की बनावट | **टाइटल, अध्याय-कार्ड, कहावतें** — "गाय अमानत में…" जैसी लाइनें | हाँ, posterize + edge pass |
| **D** | **विंटेज सीपिया / आर्काइवल** | दानेदार, फीका, झिलमिलाता प्रोजेक्टर | **तारीख़ें और असली रिकॉर्ड** — 1874 / 1973 / 2008। C.S. 51 फ़िल्म की ज़ुबान | हाँ, `vintage_engine.py` पहले से है |
| **E** | **ब्लूप्रिंट / तकनीकी ड्रॉइंग** | नीली शीट, सफ़ेद लाइनें, डाइमेंशन तीर | **FSI वाला लम्हा** — प्लान पर मंज़िलें उगती हुई। सबसे साफ़ तरीक़ा ये दिखाने का कि "ज़मीन वही, हक़ नया" | हाँ, और बहुत असरदार |
| **F** | **एविडेंस बोर्ड** | कॉर्क बोर्ड, असली कागज़ात, लाल डोरी | **Act 3 — असली केस**। मिसाल ख़त्म, सबूत शुरू | हाँ, `board_engine.py` बना हुआ है |
| **G** | **फ़ोटो-रियल सिनेमैटिक (Flow / Veo)** | असली रोशनी, असली बारिश, असली बनावट | सिर्फ़ **माहौल के कटअवे** — नीचे भाग 2 देखें | नहीं, जनरेट करना पड़ेगा |

### सुझाई हुई तरतीब
```
Act 1  मिसाल          → A (पेंटेड), बीच-बीच में G के 2–3 सेकंड के माहौल-शॉट
Act 2  काज़ी का इंसाफ़  → B (छाया-नाटक), फ़ैसले की लाइन पर C (वुडकट कार्ड)
       FSI का लम्हा    → E (ब्लूप्रिंट)
Act 3  असली केस        → D + F (सीपिया + एविडेंस बोर्ड) — हार्ड कट
```
यही हार्ड कट फ़िल्म का मक़सद है: एक ही जुमला, मिसाल में और अदालत में।

---

## भाग 2 — Flow की वीडियो डालें या नहीं?

**छोटा जवाब: हाँ, मगर सिर्फ़ माहौल के लिए — किरदारों के लिए कभी नहीं।**

### जहाँ Flow साफ़ जीतता है
असली रोशनी, असली बारिश, असली बनावट। ये चीज़ें कोड से बनाने में घंटों लगते हैं और
फिर भी नक़ली लगती हैं:

- मुंबई की शाम, छतों के ऊपर से, धुंध में डूबता सूरज
- चॉल की दीवार पर बारिश, पानी की धार, टपकता छज्जा
- पंखे की परछाईं दीवार पर घूमती हुई
- खिड़की की किरण में तैरती धूल
- रजिस्टर का पन्ना पलटना, स्टाम्प लगना, ताला, चाबी, चाय का गिलास
- खेत में गाय और बछड़ा, सुनहरी रोशनी में
- पुराने हॉल में लकड़ी के खंभे और रोशनी की किरण (काज़ी के सीन का माहौल)

इन सबमें **न कोई चेहरा है, न कोई लिखावट, न कोई continuity** — यानी Flow की तीनों
कमज़ोरियाँ छू ही नहीं रहीं।

### जहाँ Flow साफ़ हारता है — और यही ज़्यादातर फ़िल्म है

1. **किरदार एक जैसे नहीं रहते।** जोशी काका तीसरे शॉट और ग्यारहवें शॉट में एक ही आदमी
   होने चाहिए। Flow के reference images से थोड़ा सुधरता है, मगर चेहरा खिसकता रहता है।
   (हमारे engine के किरदार एक parametric spec से बनते हैं — वो बदल ही नहीं सकते।)
2. **हिंदी लिखावट गड़बड़ आती है।** "सेठ बिल्डर्स", "धारा 163", सबटाइटल — generated
   वीडियो में देवनागरी अक्सर टूटी-फूटी निकलती है। कोड में वो perfect है।
3. **आवाज़ से सिंक नहीं होगा।** हमारी पूरी फ़िल्म `cues.json` पर कटती है — हर कट,
   हर जबड़े की हरकत, हर सबटाइटल नैरेशन से निकलता है। Flow 8-सेकंड के टुकड़े देता है
   जिन्हें आप आवाज़ पर फ़्रेम-दर-फ़्रेम नहीं बिठा सकते। डायलॉग वाले शॉट में ये घातक है।
4. **दोबारा वही नहीं मिलता।** एक शॉट में रंग बदलना हो तो कोड में एक लाइन बदलती है और
   बाक़ी सब वैसा ही रहता है। Flow में दोबारा generate करने पर पूरा शॉट बदल जाता है।
5. **हर बार क्रेडिट लगते हैं।** बीस बार timing ठीक करनी है — कोड में मुफ़्त, Flow में नहीं।

### और एक बात जो तकनीकी नहीं, मगर सबसे अहम है

ये फ़िल्म एक **असली** मुंबई मामले (C.S. No. 51) की बहन है। अगर इसमें फ़ोटो-रियल
"बिल्डर" और "सोसाइटी मीटिंग" दिखेगी, तो दर्शक उसे **असली फ़ुटेज** समझेगा। जो किरदार
काल्पनिक हैं, उन्हें असली जैसा दिखाना फ़िल्म की साख़ के ख़िलाफ़ है — और किसी असली
आदमी से शक्ल मिल जाने का ख़तरा अलग।

**इसलिए नियम एक ही रखिए, और वो पूरी फ़िल्म का उसूल बन जाएगा:**

> **जो असली है (दस्तावेज़, तारीख़ें, रिकॉर्ड) — वो documentary ज़ुबान में।
> जो मिसाल है (किरदार, कहानी) — वो पेंटेड ज़ुबान में।
> फ़ोटो-रियल सिर्फ़ वहाँ जहाँ कोई दावा नहीं किया जा रहा — आसमान, बारिश, धूल, बनावट।**

### Flow फ़ुटेज को फ़िल्म में घोलने का तरीक़ा

कच्ची Flow क्लिप सीधे काटने पर स्टाइल टूट जाता है। उसे उसी pipeline से गुज़ारना है
जिससे बाक़ी फ़िल्म गुज़रती है — `paper → grade → bloom → vignette → grain` — और साथ में
हल्का posterize, ताकि वो "पेंटेड दुनिया की खिड़की" लगे, न कि चिपकाया हुआ टुकड़ा।
`film.py` में इसके लिए एक `plate_from_video()` रास्ता जोड़ना है: कोई भी mp4 डालिए,
वो अपने-आप फ़िल्म के रंग में ढल जाएगी।

---

## भाग 3 — Flow के लिए तैयार prompts (कॉपी-पेस्ट)

हर एक 4–8 सेकंड, कोई चेहरा नहीं, कोई लिखावट नहीं, कैमरा धीमा।
अंत में हमेशा: *no text, no captions, no logos, no people's faces.*

**1. शुरुआती माहौल — मुंबई की शाम**
> Slow aerial drift over the rooftops of an old low-rise Mumbai residential colony at dusk, water tanks and laundry lines in silhouette, warm haze, the sun low behind distant towers, soft golden light, gentle handheld float, cinematic, 35mm, shallow depth. No text, no captions, no logos, no people's faces.

**2. चॉल पर बारिश**
> Heavy monsoon rain running off the edge of a concrete balcony of an old Mumbai building, water streaming from a rusted drainpipe, wet railing, blurred warm window light behind, locked-off camera, slow motion, moody overcast light, cinematic. No text, no captions, no logos, no people's faces.

**3. पंखे की परछाईं**
> A slow ceiling fan turning in a small Indian office, its shadow sweeping across a pale distempered wall, late afternoon sunlight through a grille window, dust floating in the beam, static camera, quiet, cinematic, warm. No text, no captions, no logos, no people's faces.

**4. रजिस्टर का पन्ना**
> Extreme close-up of an old ledger register being closed, thick yellowed pages with faint ruled lines, a hand leaving frame, dust motes, warm desk lamp light, shallow depth of field, macro, cinematic. No text, no captions, no logos, no faces.

**5. ताला और चाबी**
> Macro shot of an old brass padlock on a weathered wooden door, a key turning slowly, flecks of rust and paint, soft daylight from one side, shallow focus, cinematic, quiet. No text, no captions, no logos, no faces.

**6. गाय और बछड़ा**
> A white cow and her calf standing in a green field in warm late-afternoon light, long shadows, a lone tree behind, gentle breeze in the grass, slow push in, backlit golden hour, cinematic, natural. No text, no captions, no logos, no people.

**7. काज़ी का हॉल (माहौल)**
> Interior of an old stone and timber hall, thick columns, a single shaft of sunlight falling across a worn floor, dust suspended in the beam, deep shadows, no furniture, slow dolly forward, cinematic, reverent, warm. No text, no captions, no logos, no people.

**8. इमारत उठती हुई (FSI)**
> Low angle looking up a construction tower crane against a bright sky, green safety netting rippling, slow tilt up along the scaffolding, clouds moving behind, cinematic, high contrast daylight. No text, no captions, no logos, no people's faces.

### Flow में सेटिंग
- 16:9, 1080p, सबसे ज़्यादा quality — नीचे 854×480 पर आना ही है, तो ऊपर से जगह रखिए
- हर prompt के 2–3 takes, सबसे शांत वाला चुनिए (Flow ज़्यादा "drama" डाल देता है)
- कैमरा हमेशा धीमा: *slow push in / locked off / gentle drift*. तेज़ कैमरा पेंटेड
  शॉट्स के साथ नहीं कटेगा
- **कोई लिखावट मत माँगिए।** सारी लिखावट कोड से आएगी, perfect देवनागरी में

---

## नतीजा

| | किससे बनेगा |
|---|---|
| किरदार, डायलॉग, lip-sync, सबटाइटल, हर कट | **कोड** (बदलना नहीं) |
| तारीख़ें, दस्तावेज़, एविडेंस बोर्ड (Act 3) | **कोड** (`board_engine.py`, `vintage_engine.py`) |
| FSI का लम्हा | **कोड** — ब्लूप्रिंट स्टाइल |
| काज़ी की पंचायत | **कोड** — छाया-नाटक |
| आसमान, बारिश, धूल, पंखा, ताला, काग़ज़, गाय, पुराना हॉल | **Flow** — 2–4 सेकंड के कटअवे, फ़िल्म के रंग में ढालकर |

यानी Flow फ़िल्म की **रीढ़** नहीं, उसकी **हवा** बनेगा। और यही उसका सबसे अच्छा इस्तेमाल है।
