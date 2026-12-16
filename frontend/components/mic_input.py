"""Voice input: record in the browser, transcribe on the server with OpenAI.

Streamlit's built-in recorder (st.audio_input) captures the clip in any modern browser;
the backend (POST /transcribe) sends it to OpenAI's speech model with a vocabulary hint made
from the organisation's own names, so vendor names, people and codes come out right.
The text is added to the box below for the user to review. Recordings are not stored.
"""

import hashlib

import streamlit as st

import api_client as api

LANGS = {
    "Auto-detect (best for mixed languages)": "auto",
    "English": "en", "Hindi · हिन्दी": "hi", "Telugu · తెలుగు": "te", "Tamil · தமிழ்": "ta",
    "Kannada · ಕನ್ನಡ": "kn", "Malayalam · മലയാളം": "ml", "Marathi · मराठी": "mr",
    "Bengali · বাংলা": "bn", "Gujarati · ગુજરાતી": "gu", "Punjabi · ਪੰਜਾਬੀ": "pa",
    "Urdu · اردو": "ur", "Nepali · नेपाली": "ne", "Arabic · العربية": "ar", "French · Français": "fr",
    "German · Deutsch": "de", "Spanish · Español": "es", "Portuguese · Português": "pt",
    "Chinese · 中文": "zh", "Japanese · 日本語": "ja",
}


def mic_text(key, language="auto"):
    """Transcript of a NEW recording, or None. Each recording is transcribed only once."""
    clip = st.audio_input("Record your voice", key=key, label_visibility="collapsed")
    if clip is None:
        return None
    audio = clip.getvalue()
    digest = hashlib.sha256(audio).hexdigest()
    seen = st.session_state.setdefault("_voice_seen", set())
    if digest in seen:
        return None  # already transcribed on an earlier rerun
    if api.offline():
        st.info("Voice input needs the live server (it's not available in offline demo mode).")
        return None
    with st.spinner("Transcribing…"):
        try:
            text = api.transcribe(audio, clip.type or "audio/wav", language)
        except api.BackendError as exc:
            st.error(str(exc))
            return None
    seen.add(digest)
    return text or None


def editor(key, label, placeholder, limit=4000):
    s = st.session_state
    if s.pop("clear_" + key, False):
        s[key] = ""
        s.pop(key + "_mic", None)  # also reset the recorder, so the old clip disappears
    with st.expander("Voice input", icon=":material/mic:"):
        st.caption("Press the mic, speak, then press stop. Your words replace the text in the box below, "
                   "so check them before sending. Works in any modern browser (allow microphone access).")
        names = list(LANGS)
        lang_key = key + "_language"
        if lang_key not in s and s.get("voice_language_pref") in names:
            s[lang_key] = s["voice_language_pref"]  # remember the last language used anywhere
        lang = st.selectbox("Language you will speak", names, key=lang_key,
                            on_change=lambda: s.__setitem__("voice_language_pref", s[lang_key]))
        transcript = mic_text(key + "_mic", LANGS[lang])
        if transcript:
            s[key] = transcript.strip()[:limit]  # a new recording REPLACES the box (no leftovers)
            st.success("Your words are in the box below. Please check them before sending.")
    return st.text_area(label, key=key, placeholder=placeholder, height=105, max_chars=limit).strip()
