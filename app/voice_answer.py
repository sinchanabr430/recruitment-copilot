import json

import streamlit as st
import streamlit.components.v1 as components

PAGE = """
<style>
body{margin:0;font:13px system-ui,sans-serif}
#bar{display:flex;align-items:center;justify-content:flex-end;gap:8px}
button{width:36px;height:36px;border-radius:50%;border:0;cursor:pointer;font-size:17px;background:transparent;color:#555}
button:hover{background:#eceef2}
#send,#send:hover{background:#2563eb;color:#fff}
#msg{flex:1;color:#889}
.on #msg,.on #mic{color:#dc2626}
#bar:not(.on) #undo{visibility:hidden}
</style>
<div id="bar">
  <span id="msg"></span>
  <button id="undo" type="button" title="Discard">✕</button>
  <button id="mic" type="button" title="Speak or stop"><svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5 11a7 7 0 0 0 14 0M12 18v3"/></svg></button>
  <button id="send" type="button" title="Submit (Enter)">↑</button>
</div>
<script>
const label = __LABEL__, app = window.parent;
const $ = id => document.getElementById(id);
const Speech = app.SpeechRecognition || app.webkitSpeechRecognition;
let rec, on = false, base = "", before = null;
const box = () => [...app.document.querySelectorAll("textarea")]
  .find(t => t.getAttribute("aria-label") === label);
function write(v) {
  const t = box();
  Object.getOwnPropertyDescriptor(app.HTMLTextAreaElement.prototype, "value").set.call(t, v);
  t.dispatchEvent(new app.Event("input", {bubbles: true}));
}
function show(text) {
  $("bar").className = on ? "on" : "";
  $("msg").textContent = text;
}
function stop(text) { on = false; if (rec) rec.abort(); show(text); }
function listen() {
  base = box().value.trim();
  rec = new Speech();
  rec.lang = "en-IN"; rec.continuous = true; rec.interimResults = true;
  rec.onresult = e => { if (on) write((base + " " + [...e.results].map(r => r[0].transcript).join("")).trim()); };
  rec.onerror = e => { if (e.error !== "no-speech") stop("Mic error: " + e.error); };
  rec.onend = () => { if (on) listen(); };
  rec.start();
}
$("mic").onclick = () => {
  if (on) return stop("");
  if (!Speech || !box()) return show("Voice is unavailable. Please use Chrome.");
  box().focus(); before = box().value; on = true; show("Listening..."); listen();
};
$("undo").onclick = () => {
  if (before === null || !box()) return;
  stop(""); box().focus(); write(before); before = null;
};
const submitButton = () => [...app.document.querySelectorAll("button")]
  .find(b => b.textContent.trim() === "Submit answer");
function send() {
  if (!box() || !box().value.trim()) return show("Say or type an answer first.");
  stop(""); box().blur(); before = null;
  setTimeout(() => submitButton()?.click(), 400);
}
$("send").onclick = send;
setInterval(() => {
  const t = box(), b = submitButton();
  if (b) (b.closest('[data-testid="stElementContainer"]') || b).style.display = "none";
  if (t) t.onkeydown = e => {
    if (e.key === "Enter" && !e.shiftKey && !e.isComposing) { e.preventDefault(); send(); }
  };
}, 300);
</script>
"""


def voice_text_area(label, *args, **kwargs):
    typed = st.text_area(label, *args, **kwargs)
    html = PAGE.replace("__LABEL__", json.dumps(label))
    if hasattr(st, "iframe"):
        st.iframe(html, height=44)
    else:
        components.html(html, height=44)
    return typed