(()=>{const cfg=window.POLYVOICE;if(!cfg)return;const $=s=>document.querySelector(s);const form=$('#language-form'),select=$('#language-select'),sourceSelect=$('#source-language-select'),replace=$('#replace-audio'),status=$('#call-status'),feed=$('#transcript-list');let socket=null,zg=null,localStream=null,localStreamId=null,recognition=null,recognitionEnabled=false,recognitionRestartTimer=null,joined=false;
function say(t){status.textContent=t}
function connectSocket(){const scheme=location.protocol==='https:'?'wss':'ws';socket=new WebSocket(`${scheme}://${location.host}/ws/meeting/${cfg.roomId}/`);socket.onmessage=e=>{const msg=JSON.parse(e.data);if(msg.type==='translation_event')renderCaption(msg.payload)};socket.onopen=()=>say('Room signaling connected. Speech translation is ready.');socket.onerror=()=>say('Room signaling unavailable. Refresh after starting the ASGI server.')}
function renderCaption(p){
  if(p.target_language!==select.value)return;
  const text=p.translated_text||p.text||'';
  if(!text)return;
  const div=document.createElement('div');div.className='caption-item';
  const lang=({en:'English',hi:'Hindi',bho:'Bhojpuri'})[p.target_language]||p.target_language||'Translation';
  div.innerHTML=`<small>${lang} · ${p.demo?'DEMO':'LIVE'}</small><p></p>`;
  div.querySelector('p').textContent=text;
  feed.prepend(div);while(feed.children.length>5)feed.lastChild.remove();
  if(p.error)say(p.error);
  if(replace.checked&&'speechSynthesis'in window&&text){
    speechSynthesis.cancel();const utter=new SpeechSynthesisUtterance(text);
    utter.lang=({en:'en-US',hi:'hi-IN',bho:'hi-IN'})[p.target_language]||'en-US';
    speechSynthesis.speak(utter);
  }
}
function attachVideo(container,stream,muted=false){const video=document.createElement('video');video.className='stream-video';video.autoplay=true;video.playsInline=true;video.muted=muted;video.srcObject=stream;container.appendChild(video);return video}
function startSpeechRecognition(){
  const SpeechRecognition=window.SpeechRecognition||window.webkitSpeechRecognition;
  if(!SpeechRecognition){say('Live speech recognition is not supported in this browser. Chrome or Edge is recommended.');return}
  recognitionEnabled=true;
  recognition=new SpeechRecognition();recognition.continuous=true;recognition.interimResults=false;
  recognition.lang=({en:'en-US',hi:'hi-IN',bho:'hi-IN'})[sourceSelect.value]||'hi-IN';
  recognition.onresult=e=>{
    for(let i=e.resultIndex;i<e.results.length;i++){
      if(e.results[i].isFinal){
        const text=e.results[i][0].transcript.trim();
        if(text&&socket?.readyState===1)socket.send(JSON.stringify({type:'speech_transcript',text,source_language:sourceSelect.value}));
      }
    }
  };
  recognition.onerror=e=>{
    if(e.error==='aborted'){
      say('Speech recognition stopped. Check microphone permission or press the microphone button, then join again.');
      recognitionEnabled=false;
    }else if(e.error==='not-allowed'){
      recognitionEnabled=false;
      say('Microphone permission denied. Allow microphone access for this site and rejoin.');
    }else if(e.error==='no-speech'){
      say('No speech detected. Keep speaking or retry the microphone.');
    }else if(e.error==='network'){
      say('Speech recognition network error. Check your internet connection.');
    }else{
      say('Speech recognition: '+e.error);
    }
  };
  recognition.onend=()=>{
    if(joined&&recognitionEnabled){
      clearTimeout(recognitionRestartTimer);
      recognitionRestartTimer=setTimeout(()=>{
        if(joined&&recognitionEnabled){
          try{recognition.start()}catch(e){}
        }
      },500);
    }
  };
  try{recognition.start();say('Connected to ZEGO room. Live speech recognition started.')}catch(e){recognitionEnabled=false;say('Could not start speech recognition: '+e.message)}
}
form.addEventListener('change',async()=>{document.querySelectorAll('.remote-tile video').forEach(video=>{video.muted=replace.checked});const data=new FormData(form);try{const r=await fetch(form.dataset.url,{method:'POST',body:data,headers:{'X-Requested-With':'XMLHttpRequest'}});const j=await r.json();if(j.ok){$('#audio-state').querySelector('b').textContent=j.replace_original_audio?'Translated voice enabled':'Original audio mode';say('Listening preference saved: '+select.options[select.selectedIndex].text)}}catch(e){say('Could not save language preference.')}});
sourceSelect.addEventListener('change',()=>{if(recognition){recognitionEnabled=false;recognition.stop();clearTimeout(recognitionRestartTimer);setTimeout(()=>{if(joined)startSpeechRecognition()},300)}});
$('#demo-btn').addEventListener('click',()=>{
  const target=select.value;
  const samples={hi:'आज हम इस नए प्रोजेक्ट पर चर्चा करेंगे।',en:'Today we will discuss this new project.',bho:'रउआ सभे के स्वागत बा।'};
  const translated={en:'Welcome everyone. Today we will discuss this new project.',hi:'नमस्कार! आज हम इस नए प्रोजेक्ट पर चर्चा करेंगे।',bho:'रउआ सभे के स्वागत बा।'};
  if(socket?.readyState===1)socket.send(JSON.stringify({type:'demo_transcript',text:samples[sourceSelect.value],source_language:sourceSelect.value,target_language:target,translated_text:sourceSelect.value===target?samples[sourceSelect.value]:translated[target]}));
  else renderCaption({demo:true,target_language:target,translated_text:translated[target]})
});
$('#join-btn').addEventListener('click',async()=>{if(!cfg.appId){say('ZEGO is not configured yet. Add ZEGO_APP_ID and ZEGO_SERVER in .env, then configure production token generation.');return}try{const r=await fetch(cfg.tokenUrl);const data=await r.json();if(!data.ok){say(data.error||'Could not get ZEGO token.');return}say('ZEGO token received. Loading Web SDK…');const mod=await import('https://cdn.jsdelivr.net/npm/zego-express-engine-webrtc/+esm');const Engine=mod.ZegoExpressEngine||mod.default?.ZegoExpressEngine;if(!Engine)throw new Error('Could not load ZEGO Express Web SDK export.');zg=new Engine(data.app_id,data.server||'');zg.on('roomStreamUpdate',async(room,updateType,streams)=>{if(updateType==='ADD')for(const stream of streams){const remote=await zg.startPlayingStream(stream.streamID);const node=document.createElement('div');node.className='remote-tile';node.id='remote-'+stream.streamID;$('#remote-videos').appendChild(node);attachVideo(node,remote,replace.checked)}else for(const stream of streams){zg.stopPlayingStream(stream.streamID);document.getElementById('remote-'+stream.streamID)?.remove()}});await zg.loginRoom(data.room_id,data.token,{userID:data.user_id,userName:cfg.username},{userUpdate:true});localStream=await zg.createStream({camera:{video:true,audio:true}});const localPreview=$('#local-video'),localLabel=localPreview.querySelector('span');localPreview.replaceChildren(attachVideo(localPreview,localStream,true),localLabel);localStreamId=data.user_id+'_stream';await zg.startPublishingStream(localStreamId,localStream);joined=true;startSpeechRecognition();$('#join-btn').textContent='Connected'}catch(e){say('ZEGO connection error: '+e.message)}});
$('#leave-btn').addEventListener('click',async()=>{joined=false;recognitionEnabled=false;clearTimeout(recognitionRestartTimer);if(recognition)recognition.stop();try{if(zg&&localStreamId){zg.stopPublishingStream(localStreamId);zg.destroyStream(localStream);await zg.logoutRoom(cfg.roomId);zg.destroyEngine()}}catch(e){}$('#local-video').innerHTML='<div class="local-avatar">'+cfg.username[0].toUpperCase()+'</div><span>You · '+cfg.username+'</span>';say('You left the meeting.')});
$('#mic-btn').addEventListener('click',()=>{if(localStream){const a=localStream.getAudioTracks?.()||[];a.forEach(t=>t.enabled=!t.enabled);if(recognition)try{if(a[0]?.enabled){recognitionEnabled=true;recognition.start()}else{recognitionEnabled=false;recognition.stop()}}catch(e){}say(a[0]?.enabled?'Microphone on':'Microphone muted')}});
$('#camera-btn').addEventListener('click',()=>{if(localStream){const v=localStream.getVideoTracks?.()||[];v.forEach(t=>t.enabled=!t.enabled);say(v[0]?.enabled?'Camera on':'Camera off')}});
connectSocket()})();