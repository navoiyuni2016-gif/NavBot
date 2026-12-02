/* Shared execution monitor; action permissions remain enforced by the server. */
window.NavExecution=(()=>{
 const reviewLabel='Ko‘rib chiqilmoqda';
 const signatureLabel='Imzolashda';
 const statuses=new Set(['in_progress','pending_approval','returned','closed']);
 const filter={status:'',deadline:'',search:''};let page=1;
 function includes(row){
   return statuses.has(row.status)&&(row.status!=='closed'||row.assignee_id!=null||row.history?.some(event=>event.action==='assign'));
 }
 function rows(source){return source.filter(includes)}
 function deadlineState(row,warningHours,now=Date.now()){
   if(row.status==='closed')return 'complete';
   if(!row.deadline)return 'none';const left=Date.parse(row.deadline)-now;
   if(!Number.isFinite(left))return 'none';return left<0?'overdue':left<=warningHours*3600000?'near':'normal';
 }
 function render(host,source,options,force=false){
   const {esc,t,dateText,statusBadge,catalog,onOpen,warningHours=24,institution='NAVBOT'}=options;
   const all=rows(source),now=Date.now();const signature=JSON.stringify([all,filter,page,Math.floor(now/60000),NavI18n.language]);
   if(!force&&(host.dataset.signature===signature||host.querySelector('input:focus,select:focus')))return;host.dataset.signature=signature;
   const filtered=all.filter(r=>(!filter.status||r.status===filter.status)&&(!filter.deadline||deadlineState(r,warningHours,now)===filter.deadline)&&(!filter.search||[r.number,r.queue_number,r.student?.full_name,r.student_id,r.content,r.assignee_name,r.manager_name,r.department].join(' ').toLocaleLowerCase().includes(filter.search.toLocaleLowerCase())));
   const pages=Math.max(1,Math.ceil(filtered.length/50));page=Math.min(page,pages);const visible=filtered.slice((page-1)*50,page*50);
   const metrics=[['in_progress',reviewLabel,all.filter(r=>r.status==='in_progress').length],['pending_approval',signatureLabel,all.filter(r=>r.status==='pending_approval').length],['returned','Qaytarilgan',all.filter(r=>r.status==='returned').length],['closed','Yakunlangan',all.filter(r=>r.status==='closed').length],['near','Muddati yaqin',all.filter(r=>deadlineState(r,warningHours,now)==='near').length],['overdue','Muddati ötgan',all.filter(r=>deadlineState(r,warningHours,now)==='overdue').length]];
   const opts=(items,value)=>items.map(([key,label])=>`<option value="${key}" ${key===value?'selected':''}>${esc(t(label))}</option>`).join('');
   const steps=row=>{const stage=row.status==='closed'?3:row.status==='pending_approval'?2:1;return `<ol class="execution-steps" aria-label="${esc(t('Jarayon bosqiçi'))}">${['Qabul qilindi',reviewLabel,signatureLabel,'Yakunlandi'].map((label,i)=>`<li class="${i<stage?'done':i===stage?'current':''}"><i></i><span>${esc(t(label))}</span></li>`).join('')}</ol>`};
   host.innerHTML=NavI18n.html`<header class="page-head"><div><p class="eyebrow">${esc(institution)}</p><h1>Ijro nazorati <span class="badge gray">${all.length}</span></h1><p class="muted">Faol va yakunlangan ijrolar</p></div></header><div class="execution-metrics">${metrics.map(([key,label,count])=>`<button type="button" data-execution-metric="${key}" class="execution-metric ${key}"><span>${esc(t(label))}</span><strong>${count}</strong></button>`).join('')}</div><section class="panel execution-panel"><form id="execution-filter-form" class="execution-filters"><label>Qidiriş<input name="search" value="${esc(filter.search)}" placeholder="Raqam, talaba yoki mas’ul…" maxlength="150"></label><label>Holat<select name="status">${opts([['','Barçasi'],['in_progress',reviewLabel],['pending_approval',signatureLabel],['returned','Qaytarilgan'],['closed','Yakunlangan']],filter.status)}</select></label><label>Muddat<select name="deadline">${opts([['','Barçasi'],['overdue','Muddati ötgan'],['near','Muddati yaqin'],['none','Muddat belgilanmagan']],filter.deadline)}</select></label><div><button type="submit" class="primary">Filtrlaş</button><button type="button" id="execution-reset">Tozalaş</button></div></form><div class="execution-table-wrap"><table class="execution-table"><thead><tr><th>Murojaat / talaba</th><th>Xizmat bölimi</th><th>Mas’ul xodim</th><th>Bölim</th><th>Muddat</th><th>Jarayon</th><th></th></tr></thead><tbody>${visible.map(r=>{const deadline=deadlineState(r,warningHours,now);return `<tr data-execution-row="${r.id}" class="${deadline}"><td><strong>${esc(r.queue_number||r.number)}</strong><small>${esc(r.number)}</small><span>${esc(r.student?.full_name||t('Talaba biriktirilmagan'))}</span><small>${esc(dateText(r.created_at))}</small></td><td><strong>${esc(catalog[r.section]?.[0]?.[Math.max(0,['uz','ru','en'].indexOf(NavI18n.language))]||'—')}</strong><small>${esc(r.content)}</small></td><td>${esc(r.assignee_name||r.manager_name||t('Hali biriktirilmagan'))}</td><td>${esc(r.department||'—')}</td><td><strong>${esc(r.deadline?dateText(r.deadline):t('Muddat belgilanmagan'))}</strong>${deadline==='near'||deadline==='overdue'?`<span class="execution-deadline-label ${deadline}">${esc(t(deadline==='near'?'Muddati yaqin':'Muddati ötgan'))}</span>`:''}</td><td>${statusBadge(r.status,r.status==='pending_approval'?t(signatureLabel):r.status==='in_progress'?t(reviewLabel):undefined)}${steps(r)}</td><td><button type="button" data-execution-open="${r.id}">${esc(t('Köriş'))} →</button></td></tr>`}).join('')||`<tr><td colspan="7" class="empty">${esc(t('Bu röyxatda murojaat yöq.'))}</td></tr>`}</tbody></table></div><div class="execution-pagination"><span>${filtered.length?((page-1)*50+1):0}–${Math.min(page*50,filtered.length)} / ${filtered.length}</span><nav><button type="button" data-execution-page="${page-1}" ${page===1?'disabled':''}>Oldingi</button><strong>${page} / ${pages}</strong><button type="button" data-execution-page="${page+1}" ${page===pages?'disabled':''}>Keyingi</button></nav></div></section>`;
   const redraw=()=>render(host,source,options,true);
   host.querySelector('#execution-filter-form').onsubmit=e=>{e.preventDefault();Object.assign(filter,Object.fromEntries(new FormData(e.currentTarget)));page=1;redraw()};
   host.querySelector('#execution-reset').onclick=()=>{filter.status='';filter.deadline='';filter.search='';page=1;redraw()};
   host.querySelectorAll('[data-execution-metric]').forEach(button=>button.onclick=()=>{const key=button.dataset.executionMetric;filter.deadline=['near','overdue'].includes(key)?key:'';filter.status=statuses.has(key)?key:'';page=1;redraw()});
   host.querySelectorAll('[data-execution-open]').forEach(button=>button.onclick=()=>onOpen(Number(button.dataset.executionOpen)));
   host.querySelectorAll('[data-execution-page]').forEach(button=>button.onclick=()=>{page=Number(button.dataset.executionPage);redraw()});
 }
 return {render,includes,rows,deadlineState};
})();
