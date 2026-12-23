if(!globalThis.__freeReadActive){
 globalThis.__freeReadActive=true;
 let run=0;
 function node(text,cls){let e=document.createElement('div');e.className=cls;e.textContent=text;e.style.cssText='display:block!important;white-space:pre-wrap!important;font:inherit!important;line-height:1.65!important;color:#155c51!important;background:#edf7f2!important;border-left:3px solid #126d62!important;padding:8px 12px!important;margin:5px 0 12px!important;overflow-wrap:anywhere!important;';return e}
 function clean(){run++;document.querySelectorAll('[data-freeread-owned]').forEach(x=>x.remove());document.querySelectorAll('[data-freeread-done]').forEach(x=>x.removeAttribute('data-freeread-done'))}
 async function page(){
  let current=++run;let root=document.querySelector('article')||document.querySelector('main')||document.body;
  let elements=[...root.querySelectorAll('h1,h2,h3,h4,p,li,blockquote')].filter(e=>!e.closest('nav,footer,header,aside,script,style,[data-freeread-owned]')&&!e.querySelector('p,li,blockquote,h1,h2,h3,h4')&&!e.hasAttribute('data-freeread-done')&&e.getClientRects().length&&/[a-zA-Z]{3}/.test(e.innerText)&&!/[\u4e00-\u9fff]{4,}/.test(e.innerText)).slice(0,250);
  let banner=node('FreeRead：正在翻译 '+elements.length+' 个段落。','freeread-status');banner.dataset.freereadOwned='1';root.prepend(banner);
  for(let i=0;i<elements.length;i++){if(current!==run)return;let e=elements[i];let original=e.innerText.trim();if(original.length>16000)continue;try{let d=await chrome.runtime.sendMessage({action:'translate',text:original});if(current!==run)return;if(!d.ok)throw Error(d.error);let t=node(d.translation+(d.warning?'\n⚠ '+d.warning:''),'freeread-translation');t.dataset.freereadOwned='1';e.after(t);e.dataset.freereadDone='1';banner.textContent='FreeRead：'+(i+1)+' / '+elements.length}catch(err){banner.textContent='FreeRead：'+err.message;return}}
  banner.textContent='FreeRead：翻译结束。可在插件中移除译文。';
 }
 chrome.runtime.onMessage.addListener((m,s,reply)=>{
 if(m.action==='clear'){clean();reply({message:'已移除译文'});}
 if(m.action==='page'){clean();page();reply({message:'已开始逐段翻译，请查看原网页。'});}
 if(m.action==='selection'){let old=document.querySelector('#freeread-selection');if(old)old.remove();let box=node('正在翻译选中文字…','freeread-translation');box.id='freeread-selection';box.dataset.freereadOwned='1';box.style.cssText+='position:fixed!important;z-index:2147483647!important;bottom:20px!important;right:20px!important;width:min(420px,90vw)!important;max-height:50vh!important;overflow:auto!important;box-shadow:0 5px 20px #0004!important;color:#155c51!important;';document.body.append(box);let close=document.createElement('button');close.textContent='关闭';close.onclick=()=>box.remove();box.append(close);chrome.runtime.sendMessage({action:'translate',text:m.text}).then(d=>{box.textContent=d.ok?d.translation:d.error;box.append(close)}).catch(e=>{box.textContent=e.message;box.append(close)});reply({message:'处理中'});}
 });
}
