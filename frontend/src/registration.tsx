import React, {useState, useEffect} from "react";
import {CalendarDays, ChevronRight, Plus, Copy, Clock3, Check, Users} from "lucide-react";
import "./registration.css";

type Row=Record<string,any>;
type Props={gyms:Row[],slots:Row[],windows:Row[],members:Row[],students:Row[],
  post:(path:string,data:Row)=>Promise<any>};
const day=86400000;
const local=(ms:number)=>new Date(ms+330*60000).toISOString().slice(0,16);
const iso=(value:string)=>value+":00+05:30";
const date=(v:string)=>new Date(v).toLocaleString("en-GB",{day:"numeric",month:"short",year:"numeric",hour:"2-digit",minute:"2-digit",timeZone:"Asia/Kolkata"});
const phase=(w:Row)=>w.closed || Date.parse(w.closes)<=Date.now()?"Closed":Date.parse(w.opens)>Date.now()?"Scheduled":"Open";
const audience=(w:Row)=>[w.department,w.year && "Year "+w.year,w.gender,w.eligible?.length? w.eligible.length+" selected":""].filter(Boolean).join(" · ")||"All students";
const total=(list:Row[])=>list.reduce((a,w)=>a+w.seats,0);
const time=(s:Row)=>s.start+" – "+s.end;
const periods=["All","Morning","Afternoon","Evening"];
const period=(s:Row)=>s.start<"12:00"?"Morning":s.start<"17:00"?"Afternoon":"Evening";

export default function Registration(p:Props) {
 const {gyms,windows,members,slots,post}=p;
 const [filter,setFilter]=useState("");
 const [draft,setDraft]=useState<{rows:Row[],action:string}>();
 const [busy,setBusy]=useState(false);
 const [error,setError]=useState("");
 const [,refresh]=useState(0);
 useEffect(()=>{const t=setInterval(()=>refresh(v=>v+1),30000);return ()=>clearInterval(t)},[]);
 const lookup=new Map(slots.map(s=>[s.id,s]));
 const shown=windows.filter(w=>!filter||lookup.get(w.slot)?.gym===filter);
 const groups=new Map<string,Row[]>();
 for(const w of shown){
   const key=JSON.stringify([lookup.get(w.slot)?.gym,w.name,w.opens,w.closes,w.expires,!!w.closed,w.department,w.gender,w.year,w.eligible,w.waitlist??true]);
   if(!groups.has(key))groups.set(key,[]);
   groups.get(key)!.push(w);
 }
 const start=(action:string,rows:Row[]=[])=>{setError("");setDraft({action,rows});window.scrollTo(0,0)};
 async function close(rows:Row[]){
   if(!confirm("Close registration for "+rows.length+" slots? Current memberships and waiting lists will stay in place."))return;
   setError("");setBusy(true);
   try {await post("/windows/close",{ids:rows.map(r=>r.id)})}catch(e){setError(String(e))}finally{setBusy(false)}
 }
 if(draft) return <Wizard {...p} {...draft} gymFilter={filter} exit={()=>setDraft(undefined)}/>;
 const active=shown.filter(w=>phase(w)!=="Closed");
 const count=(w:Row)=>members.filter(m=>m.parent===w.id && ["ACTIVE","UNDER_REVIEW"].includes(m.status)).length;
 return <div className="registration">
   <div className="reg-top">
     <select aria-label="Filter by gym" value={filter} onChange={e=>setFilter(e.target.value)}><option value="">All gyms</option>{gyms.map(g=><option value={g.id} key={g.id}>{g.name}</option>)}</select>
     <button disabled={busy} onClick={()=>start("New")}><Plus size={17}/>New registration</button>
   </div>
   <div className="reg-stats">{["Open","Scheduled","Closed","Open seats"].map(k=><div key={k}><small>{k==="Open seats"?"Seats in open windows":k}</small><strong>{k==="Open seats"?total(shown.filter(w=>phase(w)==="Open")):shown.filter(w=>phase(w)===k).length}</strong></div>)}</div>
   <div className="reg-top"><h3>Registration batches</h3>{active.length>0 && <button className="secondary" disabled={busy} onClick={()=>close(active)}>Close all {filter?"for this gym":"registrations"}</button>}</div>
   {error && <p role="alert">{error}</p>}
   {!shown.length && <div className="empty"><CalendarDays/>No registrations yet. Create a batch to open bookings.</div>}
   {[...groups.entries()].reverse().map(([key,rows])=>{
     rows.sort((a,b)=>lookup.get(a.slot)?.start.localeCompare(lookup.get(b.slot)?.start));
     const w=rows[0], state=phase(w), used=rows.reduce((a,r)=>a+count(r),0);
     return <section className="batch" key={key}>
       <div className="reg-top"><small>{lookup.get(w.slot)?.facility}</small><span className={"badge "+state}>{state}</span></div>
       <h3>{w.name||"Registration · "+date(w.opens).split(",")[0]}</h3>
       <p><CalendarDays size={16}/> {date(w.opens)} → {date(w.closes)} IST</p>
       <p><Clock3 size={16}/> Membership expires {date(w.expires)} IST</p>
       <p><Users size={16}/> {audience(w)} · Waiting list {w.waitlist===false?"off":"on"}</p>
       <div className="meter-label"><strong>{rows.length} slots</strong><span>{used} / {total(rows)} seats booked</span></div>
       <progress max={total(rows)} value={used}/>
       <details><summary>View slots</summary>{rows.map(r=>{
         const s=lookup.get(r.slot);
         return <div className="reg-line" key={r.id}><strong>{s?time(s):"Unavailable"}</strong><span>{count(r)} / {r.seats} booked</span>
           <button className="secondary" disabled={busy} onClick={()=>start(state==="Closed"?"Reopen":"Edit",[r])}>{state==="Closed"?"Reopen":"Edit"}</button>
           {state!=="Closed" && <button className="secondary" disabled={busy} onClick={()=>close([r])}>Close</button>}</div>
       })}</details>
       <div className="reg-actions">
         <button disabled={busy} onClick={()=>start(state==="Closed"?"Reopen":"Edit",rows)}>{state==="Closed"?"Reopen":"Edit batch"}</button>
         {state!=="Closed" && <button className="secondary" disabled={busy} onClick={()=>start("Extend",rows)}>Extend</button>}
         <button className="secondary" disabled={busy} onClick={()=>start("Duplicate",rows)}><Copy size={15}/>Duplicate</button>
         {state!=="Closed" && <button className="secondary" disabled={busy} onClick={()=>close(rows)}>Close registration</button>}
       </div>
     </section>
   })}
 </div>
}

