const sessions = new Map();

// Voice selection is split in two: the persona decides gender + default tone, the voice list only
// shows voices that match both the persona gender and the chosen language. Natural/neural voices
// (Edge) are sorted first; the old defaults ground a SAPI voice down until it sounded synthetic.
const PERSONAS = {
  male: {
    rate: 0.94, pitch: 0.92,
    hints: /david|mark|guy|ryan|yunxi|yunyang|yunye|kangkang|\bmale\b|george|daniel|\bleon\b/i,
  },
  female: {
    rate: 0.97, pitch: 0.99,
    hints: /zira|aria|jenny|sonia|xiaoxiao|xiaoyi|huihui|yaoyao|\bfemale\b|samantha|susan|\bada\b/i,
  },
};
const NATURAL = /natural|neural|premium|enhanced|wavenet|studio/i;

const SAMPLES = {
  en: ['Understood. What was the reaction temperature?', 'I have recorded three grams of dry biomass.',
       'Was the molar ratio one to two, or two to one?', 'Did you use a ball mill after heating?',
       'We are still missing the reaction time.', 'No problem. We can leave that measurement blank.',
       'The sample was heated at one hundred and twenty degrees Celsius.', 'Before I save, let us verify the record.',
       'That is inconsistent with the earlier value. Which one is correct?', 'Done. Your experiment is ready to review.'],
  zh: ['收到。这次反应的温度是多少？','已经记录三克干生物质。','请确认摩尔比是一比二，还是二比一？',
       '加热之后，你有没有进行球磨？','现在还缺反应时间。','没关系，我们可以先把这个测量值留空。',
       '已记录，加热温度是一百二十摄氏度。','保存之前，我们先核对一下记录。','这个数值和之前的不同，哪个才是正确的？','好了。实验记录已准备好，可以核对。']
};

