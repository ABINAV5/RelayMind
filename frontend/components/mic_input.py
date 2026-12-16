"""Voice input with the browser's free speech recognition (Chrome / Edge).

Fixes for repeated words:
- only FINAL results are used (no interim text), and phrases that some browsers (notably
  Chrome on Android) send again cumulatively are collapsed;
- only one recogniser can listen at a time (an older one left over from a rerun is stopped);
- every recording gets a unique id, and Python appends a recording only once, however many
  times Streamlit reruns the page.
"""

import json

import streamlit as st

LANGS = {
    "English (India)": "en-IN", "English (US)": "en-US", "English (UK)": "en-GB",
    "Hindi · हिन्दी": "hi-IN", "Telugu · తెలుగు": "te-IN", "Tamil · தமிழ்": "ta-IN",
    "Kannada · ಕನ್ನಡ": "kn-IN", "Malayalam · മലയാളം": "ml-IN", "Marathi · मराठी": "mr-IN",
    "Bengali · বাংলা": "bn-IN", "Gujarati · ગુજરાતી": "gu-IN", "Punjabi · ਪੰਜਾਬੀ": "pa-Guru-IN",
    "Urdu · اردو": "ur-IN", "Odia · ଓଡ଼ିଆ": "or-IN", "Nepali · नेपाली": "ne-NP",
    "Arabic · العربية": "ar-SA", "French · Français": "fr-FR", "German · Deutsch": "de-DE",
    "Spanish · Español": "es-ES", "Portuguese · Português": "pt-BR", "Chinese · 中文": "zh-CN",
    "Japanese · 日本語": "ja-JP",
}

speech = st.components.v2.component(
    "relay_voice",
    html='<button type="button">◉ Speak</button> <small role="status"></small>',
    css="""button{border:1px solid #8591a9;border-radius:22px;color:inherit;background:transparent;
           padding:8px 16px;font:inherit;cursor:pointer}small{font:inherit;font-size:12px;margin-left:8px}""",
    js="""
const ACTIVE = (window.__relayVoice = window.__relayVoice || {current: null});

function collapseRepeats(text) {
  // "check the vpn check the vpn check the vpn" -> "check the vpn" (2+ word phrases only,
  // so a deliberate "very very" is kept). Works for every script (Unicode letters).
  let out = text.replace(/\\s+/g, ' ').trim(), prev;
  do {
    prev = out;
    out = out.replace(/((?:[\\p{L}\\p{M}\\p{N}'’.-]+\\s+){1,}[\\p{L}\\p{M}\\p{N}'’.-]+)(?:\\s+\\1)+/giu, '$1');
  } while (out !== prev);
  return out;
}

export default function(component) {
  const {parentElement: root, data, setTriggerValue} = component;
  const btn = root.querySelector('button'), status = root.querySelector('small');
  const Speech = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!Speech) { btn.disabled = true; status.textContent = 'Voice input needs Chrome or Edge. Please type.'; return; }

  let rec = null, finals = [];
  const stop = () => { try { rec && rec.stop(); } catch (e) {} };

  btn.onclick = () => {
    if (rec) { stop(); return; }
    if (ACTIVE.current) { try { ACTIVE.current.abort(); } catch (e) {} }  // one listener at a time
    rec = new Speech();
    ACTIVE.current = rec;
    rec.lang = data.lang;
    rec.continuous = true;          // keep listening through short pauses until Stop
    rec.interimResults = false;     // final text only: no partial duplicates
    rec.maxAlternatives = 1;
    finals = [];
    rec.onresult = (e) => {
      for (let i = e.resultIndex; i < e.results.length; i++) {
        if (!e.results[i].isFinal) continue;
        const t = e.results[i][0].transcript.trim();
        if (!t) continue;
        const last = finals[finals.length - 1] || '';
        if (last && t.toLowerCase().startsWith(last.toLowerCase())) finals[finals.length - 1] = t; // cumulative repeat
        else if (t.toLowerCase() !== last.toLowerCase()) finals.push(t);
      }
      status.textContent = 'Listening… ' + finals.length + ' phrase(s)';
    };
    rec.onerror = (e) => {
      status.textContent = e.error === 'not-allowed' ? 'Microphone blocked. Allow it in the browser.'
                         : e.error === 'no-speech' ? 'No speech heard. Try again.'
                         : 'Could not hear you (' + e.error + '). Try again or type.';
    };
    rec.onend = () => {
      const text = collapseRepeats(finals.join(' '));
      if (ACTIVE.current === rec) ACTIVE.current = null;
      rec = null; finals = [];
      btn.textContent = '◉ Speak';
      if (text) {
        setTriggerValue('text', JSON.stringify({id: Date.now() + '-' + Math.random().toString(36).slice(2), text}));
        status.textContent = 'Added below. Please review before sending.';
      }
    };
    rec.start();
    btn.textContent = '◼ Stop';
    status.textContent = 'Listening… press Stop when you finish.';
  };
  return () => { btn.onclick = null; stop(); };
}
""")


def mic_text(key, language="en-IN"):
    """The text of a NEW recording, or None (each recording is returned once only)."""
    result = speech(key=key, data={"lang": language}, on_text_change=lambda: None)
    raw = result.text
    if not raw:
        return None
    try:
        payload = json.loads(raw)
        rec_id, text = payload["id"], payload["text"]
    except (ValueError, KeyError, TypeError):
        return None
    seen = st.session_state.setdefault("_voice_seen", set())
    if rec_id in seen:
        return None  # already added on an earlier rerun
    seen.add(rec_id)
    return text.strip() or None


def editor(key, label, placeholder, limit=4000):
    s = st.session_state
    if s.pop("clear_" + key, False):
        s[key] = ""
    with st.expander("Voice input", icon=":material/mic:"):
        st.caption("Works in Chrome and Edge. Your browser may ask for microphone access and use an "
                   "online speech service. Speak, press Stop, then review the text before sending.")
        names = list(LANGS)
        lang_key = key + "_language"
        if lang_key not in s and s.get("voice_language_pref") in names:
            s[lang_key] = s["voice_language_pref"]  # remember the last language used anywhere
        lang = st.selectbox("Speech language", names, key=lang_key,
                            on_change=lambda: s.__setitem__("voice_language_pref", s[lang_key]))
        transcript = mic_text(key + "_mic", LANGS[lang])
        if transcript:
            s[key] = (s.get(key, "") + " " + transcript).strip()[:limit]
    return st.text_area(label, key=key, placeholder=placeholder, height=105, max_chars=limit).strip()