function Wizard({gyms,slots,windows,students,post,rows,action,gymFilter,exit}:Props & {rows:Row[],action:string,gymFilter:string,exit:()=>void}){
 const first=rows[0], editing=["Edit","Reopen","Extend"].includes(action);
 const [step,go]=useState(editing?2:1);
 const [gym,setGym]=useState(slots.find(s=>s.id===first?.slot)?.gym || gymFilter || gyms.find(g=>g.active)?.id || "");
 const [chosen,choose]=useState<string[]>(rows.map(w=>w.slot));
 const [name,setName]=useState((first?.name|| (editing?"Campus registration":""))+(action==="Duplicate"?" copy":""));
 const original=editing && action!=="Reopen";
 const [opens,setOpen]=useState(original?local(Date.parse(first.opens)):local(Date.now()));
 const [closes,setClose]=useState(original?local(Date.parse(first.closes)+(action==="Extend"?7*day:0)):local(Date.now()+7*day));
 const [expires,setExpire]=useState(editing?local(Math.max(Date.parse(first.expires),Date.parse(iso(closes))+day)):local(Date.now()+90*day));
 const [limit,setLimit]=useState("");
 const [queue,toggle]=useState(first?.waitlist??true);
 const [mode,setMode]=useState(first?.eligible?.length?"Selected students":first?.department||first?.gender||first?.year?"Profile filters":"All students");
 const [dept,setDept]=useState(first?.department||""),[year,setYear]=useState(String(first?.year||"")),[gender,setGender]=useState(first?.gender||"");
 const [ids,setIds]=useState<string[]>(first?.eligible||[]),[search,setSearch]=useState("");
 const [busy,setBusy]=useState(false),[error,setError]=useState("");
 const list=slots.filter(s=>s.gym===gym).sort((a,b)=>a.start.localeCompare(b.start));
 const selected=list.filter(s=>chosen.includes(s.id));
 const existing=(s:Row)=>editing?rows.find(w=>w.slot===s.id):undefined;
 const filtered=mode==="Profile filters", explicit=mode==="Selected students";
 const timestamp=(value:string,key:string)=>editing && local(Date.parse(first[key]))===value?first[key]:iso(value);
 const items=selected.map(s=>({
   id:existing(s)?.id,slot:s.id,name:name.trim(),opens:timestamp(opens,"opens"),closes:timestamp(closes,"closes"),expires:timestamp(expires,"expires"),
   seats:limit?Number(limit):rows.find(w=>w.slot===s.id)?.seats??s.capacity, waitlist:queue,
   department:filtered?dept:"",year:filtered && year?Number(year):null,gender:filtered?gender:"",eligible:explicit?ids:[]
 }));
 const options=(k:string)=>[...new Set<string>(students.map(p=>p[k]).filter(Boolean))].sort();
 function validate(){
   if(!items.length||selected.some(s=>!s.active))return "Choose at least one active slot.";
   if(!name.trim())return "Give the batch a name.";
   const a=Date.parse(iso(opens)),b=Date.parse(iso(closes)),c=Date.parse(iso(expires));
   if(!(a<b && b<c && b>Date.now()))return "Closing must be in the future, after opening and before membership expiry.";
   if(action==="Extend" && b<=Date.parse(first.closes))return "Choose a later closing time to extend registration.";
   if(explicit && !ids.length)return "Select students or import a list.";
   if(filtered && !dept && !year && !gender)return "Choose a profile filter or select all students.";
   for(const [i,x] of items.entries()){
     if(!Number.isInteger(x.seats)||x.seats<1||x.seats>selected[i].capacity)return "Check seats for "+time(selected[i])+".";
     if(windows.some(w=>w.slot===x.slot && !w.closed && w.id!==x.id && a<Date.parse(w.closes) && b>Date.parse(w.opens)))return "Registration overlaps "+time(selected[i])+". Change dates or edit the existing batch.";
   }
   return "";
 }
 async function upload(f:File){
   setBusy(true);setError("");setIds([]);
   try {
    if(f.size>1750000)throw Error("Choose a file under 1.75 MB.");
    const excel=f.name.toLowerCase().endsWith(".xlsx");
    const content=excel?btoa(Array.from(new Uint8Array(await f.arrayBuffer()),b=>String.fromCharCode(b)).join("")):await f.text();
    setIds(await post("/students/eligibility",{excel,content}));
   }catch(e){setError(String(e))}finally{setBusy(false)}
 }
 async function next(){
   setError("");
   if(step===1){if(selected.length)go(2);return}
   const problem=validate();
   if(problem){setError(problem);return}
   if(step===2){go(3);return}
   setBusy(true);
   try{await post("/windows/batch",{items});exit()}catch(e){setError(String(e))}finally{setBusy(false)}
 }
 return <section className="registration batch">
  <div className="reg-top"><h3>{action} registration</h3><button disabled={busy} className="secondary" onClick={exit}>Cancel</button></div>
  <div className="reg-steps">{["Slots","Settings","Preview"].map((k,i)=><span key={k} className={step>=i+1?"done":""}>{i+1} · {k}</span>)}</div>
  {step===1 && <>
    <label>Gym<select value={gym} onChange={e=>{setGym(e.target.value);choose([])}}><option value="">Select gym</option>{gyms.map(g=><option key={g.id} value={g.id} disabled={!g.active}>{g.name}</option>)}</select></label>
    <div className="reg-actions">{periods.map(k=><button key={k} className="secondary" onClick={()=>choose(list.filter(s=>s.active && (k==="All"||period(s)===k)).map(s=>s.id))}>{k==="All"?"Select all":k}</button>)}<button className="secondary" onClick={()=>choose([])}>Clear</button></div>
    <small>{selected.length} selected · IST</small>
    <div className="pick-grid">{list.map(s=>{
      const states=windows.filter(w=>w.slot===s.id).map(phase);
      return <label key={s.id}><input type="checkbox" disabled={!s.active} checked={chosen.includes(s.id)} onChange={e=>choose(e.target.checked?[...chosen,s.id]:chosen.filter(id=>id!==s.id))}/>
        <span>{time(s)}<small>{s.capacity} seats · {!s.active?"Inactive":states.includes("Open")?"Open":states.includes("Scheduled")?"Scheduled":states.length?"Closed":"No window"}</small></span></label>
    })}</div>
    {!list.length && <p>Add training slots in Facilities first.</p>}
  </>}
  {step===2 && <>
    <p>{gyms.find(g=>g.id===gym)?.name} · {selected.length} slots · All dates in IST</p>
    <label>Batch name<input maxLength={100} value={name} placeholder="January training" onChange={e=>setName(e.target.value)}/></label>
    <div className="reg-actions">{[7,15,30].map(n=><button className="secondary" key={n} disabled={!opens} onClick={()=>setClose(local(Date.parse(iso(opens))+day*n))}>{n} days</button>)}<span>or set custom dates below</span></div>
    <div className="reg-fields">
      <label>Registration opens<input type="datetime-local" value={opens} onChange={e=>setOpen(e.target.value)}/></label>
      <label>Registration closes<input type="datetime-local" value={closes} onChange={e=>setClose(e.target.value)}/></label>
      <label>Membership expires<input type="datetime-local" value={expires} onChange={e=>setExpire(e.target.value)}/></label>
      <label>Seats per slot<input type="number" min="1" placeholder={first?"Keep original limits":"Use slot capacity"} value={limit} onChange={e=>setLimit(e.target.value)}/></label>
      <label>Eligibility<select value={mode} onChange={e=>setMode(e.target.value)}>{["All students","Profile filters","Selected students"].map(m=><option key={m}>{m}</option>)}</select></label>
      <label className="reg-check"><input type="checkbox" checked={queue} onChange={e=>toggle(e.target.checked)}/>Allow waiting list</label>
    </div>
    {filtered && <div className="reg-fields">
      <label>Department<input list="departments" value={dept} placeholder="Any" onChange={e=>setDept(e.target.value)}/><datalist id="departments">{options("department").map(v=><option key={v}>{v}</option>)}</datalist></label>
      <label>Year<select value={year} onChange={e=>setYear(e.target.value)}><option value="">Any</option>{Array.from({length:10},(_,i)=><option key={i}>{i+1}</option>)}</select></label>
      <label>Gender<select value={gender} onChange={e=>setGender(e.target.value)}><option value="">Any</option>{[...new Set(["male","female","unspecified",...options("gender")])].map(v=><option key={v}>{v}</option>)}</select></label>
    </div>}
    {explicit && <>
      <p>Import Excel or CSV with an email or registration column. Import replaces the selection. Up to 500 rows.</p>
      <input aria-label="Import eligible students" type="file" accept=".xlsx,.csv" disabled={busy} onChange={e=>{const f=e.target.files?.[0];if(f)void upload(f);e.target.value=""}}/>
      <input aria-label="Find student" placeholder="Search by name, email or registration" value={search} onChange={e=>setSearch(e.target.value)}/>
      <p>{ids.length} selected</p><div className="pick-grid">{students.filter(s=>s.active && [s.name,s.email,s.registration].join(" ").toLowerCase().includes(search.toLowerCase())).map(s=>
        <label key={s.owner}><input disabled={busy} type="checkbox" checked={ids.includes(s.owner)} onChange={e=>setIds(e.target.checked?[...ids,s.owner]:ids.filter(id=>id!==s.owner))}/><span>{s.name}<small>{s.registration}</small></span></label>)}</div>
    </>}
  </>}
  {step===3 && <><small>{gyms.find(g=>g.id===gym)?.name}</small><h3>{name}</h3>
    <p>{date(iso(opens))} → {date(iso(closes))} IST</p>
    <p>Membership expires {date(iso(expires))} IST</p>
    <p>{audience(items[0])} · Waiting list {queue?"on":"off"}</p>
    <strong>{items.length} slots · {total(items)} seats</strong>
    {selected.map((s,i)=><div className="reg-line" key={s.id}>{time(s)}<span>{items[i].seats} seats</span></div>)}
  </>}
  {error && <p role="alert">{error}</p>}
  <div className="reg-actions">
    {step>(editing?2:1) && <button disabled={busy} className="secondary" onClick={()=>{setError("");go(step-1)}}>Back</button>}
    <button disabled={busy || (step===1 && !selected.length)} onClick={next}>{busy?"Working…":step===1?"Registration settings":step===2?"Preview":editing?"Save registration":"Publish registration"}{step===3?<Check size={17}/>:<ChevronRight size={17}/>}</button>
  </div>
 </section>
}
