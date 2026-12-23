const $=id=>document.getElementById(id);
chrome.storage.local.get('token').then(d=>$('token').value=d.token||'');
$('save').onclick=async()=>{await chrome.storage.local.set({token:$('token').value.trim()});let d=await chrome.runtime.sendMessage({action:'check'});$('status').textContent=d.ok?'连接成功，模型'+(d.ready?'已安装':'未就绪'):d.error};
async function run(action){try{let [t]=await chrome.tabs.query({active:true,currentWindow:true});await chrome.scripting.executeScript({target:{tabId:t.id},files:['content.js']});let d=await chrome.tabs.sendMessage(t.id,{action});$('status').textContent=d.message}catch(e){$('status').textContent='无法访问当前页面：'+e.message}}
$('translate').onclick=()=>run('page');$('clear').onclick=()=>run('clear');$('open').onclick=()=>chrome.tabs.create({url:'http://127.0.0.1:8765/'});
