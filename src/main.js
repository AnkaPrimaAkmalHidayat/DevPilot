'use strict';
const $=id=>document.getElementById(id);
const key=document.querySelector('meta[name=key]').content;
const icons={
grid:'M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z',
plug:'M9 3v5m6-5v5M5 8h14m-12 0v4a5 5 0 0 0 10 0V8m-5 9v4',
terminal:'M3 4h18v16H3zM7 9l3 3-3 3m6 0h4',
plus:'M12 5v14M5 12h14',help:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M9 9a3 3 0 1 1 4 3c-1 .4-1 1-1 2m0 3v.1',
power:'M12 2v10M6 5a9 9 0 1 0 12 0',
menu:'M3 5h18M3 12h18M3 19h18',
sun:'M16 12a4 4 0 1 1-8 0 4 4 0 0 1 8 0M12 2v2M12 20v2M2 12h2m16 0h2M5 5l1.5 1.5M17.5 17.5 19 19M5 19l1.5-1.5M17.5 6.5 19 5',
search:'M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0M15 15l6 6',
computer:'M3 4h18v13H3zM8 21h8m-4-4v4',
git:'M6 3v12m3 3a3 3 0 1 1-6 0 3 3 0 0 1 6 0M21 6a3 3 0 1 1-6 0 3 3 0 1 1 6 0M18 9q0 9-9 9',
pin:'M8 3h8m-7 0v7l-4 4v1h14v-1l-4-4V3m-3 12v6',
play:'M6 4l13 8-13 8z',stop:'M6 6h12v12H6z',external:'M13 4h7v7m0-7L10 14M8 5H4v15h15v-4',
settings:'M3 6h6m4 0h8M3 18h10m4 0h4M13 6a2 2 0 1 1-4 0 2 2 0 1 1 4 0M17 18a2 2 0 1 1-4 0 2 2 0 1 1 4 0',
close:'M5 5l14 14M19 5 5 19',folder:'M3 6h7l2 2h9v12H3z',
copy:'M8 8h12v13H8zM4 16V3h11',clear:'M4 6h16M9 6V3h6v3M6 6l1 15h10l1-15M10 10v7m4-7v7',
code:'M8 7l-5 5 5 5M16 7l5 5-5 5m-2-14-4 18',
flask:'M9 3h6m-5 0v7L4 20q0 1 1 1h14q1 0 1-1l-6-10V3M8 14h8',
refresh:'M20 11a8 8 0 1 0-2 7m2-13v6h-6',
cpu:'M6 6h12v12H6zM10 10h4v4h-4zM3 9h3M3 15h3M18 9h3M18 15h3M9 3v3m6-3v3M9 18v3m6-3v3',
ram:'M3 6h18v11H3zM7 10v3m5-3v3m5-3v3M6 17v2m12-2v2'
};
const icon=(n,z=18)=>`<svg aria-hidden="true" width="${z}" height="${z}" viewBox="0 0 24 24" stroke="currentColor" stroke-width="1.7" stroke-linejoin="round" stroke-linecap="round" fill="${['play','stop'].includes(n)?'currentColor':'none'}"><path d="${icons[n]}"/></svg>`;
document.querySelectorAll('[data-ic]').forEach(i=>i.innerHTML=icon(i.dataset.ic));
const esc=v=>String(v??'').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');
let page='projects',current=localStorage.getItem('selected'),filter='all',items=[],logs=[],results=[],toastTimer,shut=false,pending=false,last='';
let tags={busy:'Port terpakai',running:'Berjalan',starting:'Memulai',stopped:'Berhenti',failed:'Gagal',stopping:'Menghentikan'};
const active=p=>Boolean(p.pid);
const busy=p=>p.state==='busy';
const tag=p=>`<span class="tag ${p.state}"><span class="dot"></span>${tags[p.state]}</span>`;
const names={projects:'Proyek',logs:'Log aktivitas',ports:'Port lokal'};
const btn=(a,ic,title,id='',cls='')=>`<button class="icon ${cls}" aria-label="${title}" title="${title}" data-act="${a}" data-id="${id}">${icon(ic,17)}</button>`;
const label=(a,title,ic='',id='',cls='')=>`<button class="${cls}" data-act="${a}" data-id="${id}">${ic?icon(ic,16):''}${title}</button>`;
const logo=p=>`<span class="logo" style="color:${({'Flask':'var(--cyan)',Vite:'#b28dfa','Node.js':'var(--green)',React:'var(--cyan)',Laravel:'#ff8465',Django:'var(--green)',HTML:'#ff915a'})[p.kind]||'var(--fg)'}">${p.kind==='Flask'?icon('flask',23):p.kind==='HTML'?icon('code'):esc(p.kind.slice(0,2))}</span>`;
const pop=$('modal');
function toast(t){$('snack').hidden=false;$('snack').textContent=t;clearTimeout(toastTimer);toastTimer=setTimeout(()=>$('snack').hidden=true,3800)}
async function api(action,params={}){
 const res=await fetch('/api',{method:'POST',headers:{'Content-Type':'application/json','X-DevPilot':key},body:JSON.stringify({action,...params})});
 const d=await res.json();if(d.error)throw Error(d.error);return d
}
function theme(t){document.documentElement.classList.toggle('light',t==='light');localStorage.setItem('theme',t)}
theme(localStorage.getItem('theme')||'dark');
function set(id,s){let el=$(id);if(el.dataset.src!==s){el.innerHTML=s;el.dataset.src=s}}
function metric(arr,idx,ic,t,color){
 if(!arr.length)return '';
 const v=arr.at(-1)[idx];
 const pts=arr.map((a,i)=>`${(i+48-arr.length)*150/47},${31-a[idx]*.29}`).join(' ');
 return `<div class="metric"><div class="between"><span class="line">${icon(ic,15)}${t}</span><b>${v.toFixed(0)}%</b></div><svg class="chart" viewBox="0 0 150 34" preserveAspectRatio="none" style="color:var(--${color})"><path d="M0 10h150M0 22h150M0 33h150" stroke="var(--line)"/><polygon points="${(48-arr.length)*150/47},34 ${pts} 150,34" fill="currentColor" opacity=".08"/><polyline points="${pts}" fill="none" stroke="currentColor" stroke-width="1.8"/></svg></div>`
}
const time=n=>[Math.floor(n/3600),Math.floor(n%3600/60),n%60].map(x=>String(x).padStart(2,'0')).join(':');
function link(p,full=false){
 return `<a class="${full?'':'blank'}" href="http://127.0.0.1:${p.liveport}/" title="Buka port ${p.liveport} di tab baru" aria-label="Buka port ${p.liveport} di tab baru" target="_blank" rel="noopener noreferrer">${icon('external',16)}${full?'Buka':''}</a>`
}
function controls(p){
 return `${p.ready||busy(p)?link(p,true):''}${label('editor','VS Code','code',p.id)}${p.pid?label('stop','Hentikan','stop',p.id,'off'):busy(p)?label('config','Ubah port','settings',p.id,'accent'):label('start','Jalankan','play',p.id,'accent')}`
}
function row(p){
 return `<div class="prow ${p.id===current?'sel':''}" data-act="select" data-id="${p.id}">
 <div class="rowtitle">${logo(p)}<div class="clip"><button class="clip" data-act="select" data-id="${p.id}">${esc(p.name)}</button><div class="sub clip" title="${esc(p.path)}">${esc(p.kind)} <span class="separator"> · </span> ${esc(p.path.split(/[\\/]/).slice(-2).join('/'))}</div></div></div>
 <div class="branch line mono clip">${p.git?icon('git',15)+`<span class="clip">${esc(p.git.branch)}${p.git.count?' *':''}</span>`:'—'}</div>
 <span class="port">:${p.liveport}</span>${tag(p)}
 <div class="end">${p.pid?btn('stop','stop','Hentikan',p.id,'off'):busy(p)?link(p):btn('start','play','Jalankan',p.id,'on')}${btn('config','settings','Pengaturan proyek',p.id)}</div></div>`
}
const empty=(title,sub,act='')=>`<div class="empty">${icon('folder',32)}<h2>${title}</h2><p>${sub}</p>${act}</div>`;
function consoleText(p){
 const seq=logs.map(([,t,l])=>`<div class="logrow"><time>${t}</time><span class="${l.startsWith('$ ')?'on':/error|failed|traceback/i.test(l)?'off':''}">${esc(l)}</span></div>`).join('');
 return seq||`<div class="logrow"><span class="on">›</span><span>${esc(p.cmd)}</span></div><div class="logrow"><span class="muted">·</span><span>${busy(p)?'Tidak ada log dari proses eksternal.':p.pid?'Menunggu keluaran proses…':'Log akan muncul saat proyek dijalankan.'}</span></div>`;
}
function terminal(p){
 return `<div class="tabbar">${icon('terminal',17)} Terminal <span class="sub">/ ${esc(p.name)}</span><div class="end">${btn('copy','copy','Salin log',p.id)}${btn('clear','clear','Bersihkan log',p.id)}</div></div><div class="console terminal" id="console">${consoleText(p)}</div>`
}
function detail(p){
 const notices=[...p.warnings];
 if(busy(p))notices.unshift(`Port ${p.port} sedang dipakai di luar DevPilot. Buka alamatnya atau pilih port lain untuk menjalankan proyek.`);
 if(p.state==='starting'&&p.uptime>15)notices.unshift('Proses aktif, tetapi port belum merespons. Cocokkan port dengan alamat di log.');
 const commandShort=p.cmd.replace(/ --no-reload --no-debugger --host=127.0.0.1/g,'');
 return `<div class="card"><div class="detailtop between">
 <div class="line"><h2 class="clip">${esc(p.name)}</h2>${btn('pin','pin',p.pin?'Lepas sematan':'Sematkan proyek',p.id,p.pin?'on':'')}${btn('config','settings','Pengaturan proyek',p.id)}</div>
 <div class="actions">${controls(p)}</div></div>
 ${p.error?`<div class="warning failed">${esc(p.error)}</div>`:''}
 ${notices.map(t=>`<div class="warning">${esc(t)}</div>`).join('')}
 <div class="info">
 <div><small>Framework</small><span class="mono">${esc(p.kind)}</span></div>
 <div><small>Perintah</small><span class="mono clip" title="${esc(p.cmd)}">${esc(commandShort)}</span></div>
 <div><small>Waktu aktif</small><span id="uptime" class="mono">${p.pid?time(p.uptime):'—'}</span></div>
 <div><small>RAM proyek</small><span class="mono" id="memory">${p.memory?p.memory+' MB':'—'}</span></div>
 </div>${terminal(p)}</div>`
}
function render(force=false){
 const sorted=[...items].sort((a,b)=>(b.pin||0)-(a.pin||0));
 const pins=sorted.filter(p=>p.pin);
 set('pinned',pins.map(p=>`<button class="nav" data-act="select" data-id="${p.id}">${logo(p)}<span class="clip">${esc(p.name)}</span></button>`).join('')||'<p>Klik ikon pin di samping nama proyek.</p>');
 $('count').textContent=items.length;
 $('crumb').textContent=names[page];
 $('heading').textContent=page==='projects'?'Proyek lokal':names[page];
 const live=items.filter(active).length,conflicts=items.filter(busy).length;
 $('desc').textContent=page==='projects'?`${items.length} proyek terhubung  ·  ${live} proses aktif${conflicts?'  ·  '+conflicts+' port terpakai':''}`:page==='logs'?'Keluaran proses yang dijalankan melalui DevPilot.':'Status port dari proyek yang kamu tambahkan.';
 document.querySelectorAll('.nav[data-page]').forEach(b=>b.classList.toggle('active',b.dataset.page===page));
 $('projectpage').hidden=page!=='projects';$('other').hidden=page==='projects';
 const p=items.find(q=>q.id===current);
 if(page==='projects'){
  const query=$('search').value.toLowerCase().trim();
  const visible=sorted.filter(q=>(filter==='all'||(filter==='live'?active(q):!active(q)))&&[q.name,q.path,q.kind,q.port].join(' ').toLowerCase().includes(query));
  set('filters',[['all','Semua',items.length],['live','Aktif',live],['idle','Nonaktif',items.length-live]].map(([k,t,n])=>`<button data-filter="${k}" class="${filter===k?'selected':''}">${t}<small>${n}</small></button>`).join(''));
  set('list',visible.length?`<div class="prow thead"><span>Nama proyek</span><span>Cabang Git</span><span>Port</span><span>Status</span><span class="end">Aksi</span></div>`+visible.map(row).join(''):items.length?empty('Proyek tidak ditemukan','Coba kata kunci atau filter lain.',label('reset','Hapus filter')):empty('Tambahkan proyek pertama','Pilih folder lokal. DevPilot akan mengenali framework dan perintah jalankannya.',label('add','Pilih folder','folder')));
  $('detail').hidden=!p||!visible.includes(p);
 }else{
  const options=sorted.map(q=>`<button class="${q.id===current?'selected':''}" data-act="showlog" data-id="${q.id}">${esc(q.name)}</button>`).join('');
  set('other',!items.length?`<div class="flow card">${empty('Belum ada proyek','Tambahkan folder proyek dahulu.')}</div>`:page==='ports'?`<div class="flow"><div class="card">${sorted.map(q=>`<div class="between portrow"><div class="rowtitle">${logo(q)}<div><h3>${esc(q.name)}</h3><p class="mono">127.0.0.1:${q.liveport}${q.pid?' · PID '+q.pid:''}</p></div></div>${tag(q)}<div class="actions">${q.ready||busy(q)?link(q,true):''}${label('config','Pengaturan','settings',q.id)}</div></div>`).join('')}</div><p>DevPilot tidak menghentikan proses yang berjalan di luar aplikasi ini.</p></div>`:`<div class="flow"><div class="seg" style="overflow:auto;margin-bottom:14px">${options}</div><div class="card" id="logsbox"></div></div>`);
 }
 let sig=JSON.stringify([page,p?.id,p?.name,p?.pin,p?.state,p?.error,p?.cmd,p?.pid,p?.uptime>15,p?.warnings]);
 const holder=page==='projects'?$('detail'):$('logsbox');
 if(p&&holder){
  if(force||sig!==last||!holder.querySelector('.console'))holder.innerHTML=page==='projects'?detail(p):terminal(p);
  if(page==='projects'){$('uptime').textContent=p.pid?time(p.uptime):'—';$('memory').textContent=p.memory?p.memory+' MB':'—'}
  const box=holder.querySelector('.console');
  if(box.dataset.seq!==String(p.seq)){
   const follow=box.scrollHeight-box.clientHeight-box.scrollTop<40||!box.dataset.seq;
   box.innerHTML=consoleText(p);box.dataset.seq=p.seq;if(follow)box.scrollTop=box.scrollHeight;
  }
 }
 last=sig;
}
let requestNo=0;
async function refresh(force=false){
 if(shut)return;
 let version=++requestNo;
 try{
  const d=await api('state',{id:current});
  if(version!==requestNo)return;
  items=d.items;logs=d.logs;
  if(!items.some(q=>q.id===current)&&items.length){current=items[0].id;localStorage.setItem('selected',current);return refresh(true)}
  $('offline').hidden=true;$('online').className='on';$('online').textContent='Terhubung';
  $('stats').innerHTML=metric(d.stats,0,'cpu','CPU','green')+metric(d.stats,1,'ram','RAM','cyan');
  render(force);
 }catch(err){
  if(version!==requestNo)return;
  $('online').textContent='Terputus';$('online').className='';
  $('offline').hidden=false;$('offline').textContent='Koneksi terputus. Jalankan DevPilot.exe dan muat ulang halaman ini.';
  console.error(err);
 }
}
function dialog(title,html){
 pop.innerHTML=`<div class="between"><h2>${esc(title)}</h2>${btn('close','close','Tutup')}</div>${html}<div id="err" class="warning" role="alert" hidden></div>`;
 if(!pop.open)pop.showModal();
}
function addDialog(){
 dialog('Tambah proyek',`<p>Pilih satu folder proyek atau folder yang berisi beberapa proyek. Pemindaian tidak menjalankan kode.</p>
 <label class="field" for="path">Lokasi folder</label><div class="line"><input id="path" autocomplete="off" placeholder="C:\\Projects">${label('browse','Pilih','folder')}</div>
 <div id="results"></div><div class="actions">${label('close','Batal')}${label('scan','Pindai folder','search','','accent')}</div>`);
 $('path').focus();$('path').addEventListener('input',()=>{$('results').innerHTML='';$('results').nextElementSibling.innerHTML=label('close','Batal')+label('scan','Pindai folder','search','','accent')});
 $('path').onkeydown=e=>{if(e.key==='Enter'){e.preventDefault();pop.querySelector('[data-act="scan"]')?.click()}};
}
function settings(p){
 dialog('Pengaturan proyek',`<p class="break">${esc(p.path)}</p>
 <label class="field" for="pname">Nama proyek</label><input type="text" id="pname" maxlength="72" value="${esc(p.name)}">
 <label class="field" for="pport">Port lokal</label><div class="line"><input type="number" id="pport" min="1" max="65535" value="${p.port}">${label('suggest','Cari port kosong','refresh',p.id)}</div>
 <label class="field">Perintah saat ini</label><div class="confirm">${esc(p.cmd)}</div><p class="sub">${p.git?esc(p.git.branch)+' · '+p.git.count+' perubahan':'Tidak ada informasi Git'}</p>
 ${p.pid?'<p class="warning">Hentikan proses sebelum mengubah pengaturan.</p>':''}
 <div class="actions">${label('forget','Lepas proyek','',p.id,'blank danger')}${label('save','Simpan','',p.id,'accent')}</div>`);
 if(p.pid)pop.querySelectorAll('input,[data-act=save],[data-act=forget],[data-act=suggest]').forEach(x=>x.disabled=true);
}
async function scanFolder(){
 results=(await api('scan',{path:$('path').value})).found;
 let n=0;
 $('results').innerHTML=results.map((r,i)=>{
  let known=items.some(p=>p.path.toLowerCase()===r.path.toLowerCase());if(!known)n++;
  return `<label class="found"><input type="checkbox" value="${i}" ${known?'disabled':'checked'}>${logo(r)}<div class="clip"><strong>${esc(r.name)}</strong> <span class="sub">${known?'Sudah ditambahkan':esc(r.kind)+' · '+r.port}</span><div class="clip sub" title="${esc(r.path)}">${esc(r.path)}</div></div></label>`
 }).join('')||'<p class="warning">Tidak ditemukan proyek yang didukung. Pilih folder lain atau periksa panduan.</p>';
 $('results').nextElementSibling.innerHTML=label('close','Batal')+(n?label('import','Tambahkan','plus','','accent'):label('scan','Pindai lagi','search','','accent'));
}
async function action(a,id,b){
 const p=items.find(q=>q.id===id);
 if(a==='menu')return $('side').classList.toggle('shown');
 $('side').classList.remove('shown');
 if(a==='theme')return theme(document.documentElement.classList.contains('light')?'dark':'light');
 if(a==='reset'){$('search').value='';filter='all';return render()}
 if(a==='close')return pop.close();
 if(a==='help')return dialog('Panduan DevPilot',`<p>1. Pilih <b>Tambah proyek</b> dan pindai folder yang kamu percaya. Pilih proyek yang ingin dikelola.</p><p>2. Pastikan dependensi proyek terpasang. Pilih <b>Jalankan</b>, periksa perintah, lalu buka alamat lokal ketika server siap.</p><p>3. Gunakan <b>Hentikan</b> untuk mematikan proses. Menutup tab tidak menghentikan server. Gunakan <b>Keluar DevPilot</b> untuk mengakhiri semuanya.</p><div class="notice">Mendukung Python, Flask, Django, FastAPI, Laravel, HTML, serta proyek Node.js dengan skrip dev, start, serve, atau preview. Tekan / untuk mencari.</div>`);
 if(a==='quit')return dialog('Keluar dari DevPilot?',`<p>${items.filter(active).length} proses yang dijalankan DevPilot akan dihentikan. Daftar proyek tetap disimpan.</p><div class="actions">${label('close','Batal')}${label('exit','Keluar','power','','accent')}</div>`);
 if(a==='exit'){await api('quit');shut=true;pop.close();document.body.innerHTML=`<div class="empty"><h2>DevPilot ditutup</h2><p>Buka kembali DevPilot.exe untuk memulai sesi baru.</p></div>`;return}
 if(a==='add')return addDialog();
 if(a==='browse'){let x=await api('browse');if(x.path&&$('path')){$('path').value=x.path;return scanFolder()}return}
 if(a==='scan')return scanFolder();
 if(a==='import'){
  let paths=[...pop.querySelectorAll('input[type=checkbox]:checked')].map(x=>results[Number(x.value)].path);
  if(!paths.length)throw Error('Pilih proyek yang ingin ditambahkan.');
  let d=await api('add',{paths});current=d.added[0]||current;filter='all';page='projects';$('search').value='';pop.close();toast(d.added.length+' proyek ditambahkan.');
 }
 if(a==='config')return settings(p);
 if(a==='suggest'){$('pport').value=(await api('suggest',{id})).port;return}
 if(a==='save'){await api('settings',{id,name:$('pname').value,port:Number($('pport').value)});pop.close();toast('Pengaturan disimpan.')}
 if(a==='forget')return dialog('Lepas proyek?',`<p>${esc(p.name)} akan dihapus dari daftar DevPilot. Semua berkas di komputer tetap ada.</p><div class="actions">${label('close','Batal')}${label('remove','Lepas proyek','',id,'danger')}</div>`);
 if(a==='start')return dialog('Jalankan '+p.name+'?',`<p class="break">${esc(p.path)}</p><div class="confirm">${esc(p.cmd)}</div><p>Hanya jalankan proyek dari sumber yang kamu percaya. Skrip proyek berjalan dengan hak akses akun Windows kamu.</p><div class="actions">${label('close','Batal')}${label('run','Jalankan','play',id,'accent')}</div>`);
 if(a==='run'){await api('start',{id});pop.close();current=id;filter='all';toast(p.name+' dimulai.')}
 if(a==='copy'){if(!logs.length)throw Error('Belum ada log.');await navigator.clipboard.writeText(logs.map(l=>l[1]+'  '+l[2]).join('\n'));return toast('Log disalin.')}
 if(a==='select'||a==='showlog'){current=id;page=a==='select'?'projects':'logs';if(a==='select'){filter='all';$('search').value=''}}
 if(['pin','stop','open','remove','clear'].includes(a)){await api(a,{id});pop.close();if(a==='stop'){filter='all';toast('Proses dihentikan.')}}
 if(current)localStorage.setItem('selected',current);
 await refresh(true);
}
document.addEventListener('click',async e=>{
 const b=e.target.closest('button,a,[data-act]');
 if(!e.target.closest('#side')&&$('side').classList.contains('shown')){$('side').classList.remove('shown');return}
 if(!b||b.tagName==='A'||shut)return;
 if(b.dataset.page){page=b.dataset.page;$('side').classList.remove('shown');return render(true)}
 if(b.dataset.filter){filter=b.dataset.filter;render();return}
 if(!b.dataset.act||b.disabled)return;
 if($('err'))$('err').hidden=true;
 const orig=b.innerHTML;
 const wait=['browse','scan','import','run','exit','stop'].includes(b.dataset.act);
 if(wait){b.disabled=true;b.textContent='…'}
 try{await action(b.dataset.act,b.dataset.id,b)}
 catch(err){if(pop.open){$('err').textContent=err.message;$('err').hidden=false}else toast(err.message)}
 finally{if(wait&&b.isConnected){b.disabled=false;b.innerHTML=orig}}
});
$('search').addEventListener('input',()=>render());
document.addEventListener('keydown',e=>{
 if(shut||pop.open)return;
 if(e.key==='Escape')$('side').classList.remove('shown');
 if(e.key==='/'&&e.target.tagName!=='INPUT'){e.preventDefault();page='projects';render(true);$('search').focus()}
});
refresh();setInterval(()=>refresh(),1700);
