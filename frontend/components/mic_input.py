"""
RelayMind — Mic button: speech -> text, using the BROWSER's free speech recognition.   SPEC ONLY.

WHAT TO BUILD
-------------
mic_text(key: str, language: str = "en-IN") -> str | None
    Show a mic button. While recording, the user speaks; when they stop, return the
    recognised text (or None). Put the text into the text box below it so the user can
    EDIT it before sending (speech recognition makes mistakes).

How (free, no API key):
- Use the browser Web Speech API (SpeechRecognition / webkitSpeechRecognition).
  Easiest in Streamlit: the `streamlit-mic-recorder` package ->
      from streamlit_mic_recorder import speech_to_text
      text = speech_to_text(language="en-IN", start_prompt="🎤 Speak", stop_prompt="⏹ Stop",
                            just_once=True, key=key)
  (add `streamlit-mic-recorder` to frontend/requirements.txt). Check the package's README
  that speech_to_text uses the browser's recognition, not a paid service.
- Language selector next to the mic: English (India) "en-IN", Hindi "hi-IN", Telugu "te-IN",
  Tamil "ta-IN" (store choice in session_state). Answers are stored as text, in any language.

Browser support: works in Chrome and Edge (desktop + Android). Firefox/Safari may not
support it: detect failure and show "Voice input isn't supported in this browser — please type."
The browser asks for microphone permission the first time; explain that in a caption.

Use it in:
- Expert workspace: interview answer box AND the "Share freely" note box.
- Successor workspace: question box AND the "Add an update" box.
"""
