const sessions = new Map();

export default function ({key, data, parentElement, setTriggerValue}) {
  const $ = id => parentElement.querySelector('#' + id);
  const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  const synth = window.speechSynthesis;
  let s = sessions.get(key);
  if (!s) {
    s = {active:false, waiting:false, recognition:null, turn:null, persona:'male',
         language:data.language === 'zh' ? 'zh-CN' : 'en-SG', voice:'', generation:0, status:'Ready'};
    sessions.set(key,s);
  }
  const status = text => { s.status = text; const el = $('status'); if(el) el.textContent = text; };
  const controls = () => { $('start').disabled = s.active || !Recognition || !synth; $('stop').disabled = !s.active; };
  function stop(message='Paused / 已暂停') {
    s.active=false; s.waiting=false; s.generation++;
    if(s.recognition){ s.recognition.abort(); s.recognition=null; }
    if(synth) synth.cancel();
    status(message); controls();
  }
  function voices() {
    const all = synth ? synth.getVoices() : [];
    const same = all.filter(v => v.lang.toLowerCase().startsWith(s.language.slice(0,2)));
    const list = same.length ? same : all;
    const picker=$('voice'); if(!picker) return;
    picker.replaceChildren();
    for(const v of list){ const o=document.createElement('option'); o.value=v.voiceURI; o.textContent=v.name+' · '+v.lang; picker.append(o); }
    const match=list.find(v=>v.voiceURI===s.voice);
    const words=s.persona==='male' ? /david|mark|guy|ryan|yunxi|yunyang|male|george|daniel/ : /zira|aria|jenny|sonia|xiaoxiao|xiaoyi|female|samantha|susan/;
    const chosen=match || list.find(v=>words.test(v.name.toLowerCase())) || list[0];
    if(chosen){s.voice=chosen.voiceURI; picker.value=s.voice;}
  }
  function listen(){
    if(!s.active || s.waiting || s.recognition) return;
    const r=new Recognition(); s.recognition=r; r.lang=s.language; r.continuous=false; r.interimResults=false;
    let received=false;
    r.onstart=()=>status('Listening… / 正在听你说');
    r.onresult=e=>{
      if(!s.active || s.recognition!==r || received) return;
      const text=Array.from(e.results).filter(x=>x.isFinal).map(x=>x[0].transcript).join(' ').trim();
      if(!text) return;
      received=true; s.waiting=true; s.recognition=null; r.abort();
      const heard=$('heard'); if(heard) heard.textContent='Heard / 听到：'+text;
      status('Thinking… / 正在理解');
      s.send('utterance',{text,persona:s.persona,language:s.language});
    };
    r.onerror=e=>{if(s.recognition!==r)return; s.recognition=null; stop('Microphone / speech recognition: '+e.error+'。请检查权限或使用 Chrome。');};
    r.onend=()=>{if(s.recognition!==r)return;s.recognition=null;if(s.active&&!received)stop('No speech detected / 未听到语音，请重新开始。');};
    try{r.start();}catch(e){s.recognition=null;stop('Could not start microphone / 麦克风无法启动');}
  }
  function speak(text, resume){
    if(!synth){status('Speech synthesis not available');return;}
    if(s.recognition){s.recognition.abort();s.recognition=null;}
    const generation=++s.generation; synth.cancel();
    const u=new SpeechSynthesisUtterance(text); u.lang=s.language;
    const voice=synth.getVoices().find(v=>v.voiceURI===s.voice); if(voice)u.voice=voice;
    u.rate=s.persona==='male'?.91:.94; u.pitch=s.persona==='male'?.83:.94; u.volume=1;
    status('Speaking… / 正在说话');
    u.onend=()=>{if(generation!==s.generation)return;if(resume&&s.active)listen();else status('Ready / 就绪');};
    u.onerror=()=>{if(generation===s.generation)stop('Speech playback failed / 语音播放失败，请重新开始');};
    synth.speak(u);
  }
  s.send=setTriggerValue;
  $('persona').value=s.persona; $('language').value=s.language;
  $('persona').onchange=()=>{s.persona=$('persona').value;s.voice='';voices();};
  $('language').onchange=()=>{stop();s.language=$('language').value;s.voice='';voices();};
  $('voice').onchange=()=>{s.voice=$('voice').value;};
  $('preview').onclick=()=>{stop();speak(s.language.startsWith('zh')?'收到。实验记录已准备好。请告诉我，这次反应的温度是多少？':'Understood. Your record is ready. What was the reaction temperature this time?',false);};
  $('start').onclick=()=>{s.active=true;s.waiting=false;s.turn=data.turn;controls();speak(data.question,true);};
  $('stop').onclick=()=>stop();
  voices(); if(synth&&!s.voiceListener){s.voiceListener=voices;synth.addEventListener('voiceschanged',voices);}
  controls(); status(s.status);
  if(!Recognition)status('Speech recognition unavailable / 此浏览器不支持语音识别，请用 Chrome。');
  if(s.active && s.turn!==data.turn){s.turn=data.turn;s.waiting=false;speak(data.question,true);}
  return ()=>{stop(); if(synth&&s.voiceListener)synth.removeEventListener('voiceschanged',s.voiceListener);sessions.delete(key);};
}