function cleanSpeech(text, language) {
  return String(text || '')
    .replace(/[*#`_>]/g, '')
    .replace(/^\s*[-•]\s*/gm, '')
    .replace(/^\s*\d+[.)、]\s*/gm, '')
    .replace(/\n+/g, language.startsWith('zh') ? '。' : '. ')
    .replace(/\s{2,}/g, ' ')
    .trim();
}

export default function ({key, data, parentElement, setTriggerValue}) {
  const $ = id => parentElement.querySelector('#' + id);
  const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  const synth = window.speechSynthesis;
  let s = sessions.get(key);
  if (!s) {
    s = {active:false, waiting:false, recognition:null, turn:null, persona:'male',
         language:data.language === 'zh' ? 'zh-CN' : 'en-US', voice:'', rate:null, pitch:null, sample:0,
         generation:0, status:'Ready', heartbeat:null};
    sessions.set(key, s);
  }
  const defaults = () => PERSONAS[s.persona] || PERSONAS.male;
  const status = text => { s.status = text; const el = $('status'); if(el) el.textContent = text; };
  const controls = () => { $('start').disabled = s.active || !Recognition || !synth || !s.voice; $('preview').disabled = !synth || !s.voice; $('stop').disabled = !s.active; };
  function clearHeartbeat() {
    if (s.heartbeat) { clearInterval(s.heartbeat); s.heartbeat = null; }
  }
  function stop(message='Paused / 已暂停') {
    s.active=false; s.waiting=false; s.generation++;
    clearHeartbeat();
    if(s.recognition){ s.recognition.abort(); s.recognition=null; }
    if(synth) synth.cancel();
    status(message); controls();
  }
  function voices() {
    const all = synth ? synth.getVoices() : [];
    const lang = s.language.slice(0, 2).toLowerCase();
    const sameLang = all.filter(v => v.lang.toLowerCase().startsWith(lang));
    const sameGender = sameLang.filter(v => defaults().hints.test(v.name.toLowerCase()));
    // natural / neural voices first, then alphabetical
    sameGender.sort((a, b) => {
      const qa = NATURAL.test(a.name.toLowerCase()) ? 1 : 0;
      const qb = NATURAL.test(b.name.toLowerCase()) ? 1 : 0;
      return qb - qa || a.name.localeCompare(b.name);
    });
    const picker = $("voice");
    if (!picker) return;
    picker.replaceChildren();
    for (const v of sameGender) {
      const o = document.createElement("option");
      o.value = v.voiceURI;
      o.textContent = v.name;
      picker.append(o);
    }
    // the voice already chosen survives a rerun
    const keep = sameGender.find(v => v.voiceURI === s.voice);
    const choice = keep || sameGender[0];
    if (choice) {
      s.voice = choice.voiceURI;
      picker.value = s.voice;
      picker.disabled = sameGender.length < 2;
      if (!s.active) status("Ready / 就绪");
      $('engine').textContent = `${NATURAL.test(choice.name) ? 'Natural / Neural' : 'Installed system voice'} · ${choice.name}`;
    } else {
      s.voice = "";
      $('engine').textContent = 'No matching voice / 没有可用的匹配音色';
      picker.disabled = true;
      const label = s.language.toLowerCase().startsWith("zh") ? "中文" : "English";
      status(sameLang.length
        ? "No " + (s.persona === "male" ? "male" : "female") + " voice for " + label +
          ". Add one in the OS speech settings, or switch persona / language."
        : "No " + label + " voice installed. Add one in the OS speech settings, or switch language.");
    }
    controls();
  }
  function samples(){
    const list=SAMPLES[s.language.startsWith('zh')?'zh':'en'];
    const picker=$('sample'); picker.replaceChildren();
    list.forEach((line,i)=>{const o=document.createElement('option');o.value=i;o.textContent=`${i+1}. ${line}`;picker.append(o);});
    picker.value=String(s.sample);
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
    const generation=++s.generation; synth.cancel(); clearHeartbeat();
    const u=new SpeechSynthesisUtterance(cleanSpeech(text, s.language));
    const voice=synth.getVoices().find(v=>v.voiceURI===s.voice);
    if(voice){u.voice=voice;u.lang=voice.lang;}else{u.lang=s.language;}
    const d=defaults();
    u.rate=s.rate || d.rate; u.pitch=s.pitch || d.pitch; u.volume=1;
    status('Speaking… / 正在说话');
    u.onend=()=>{clearHeartbeat();if(generation!==s.generation)return;if(resume&&s.active)listen();else status('Ready / 就绪');};
    u.onerror=()=>{clearHeartbeat();if(generation===s.generation)stop('Speech playback failed / 语音播放失败，请重新开始');};
    // Chrome pauses long utterances after ~15 s; a periodic resume keeps the answer going
    s.heartbeat=setInterval(()=>{if(synth.speaking && !synth.paused) synth.resume();}, 5000);
    synth.speak(u);
  }
  s.send=setTriggerValue;
  $('persona').value=s.persona; $('language').value=s.language;
  function sliders(){ $('rate').value=s.rate||defaults().rate; $('pitch').value=s.pitch||defaults().pitch; $('rateValue').textContent=Number($('rate').value).toFixed(2); $('pitchValue').textContent=Number($('pitch').value).toFixed(2); }
  sliders(); samples();
  $('persona').onchange=()=>{stop();s.persona=$('persona').value;s.voice='';s.rate=null;s.pitch=null;sliders();voices();};
  $('language').onchange=()=>{stop();s.language=$('language').value;s.voice='';voices();samples();};
  $('voice').onchange=()=>{stop();s.voice=$('voice').value;voices();};
  $('rate').oninput=()=>{s.rate=parseFloat($('rate').value)||null;sliders();};
  $('pitch').oninput=()=>{s.pitch=parseFloat($('pitch').value)||null;sliders();};
  $('sample').onchange=()=>{s.sample=Number($('sample').value);};
  $('preview').onclick=()=>{stop();speak(SAMPLES[s.language.startsWith('zh')?'zh':'en'][s.sample],false);};
  $('start').onclick=()=>{s.active=true;s.waiting=false;s.turn=data.turn;controls();speak(data.question,true);};
  $('stop').onclick=()=>stop();
  voices(); if(synth&&!s.voiceListener){s.voiceListener=voices;synth.addEventListener('voiceschanged',voices);}
  controls(); status(s.status);
  if(!Recognition)status('Speech recognition unavailable / 此浏览器不支持语音识别，请用 Chrome 或 Edge。');
  if(s.active && s.turn!==data.turn){s.turn=data.turn;s.waiting=false;speak(data.question,true);}
  return ()=>{stop(); clearHeartbeat(); if(synth&&s.voiceListener)synth.removeEventListener('voiceschanged',s.voiceListener);sessions.delete(key);};
}
