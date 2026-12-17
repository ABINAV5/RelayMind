"""Voice input: your words appear in the box while you speak, then get polished on the server.

The mic button is a small browser component placed right above the text box:
  1. While recording, the browser's own speech recognition (Chrome, Edge, Safari) writes a
     live draft straight into the box, so the speaker sees their words as they talk.
  2. On stop, the recording is sent to the backend (POST /transcribe), which uses OpenAI's
     speech model with a vocabulary hint made from the organisation's own names. That accurate
     text then replaces the live draft. In browsers without live recognition, step 2 still works.
Recordings are not stored. If the component can't load, Streamlit's st.audio_input is used.
"""

import base64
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
# Locale for the browser's live draft (the server transcript uses the plain code above).
LIVE_LOCALE = {"auto": "en-IN", "en": "en-IN", "ne": "ne-NP", "ar": "ar-SA", "fr": "fr-FR", "de": "de-DE",
               "es": "es-ES", "pt": "pt-BR", "zh": "zh-CN", "ja": "ja-JP"}

_CSS = """
.mic { display: flex; align-items: center; gap: .75rem; font-family: inherit; }
button { display: inline-flex; align-items: center; gap: .4rem; border: 1px solid rgba(128, 128, 128, .45);
  background: transparent; color: inherit; border-radius: 999px; padding: .4rem .95rem; font: inherit; font-size: .9rem; cursor: pointer; }
button:hover { border-color: currentColor; }
button.on { background: #dc2626; border-color: #dc2626; color: #fff; }
button:disabled { opacity: .6; cursor: progress; }
.dot { width: .55rem; height: .55rem; border-radius: 50%; background: #dc2626; }
button.on .dot { background: #fff; animation: pulse 1s infinite; }
@keyframes pulse { 50% { opacity: .3; } }
.status { font-size: .85rem; opacity: .7; }
"""

_JS = """export default function(component) {
  const { data, setTriggerValue, parentElement } = component;
  const root = parentElement;
  root.__data = data;                          // latest target box + language, read by the handlers
  let s = root.__mic;
  if (!s) {
    s = root.__mic = { recording: false, pending: null };
    const wrap = document.createElement('div');
    wrap.className = 'mic';
    wrap.innerHTML = '<button type="button"><span class="dot"></span><span class="label">Speak</span></button>' +
                     '<span class="status"></span>';
    root.appendChild(wrap);
    s.button = wrap.querySelector('button');
    s.label = wrap.querySelector('.label');
    s.status = wrap.querySelector('.status');
    s.button.addEventListener('click', () => s.recording ? stop() : start());
  }
  if (s.pending && data.done === s.pending) {  // the server transcript has replaced the live draft
    s.pending = null;
    s.button.disabled = false;
    if (data.final) write(data.final, true);   // show the accurate text and hand it to the app
    s.status.textContent = data.error || 'Done. Check the text before sending.';
  }

  function box() {
    return document.querySelector(`textarea[aria-label="${root.__data.target}"]`);
  }
  function write(text, commit) {               // put text in Streamlit's box the way typing would
    const el = box();
    if (!el) return;
    const setter = Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, 'value').set;
    setter.call(el, text);
    el.dispatchEvent(new Event('input', { bubbles: true }));
    el.scrollTop = el.scrollHeight;
    // Typed text reaches the app when the box loses focus. Without this the box would keep
    // "unsent" text: the app couldn't clear it after asking, and Ask would see an empty box.
    if (commit) { el.focus(); el.blur(); }
  }
  async function start() {
    try {
      s.stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    } catch (e) {
      s.status.textContent = 'Microphone blocked. Allow microphone access in the browser.';
      return;
    }
    s.chunks = [];
    s.recorder = new MediaRecorder(s.stream);
    s.recorder.ondataavailable = (e) => { if (e.data.size) s.chunks.push(e.data); };
    s.recorder.onstop = send;
    s.recorder.start();
    s.recording = true;
    s.button.classList.add('on');
    s.label.textContent = 'Stop';
    s.status.textContent = 'Listening… your words appear in the box below.';
    write('');                                 // a new recording replaces the box
    s.said = '';
    const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SR) { s.status.textContent = 'Listening… the text appears when you press Stop.'; return; }
    const rec = s.live = new SR();
    rec.lang = root.__data.lang;
    rec.continuous = true;
    rec.interimResults = true;
    rec.onresult = (e) => {                    // rebuild from all results each time: no repeated words
      let text = '';
      for (let i = 0; i < e.results.length; i++) text += e.results[i][0].transcript;
      s.current = text;
      write((s.said + ' ' + text).trim());
    };
    rec.onend = () => {                        // browsers stop after a pause: keep the words, listen again
      s.said = (s.said + ' ' + (s.current || '')).trim();
      s.current = '';
      if (s.recording && s.live === rec) { try { rec.start(); } catch (err) {} }
    };
    rec.onerror = () => {};
    try { rec.start(); } catch (err) {}
  }
  function stop() {
    s.recording = false;
    if (s.live) { const rec = s.live; s.live = null; try { rec.stop(); } catch (err) {} }
    s.button.classList.remove('on');
    s.label.textContent = 'Speak';
    s.button.disabled = true;
    s.status.textContent = 'Improving accuracy…';
    if (s.recorder && s.recorder.state !== 'inactive') s.recorder.stop();
    if (s.stream) s.stream.getTracks().forEach((t) => t.stop());
  }
  function send() {
    const mime = (s.recorder.mimeType || 'audio/webm').split(';')[0];
    const blob = new Blob(s.chunks, { type: mime });
    const reader = new FileReader();
    reader.onload = () => {
      s.pending = String(Date.now());
      const draft = box() ? box().value : '';
      setTriggerValue('audio', { id: s.pending, mime: mime, draft: draft, b64: String(reader.result).split(',')[1] });
    };
    reader.readAsDataURL(blob);
  }
  return () => {                               // stop the mic only if the component really left the page
    setTimeout(() => { if (!root.isConnected && s.recording) stop(); }, 0);
  };
}"""

