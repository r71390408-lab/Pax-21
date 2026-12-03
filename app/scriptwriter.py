"""Hindi explainer script generation with optional OpenAI-compatible DeepSeek API."""
from __future__ import annotations

import os
import re

import httpx


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").strip())


def _template_script(topic: str, video_format: str, sources: list[dict]) -> str:
    usable = [s for s in sources if s.get("url") and s.get("snippet")]
    evidence = "\n".join(
        f"{i}. {s.get('title','Source')} — {_clean(s.get('snippet',''))} (स्रोत: {s['url']})"
        for i, s in enumerate(usable[:8], 1)
    ) or "इस खोज में उपयोगी स्रोत नहीं मिले। कोई तथ्य या आँकड़ा अनुमान से न जोड़ें; पहले आधिकारिक स्रोत खोजें।"
    if video_format == "shorts":
        return f"""[HOOK]
{topic} की चर्चा क्यों हो रही है? 60 सेकंड में समझते हैं कि क्या पता है और क्या अभी जाँचना बाकी है।

[CONTEXT]
{topic} को आसान भाषा में समझें। पहले इसका अर्थ और मौजूदा संदर्भ स्पष्ट करें।

[AVAILABLE SOURCES]
{evidence}

[EXPLAINER]
इन स्रोतों से पुष्ट तथ्य, संबंधित पक्षों के दावे और अनुत्तरित सवाल अलग-अलग रखें। खोज परिणाम का snippet अपने आप प्रमाण नहीं है।

[TAKEAWAY]
दावे और प्रमाण में फर्क रखें। मूल स्रोत खोलें, तारीख जाँचें और बिना पुष्टि के किसी आँकड़े को तथ्य न बताएं।
"""
    return f"""[OPENING — एक मजबूत सवाल]
{topic} की कहानी क्या है, यह अभी क्यों महत्वपूर्ण है और इसका असर किस पर पड़ सकता है? इस explainer में उपलब्ध प्रमाणों के आधार पर समझेंगे।

[CHAPTER 1 — बुनियादी संदर्भ]
विषय की सरल परिभाषा, पृष्ठभूमि और जरूरी शब्द समझाएँ।

[CHAPTER 2 — अभी की स्थिति]
हाल की घटना/घोषणा का संदर्भ दें। तारीख और मूल दस्तावेज़ दिखाएँ; अपुष्ट जानकारी को स्पष्ट रूप से अपुष्ट कहें।

[CHAPTER 3 — उपलब्ध स्रोत]
{evidence}

[CHAPTER 4 — प्रमाण बनाम दावे]
हर दावे को मूल स्रोत से जाँचें। स्वतंत्र रूप से पुष्ट तथ्य, पक्षों के बयान, विशेषज्ञों की राय और अनिश्चितताओं को अलग रखें।

[CHAPTER 5 — अलग-अलग दृष्टिकोण]
संबंधित पक्षों के तर्क निष्पक्ष रूप से रखें। मतभेद या प्रमाण की कमी न छिपाएँ।

[CHAPTER 6 — असर]
संभावित आर्थिक, सामाजिक, तकनीकी या राजनीतिक प्रभाव समझाएँ। अनुमान को निश्चित भविष्यवाणी की तरह पेश न करें।

[CHAPTER 7 — आगे क्या देखना है]
आधिकारिक दस्तावेज़, विश्वसनीय आँकड़े और स्वतंत्र रिपोर्टिंग बताएं जो निष्कर्ष बदल सकते हैं।

[CONCLUSION]
{topic} को समझने के लिए संदर्भ, भरोसेमंद स्रोत और स्वतंत्र पुष्टि जरूरी है। नई जानकारी आने पर निष्कर्ष अपडेट होने चाहिए।

[EDITOR CHECKLIST]
हर स्रोत का मूल पन्ना खोलें, तारीख/इकाई जाँचें, दावों की स्वतंत्र पुष्टि करें और मीडिया लाइसेंस जाँचें।
"""


