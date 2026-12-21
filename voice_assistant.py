"""Browser speech input/output for the existing experimental conversation."""
from pathlib import Path
import streamlit as st


def render(key, question, turn, language):
    if not hasattr(st.components, 'v2'):
        st.info('Voice mode requires a newer Streamlit version. Text input is still available.')
        return None
    component = st.components.v2.component(
        'biomat_voice', html='''<div class="voice"><div class="line">
        <label>角色 / Persona <select id="persona"><option value="male">Alden · 沉稳男声</option><option value="female">Ada · 从容女声</option></select></label>
        <label>语言 / Language <select id="language"><option value="zh-CN">中文</option><option value="en-SG">English</option></select></label>
        <label>音色 / Voice <select id="voice"></select></label></div>
        <div class="line"><button id="preview">试听 / Preview</button><button id="start">开始语音 / Start voice</button><button id="stop" disabled>暂停 / Stop</button></div>
        <p id="status" role="status" aria-live="polite">Ready</p><p id="heard" aria-live="polite"></p>
        <small>说「读出记录」核对草稿，再说「确认保存」。English: “read draft”, then “confirm save”. 语音可能由浏览器服务处理。</small></div>''',
        css='''.voice{padding:14px;border:1px solid #cbd5e1;border-radius:12px;background:#f7faff}.line{display:flex;gap:10px;flex-wrap:wrap;align-items:end;margin-bottom:9px}label{font-size:13px;display:flex;flex-direction:column;gap:4px}select,button{padding:7px 10px;font:inherit;border:1px solid #b6c4d9;border-radius:7px;color:#162c4d;background:white}#start{background:#002F86;color:white}button:disabled{opacity:.45}p{margin:6px 0;font-size:14px}small{color:#475569}''',
        js=Path(__file__).with_name('voice_assistant.js').read_text(encoding='utf-8'),
    )
    result = component(key=key, data={'question': question, 'turn': turn, 'language': language},
                       on_utterance_change=lambda: None)
    return result.utterance