_live_mic = st.components.v2.component("relay_live_mic", html="<div></div>", css=_CSS, js=_JS)


def _transcribe(audio, mime, language):
    """(text, problem): the server transcript of a new recording, or why there is none."""
    digest = hashlib.sha256(audio).hexdigest()
    seen = st.session_state.setdefault("_voice_seen", set())
    if digest in seen:
        return None, ""  # already transcribed on an earlier rerun
    if api.offline():
        return None, "Voice input needs the live server (not available in offline demo mode)."
    with st.spinner("Improving accuracy…"):
        try:
            text = api.transcribe(audio, mime or "audio/wav", language)
        except api.BackendError as exc:
            return None, str(exc)
    seen.add(digest)
    return (text or None), ("" if text else "No speech was recognised. Please try again.")


def mic_text(key, language="auto", label=""):
    """Show the mic; return the transcript of a NEW recording (or None). Each recording is sent once."""
    s = st.session_state
    done_id, problem, final = s.get(key + "_done", (None, "", ""))
    try:
        result = _live_mic(key=key + "_live", on_audio_change=lambda: None,
                           data=dict(target=label, lang=LIVE_LOCALE.get(language, language + "-IN"),
                                     done=done_id, error=problem, final=final))
    except Exception:  # component unavailable: fall back to Streamlit's own recorder
        clip = st.audio_input("Record your voice", key=key, label_visibility="collapsed")
        if clip is None:
            return None
        text, problem = _transcribe(clip.getvalue(), clip.type, language)
        if problem:
            st.warning(problem)
        return text
    clip = getattr(result, "audio", None)
    if not clip or not clip.get("b64"):
        return None
    text, problem = _transcribe(base64.b64decode(clip["b64"]), clip.get("mime"), language)
    final = (text or clip.get("draft") or "").strip()  # if the server fails, keep the live draft
    s[key + "_done"] = (clip.get("id"), problem, final)
    if final:
        s[key + "_text"] = final  # picked up by editor() before the box is drawn
    st.rerun()  # redraw the button with its final status and the box with the accurate text


def editor(key, label, placeholder, limit=4000):
    s = st.session_state
    if s.pop("clear_" + key, False):
        s[key] = ""
        s.pop(key + "_mic", None)  # also reset the fallback recorder, so the old clip disappears
    if final := s.pop(key + "_mic_text", None):
        s[key] = final.strip()[:limit]  # the accurate transcript replaces the live draft
    mic, lang_col = st.columns([3, 2], vertical_alignment="center")
    names = list(LANGS)
    lang_key = key + "_language"
    if lang_key not in s and s.get("voice_language_pref") in names:
        s[lang_key] = s["voice_language_pref"]  # remember the last language used anywhere
    lang = lang_col.selectbox("Language you will speak", names, key=lang_key, label_visibility="collapsed",
                              on_change=lambda: s.__setitem__("voice_language_pref", s[lang_key]))
    with mic:
        transcript = mic_text(key + "_mic", LANGS[lang], label)
    if transcript:
        s[key] = transcript.strip()[:limit]  # fallback recorder path: a new recording REPLACES the box
    return st.text_area(label, key=key, placeholder=placeholder, height=105, max_chars=limit).strip()
