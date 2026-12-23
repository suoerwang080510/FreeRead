async function local(path,body){
 const {token}=await chrome.storage.local.get('token');if(!token)throw Error('先在插件中保存连接码');
 const headers={'X-FreeRead-Token':token};let opt={headers};if(body){headers['Content-Type']='application/json';opt={method:'POST',headers,body:JSON.stringify(body)}}
 const r=await fetch('http://127.0.0.1:8765/api/'+path,opt);let d=await r.json();if(!r.ok)throw Error(d.detail||'本地服务错误');return d;
}
chrome.runtime.onMessage.addListener((m,s,reply)=>{
 if(!['check','translate'].includes(m.action))return;
 (async()=>{try{let d=m.action==='check'?await local('engine'):await local('translate',{text:m.text,academic:true});reply({ok:true,...d})}catch(e){reply({ok:false,error:e.message})}})();return true;
});
chrome.runtime.onInstalled.addListener(()=>{chrome.contextMenus.removeAll(()=>chrome.contextMenus.create({id:'freeread-selection',title:'FreeRead 翻译选中文字',contexts:['selection']}))});
chrome.contextMenus.onClicked.addListener(async(info,tab)=>{if(info.menuItemId!=='freeread-selection'||!tab?.id)return;try{await chrome.scripting.executeScript({target:{tabId:tab.id},files:['content.js']});await chrome.tabs.sendMessage(tab.id,{action:'selection',text:info.selectionText})}catch(e){console.error(e)}});