async def _deepseek_script(topic: str, video_format: str, sources: list[dict]) -> str | None:
    openrouter_key = os.getenv("OPENROUTER_API_KEY", "").strip()
    deepseek_key = os.getenv("DEEPSEEK_API_KEY", "").strip()
    if not openrouter_key and not deepseek_key:
        return None
    if openrouter_key:
        url = os.getenv("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1").rstrip("/") + "/chat/completions"
        model = os.getenv("OPENROUTER_MODEL", "deepseek/deepseek-chat-v3-0324:free")
        key = openrouter_key
        headers = {"Authorization": f"Bearer {key}", "HTTP-Referer": os.getenv("PUBLIC_BASE_URL", "https://pax-21.onrender.com"), "X-Title": "Pax-21 Hindi Explainer"}
    else:
        url = os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com").rstrip("/") + "/chat/completions"
        model = os.getenv("DEEPSEEK_MODEL", "deepseek-chat")
        key = deepseek_key
        headers = {"Authorization": f"Bearer {key}"}
    source_text = "\n".join(
        f"- {s.get('title','')} | {s.get('snippet','')} | {s.get('url','')}"
        for s in sources[:8]
    )
    system = (
        "आप हिंदी के तथ्य-आधारित explainer लेखक हैं। सहज, स्पष्ट, विश्लेषणात्मक, "
        "ऊर्जावान और दर्शक-अनुकूल भाषा लिखें। किसी मौजूदा लेखक/क्रिएटर की हूबहू शैली की नकल न करें। "
        "कभी तथ्य, आँकड़े, उद्धरण या स्रोत न गढ़ें। दावे और सत्यापित तथ्य अलग रखें। "
        "स्रोत snippets को leads मानें, प्रमाण नहीं। जहाँ जानकारी अपुष्ट हो वहाँ साफ बताएं।"
    )
    user = (
        f"विषय: {topic}\nफॉर्मेट: {video_format}\n"
        f"उपलब्ध source leads:\n{source_text or 'कोई स्रोत उपलब्ध नहीं'}\n\n"
        "एक दमदार लेकिन संतुलित हिंदी वीडियो स्क्रिप्ट, शुरुआती hook, अध्याय/दृश्य, "
        "समझने योग्य उदाहरण और अंत में मुख्य takeaway लिखें। Shorts के लिए संक्षिप्त; "
        "long के लिए विस्तृत संरचना। स्रोत URL स्क्रिप्ट में शामिल करें।"
    )
    payload = {
        "model": model,
        "temperature": 0.55,
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
    }
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(45.0, connect=10.0)) as client:
            response = await client.post(url, headers=headers, json=payload)
            response.raise_for_status()
            data = response.json()
        text = data["choices"][0]["message"]["content"].strip()
        return text or None
    except Exception:
        return None


async def build_script(topic: str, video_format: str, sources: list[dict]) -> dict:
    topic = _clean(topic)
    if not topic:
        raise ValueError("topic is required")
    if video_format not in {"shorts", "long"}:
        raise ValueError("video_format must be 'shorts' or 'long'")
    usable = [s for s in sources if s.get("url") and s.get("snippet")]
    generated = await _deepseek_script(topic, video_format, sources)
    script = generated or _template_script(topic, video_format, sources)
    words = len(script.split())
    return {
        "topic": topic,
        "format": video_format,
        "script": script,
        "word_count": words,
        "estimated_minutes_at_130_wpm": round(words / 130, 1),
        "source_count": len(usable),
        "notice": (
            "DeepSeek-assisted draft; human fact-check required."
            if generated
            else "Smart no-key template fallback. Not an LLM-generated or fact-checked final script."
        ),
        "hooks": [
            f"{topic}: असली कहानी क्या है?",
            f"{topic} को headlines से आगे समझिए।",
            f"इस विषय में कौन-से तथ्य पुष्ट हैं और क्या बाकी है?",
        ],
    }
