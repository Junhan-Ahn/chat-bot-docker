'use strict';
const $=id=>document.getElementById(id);
const STORE='seoul-energy-chatbot-v1';
let chats=[];let activeId=null;let busy=false;
const makeId=()=>String(Date.now())+'-'+Math.random().toString(36).slice(2,8);
function load(){try{const d=JSON.parse(localStorage.getItem(STORE)||'{}');if(Array.isArray(d.chats)){chats=d.chats.filter(c=>c&&Array.isArray(c.messages));activeId=d.activeId;}}catch{}if(!chats.some(c=>c.id===activeId))activeId=chats[0]?.id||null;render();}
function save(){try{localStorage.setItem(STORE,JSON.stringify({chats,activeId}));}catch(e){console.warn('대화 저장 실패',e);}}
function current(){return chats.find(c=>c.id===activeId);}
function newChat(){if(busy)return;activeId=null;render();closeMenu();$('question').focus();}
function ensureChat(){let c=current();if(!c){c={id:makeId(),title:'새 대화',messages:[]};chats.unshift(c);activeId=c.id;}return c;}
function closeMenu(){$('sidebar').classList.remove('open');$('overlay').classList.remove('show');}
function renderHistory(){const nav=$('history');nav.replaceChildren();for(const c of chats){const b=document.createElement('button');b.textContent=c.title||'새 대화';b.title=c.title||'새 대화';b.className=c.id===activeId?'active':'';b.addEventListener('click',()=>{if(busy)return;activeId=c.id;save();render();closeMenu();});nav.appendChild(b);}}
function sourceLink(source) {
  if (!source.document) return document.createElement('span');

  const params = new URLSearchParams({ source: source.document });
  if (source.article) params.set('article', source.article);

  const link = document.createElement('a');
  link.href = 'document.html?' + params;
  link.target = '_blank';
  link.rel = 'noopener';
  link.addEventListener('click', event => {
    if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;

    const viewer = window.open('', '_blank', 'popup,width=1000,height=800');
    if (!viewer) return;

    event.preventDefault();
    viewer.opener = null;
    viewer.location.replace(link.href);
  });
  return link;
}

function renderMessages(){const c=current();$('welcome').hidden=!!(c&&c.messages.length);const root=$('messages');root.replaceChildren();if(!c)return;for(const msg of c.messages){const el=document.createElement('div');el.className='message '+msg.role;if(msg.role==='assistant'){const head=document.createElement('div');head.className='assistant-head';const logo=document.createElement('img');logo.src='assets/seoul-energy-logo.png';logo.alt='';const label=document.createElement('span');label.textContent='Seoul Energy AI';head.append(logo,label);el.append(head);}const bubble=document.createElement('div');bubble.className='bubble';bubble.textContent=msg.text;el.append(bubble);if(msg.role==='assistant'&&Array.isArray(msg.sources)&&msg.sources.length){const sources=document.createElement('div');sources.className='sources';for(const src of msg.sources){const chip=sourceLink(src);chip.className='source';chip.textContent='📄 '+(src.document||'문서')+(src.article?' · '+src.article:'');chip.title='AI 답변에 제공된 검색 자료 (검증된 인용은 아님)';sources.append(chip);}el.append(sources);}root.append(el);}requestAnimationFrame(()=>$('chatScroll').scrollTop=$('chatScroll').scrollHeight);}
function render(){renderHistory();renderMessages();}
function autosize(){const t=$('question');t.style.height='auto';t.style.height=Math.min(t.scrollHeight,180)+'px';}
async function health(){try{const r=await fetch('/api/health');if(!r.ok)throw Error();const d=await r.json();const ok=d.model_loaded===true;$('statusDot').classList.toggle('ok',ok);$('statusText').textContent=ok?'AI 서버 연결됨':'모델 로딩 중';}catch{$('statusDot').classList.remove('ok');$('statusText').textContent='AI 서버 연결 안 됨';}}
async function send(question, localAnswer){question=question.trim();if(!question||busy)return;const c=ensureChat();if(!c.messages.length)c.title=question.length>25?question.slice(0,25)+'…':question;c.messages.push({role:'user',text:question});
  if (localAnswer) {
    c.messages.push({role:'assistant',text:localAnswer,sources:[]});
    save();
    render();
    return;
  }
  busy=true;$('sendBtn').disabled=true;$('question').value='';autosize();save();render();const placeholder={role:'assistant',text:'답변을 생성하고 있습니다…',sources:[]};c.messages.push(placeholder);renderMessages();try{const resp=await fetch('/api/chat',{method:'POST',headers:{'Content-Type':'application/json; charset=utf-8'},body:JSON.stringify({question})});const data=await resp.json();if(!resp.ok)throw Error(data.detail||'서버 오류 '+resp.status);placeholder.text=data.answer||'답변이 없습니다.';placeholder.sources=Array.isArray(data.sources)?data.sources:[];}catch(e){placeholder.text='AI 서버에 연결할 수 없습니다. 8000 포트의 FastAPI 실행 여부를 확인하세요.\n\n'+e.message;}finally{busy=false;$('sendBtn').disabled=false;save();render();$('question').focus();}}
$('newChat').addEventListener('click',newChat);
$('clearChat').addEventListener('click',()=>{if(busy)return;const c=current();if(!c)return;if(!confirm('현재 대화를 삭제할까요?'))return;chats=chats.filter(x=>x.id!==c.id);activeId=null;save();render();});
$('chatForm').addEventListener('submit',e=>{e.preventDefault();send($('question').value);});
$('question').addEventListener('keydown',e=>{if(e.key==='Enter'&&!e.shiftKey&&!e.isComposing){e.preventDefault();send(e.currentTarget.value);}});
$('question').addEventListener('input',autosize);
document.querySelectorAll('.suggestion').forEach(b=>b.addEventListener('click',()=>send(b.dataset.question,b.dataset.localAnswer)));
$('menuBtn').addEventListener('click',()=>{$('sidebar').classList.add('open');$('overlay').classList.add('show');});
$('overlay').addEventListener('click',closeMenu);
load();health();
