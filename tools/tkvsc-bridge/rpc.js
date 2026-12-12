const fs=require('fs');const s=JSON.parse(fs.readFileSync('bridge-session.json','utf8'));
const [,,method,paramsJson]=process.argv;
fetch(s.url,{method:'POST',headers:{'Content-Type':'application/json','Authorization':'Bearer '+s.token},body:JSON.stringify({id:1,method,params:JSON.parse(paramsJson||'{}')})}).then(r=>r.json()).then(j=>console.log(JSON.stringify(j,null,1).slice(0,8000))).catch(e=>console.log('ERR',e.message));
