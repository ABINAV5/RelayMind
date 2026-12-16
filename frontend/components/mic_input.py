import streamlit as st

LANGS = {"English (India)": "en-IN", "Hindi": "hi-IN", "Telugu": "te-IN", "Tamil": "ta-IN"}
speech = st.components.v2.component("relay_voice", html='<button type="button">◉ Speak</button> <small role="status"></small>',
    css="""button{border:1px solid #8591a9;border-radius:22px;color:inherit;background:transparent;
           padding:8px 16px;font:inherit;cursor:pointer}small{font:inherit;font-size:12px}""",
    js="""export default function(component) {
      const {parentElement: root, data, setTriggerValue} = component;
      const btn=root.querySelector('button'), status=root.querySelector('small');
      const Speech=window.SpeechRecognition || window.webkitSpeechRecognition;
      if(!Speech){btn.disabled=true;status.textContent='Voice unavailable. Please type.';return;}
      let active=false;
      const rec=new Speech(); rec.lang=data.lang;
      rec.onresult=e=>setTriggerValue('text',e.results[0][0].transcript);
      rec.onerror=()=>status.textContent='Could not hear you. Check permissions or type.';
      rec.onend=()=>{active=false;btn.textContent='◉ Speak'};
      btn.onclick=()=>{
        if(active){rec.stop();return}
        status.textContent='';rec.start();active=true;btn.textContent='◼ Stop';
      };
      return ()=>{btn.onclick=null;rec.abort()};
    }""")


def mic_text(key, language="en-IN"):
    result = speech(key=key, data={"lang": language}, on_text_change=lambda: None)
    return result.text


def editor(key, label, placeholder, limit=4000):
    s = st.session_state
    if s.pop("clear_" + key, False):
        s[key] = ""
    with st.expander("Voice input", icon=":material/mic:"):
        st.caption("Your browser may request microphone access and use an online speech service. Review before sending.")
        lang = st.selectbox("Speech language", list(LANGS), key=key+"_language")
        transcript = mic_text(key+"_mic", LANGS[lang])
        if transcript:
            s[key] = (s.get(key, "") + " " + transcript).strip()[:limit]
    return st.text_area(label, key=key, placeholder=placeholder, height=105, max_chars=limit).strip()
