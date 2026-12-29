import React, { useState, useEffect, useRef } from "react";
import { createRoot } from "react-dom/client";
import {
  BrowserRouter,
  Link,
  Routes,
  Route,
  useLocation,
} from "react-router-dom";
import {
  QueryClient,
  QueryClientProvider,
  useQuery,
} from "@tanstack/react-query";
import axios from "axios";
import { create } from "zustand";
import {
  Dumbbell,
  Trash2, Megaphone, Send, Eye, Pencil,
  Users, Clock3, UserRound, Inbox, MessageSquare, LayoutDashboard,
  ShieldCheck, SlidersHorizontal, ChartColumn, CalendarClock, RefreshCw,
  Repeat2, CircleCheck, QrCode, Activity, Sunrise, Sun, Moon, Search, Award,
  ArrowUpRight,
  CalendarDays,
  ScanLine,
  ClipboardCheck,
  LogOut,
  MapPin,
  ArrowRight,
  Ticket,
  University,
} from "lucide-react";
import { QRCodeSVG } from "qrcode.react";
import { startScanner } from "./scanner";
import "@fontsource/zilla-slab/500.css";
import "@fontsource/zilla-slab/700.css";
import "./style.css";
import Registration from "./registration";

const api = axios.create({ baseURL: "/api", timeout: 70000 });
const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
let refreshing: Promise<any> | undefined;
api.interceptors.response.use(
  (r) => r,
  async (e) => {
    const c = e.config;
    if (c?.url === "/allocations" && c.method === "post" &&
        c.headers?.get("Idempotency-Key") && !c.bookingRetry &&
        (!e.response || [502,503,504].includes(e.response.status)) && !axios.isCancel(e)) {
      c.bookingRetry = true;
      await new Promise(resolve => setTimeout(resolve, 300));
      return api.request(c);
    }
    if (e.response?.status === 401 && !c.retry && c.url != "/auth/refresh") {
      c.retry = true;
      refreshing ??= api
        .post("/auth/refresh")
        .finally(() => (refreshing = undefined));
      try {
        await refreshing;
        return api.request(c);
      } catch {
        useStore.getState().setUser(null);
        qc.removeQueries({predicate: q => q.queryKey[0] !== "/auth/me"});
      }
    }
    throw e;
  },
);
type Row = Record<string, any>;
const useStore = create<{
  user: Row | null;
  setUser: (u: Row | null) => void;
  message: string;
  show: (s: string) => void;
}>((set) => ({
  user: null,
  setUser: (user) => set({ user }),
  message: "",
  show: (message) => set({ message }),
}));
function failure(e: any) {
  const d = e.response?.data?.detail;
  return Array.isArray(d)
    ? d.map((v) => v.loc.at(-1) + " " + v.msg).join(", ")
    : d || "Could not reach GymSlot. Please retry.";
}
function read(path: string, interval?: number) {
  return useQuery({
    queryKey: [path],
    queryFn: async () => (await api.get(path)).data,
    refetchInterval: interval,
  });
}
async function send(
  path: string,
  data: Row = {},
  method = "post",
  params: Row = {},
  key?: string,
) {
  const { show } = useStore.getState();
  try {
    const result = await api.request({
      url: path,
      method,
      data,
      params,
      headers: key ? { "Idempotency-Key": key } : {},
    });
    show("Saved successfully");
    await qc.invalidateQueries({
      predicate: (q) => q.queryKey[0] != "/auth/me",
    });
    return result.data;
  } catch (e) {
    show(failure(e));
    return undefined;
  }
}
function List({
  path,
  children,
  part,
  interval,
}: {
  path: string;
  children: (row: Row) => React.ReactNode;
  part?: string;
  interval?: number;
}) {
  const q = read(path, interval);
  if (q.isLoading) return <p>Loading…</p>;
  if (q.error) return <p role="alert">{failure(q.error)}</p>;
  const list = part ? q.data[part] : q.data;
  return list?.length ? (
    <>
      {list.map((row: Row) => (
        <article key={row.id}>{children(row)}</article>
      ))}
    </>
  ) : (
    <div className="empty"><Inbox size={22}/>No records yet</div>
  );
}
const days = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
const announcementTemplates = {
  "Gym closure": "[Gym name] will be closed on [date] for maintenance.\n\nTraining resumes at [time]. Thank you for your patience.",
  "Booking reminder": "Booking opens on [date] at [time] IST.\n\nChoose your preferred gym and slot before [deadline].",
  "Schedule change": "The [original time] session at [gym name] on [date] has moved to [new time] IST.",
};

function AnnouncementEditor() {
  const [message, setMessage] = useState("");
  const [template, setTemplate] = useState("");
  const [preview, setPreview] = useState(false);
  const [busy, setBusy] = useState(false);
  const editor = useRef<HTMLTextAreaElement>(null);
  const missing = message.match(/\[(gym name|date|time|deadline|original time|new time)\]/i);
  const text = message.trim();
  async function publish() {
    if (!text || missing || busy) return;
    setBusy(true);
    try {
      if (await send("/announcements", {message: text})) {
        setMessage("");
        setTemplate("");
        setPreview(false);
        useStore.getState().show("Announcement published");
      }
    } finally { setBusy(false); }
  }
  return <article className="broadcast">
    <div className="broadcast-row">
      <strong><Megaphone size={19}/> New announcement</strong>
      <span className="broadcast-audience">Everyone on GymSlot</span>
    </div>
    {template && <div className="broadcast-row starters">
      <button type="button" disabled={busy} onClick={() => {
        if (message !== template && !window.confirm("Discard your edits and return to a blank message?")) return;
        setTemplate("");
        setMessage("");
        setPreview(false);
        requestAnimationFrame(() => editor.current?.focus());
      }}>← Back to blank message</button>
    </div>}
    {!preview && !text && !template && <div className="broadcast-row starters">
      Start with
      {Object.entries(announcementTemplates).map(([name, body]) =>
        <button key={name} onClick={() => {
          setTemplate(body);
          setMessage(body);
          requestAnimationFrame(() => {
            editor.current?.focus();
            editor.current?.setSelectionRange(body.indexOf("["), body.indexOf("]")+1);
          });
        }}>{name}</button>)}
    </div>}
    {preview ? <div className="broadcast-preview">
      <small>Announcement preview</small>
      <div className="announcement-body">{text}</div>
    </div> : <textarea ref={editor} aria-label="Announcement message" maxLength={2000}
      placeholder="Write a message for students and staff…" rows={6} disabled={busy}
      value={message} onChange={e => {
        setMessage(e.target.value);
        if (!e.target.value.trim()) setTemplate("");
      }} />}
    <div className="broadcast-row">
      <small>{message.length.toLocaleString("en-US")} / 2,000</small>
      {missing && <small role="status">Replace {missing[0]} before publishing.</small>}
      <div className="broadcast-row broadcast-actions">
        <button className="secondary" disabled={!text || busy} onClick={() => setPreview(!preview)}>
          {preview ? <><Pencil size={16}/> Edit</> : <><Eye size={17}/> Preview</>}
        </button>
        <button disabled={!text || !!missing || busy} onClick={publish}><Send size={16}/>{busy ? "Publishing…" : "Publish"}</button>
      </div>
    </div>
  </article>;
}

function Brand() {
  return (
    <Link className="brand" to="/">
      <Dumbbell size={32} strokeWidth={2.5} />
      GymSlot
    </Link>
  );
}
function Public() {
  const page = useLocation().pathname;
  const login = (
    <a className="btn" href="/api/auth/login">
      Sign in with Google <ArrowUpRight size={18} />
    </a>
  );
  return (
    <div className="public-site">
      <header>
        <Brand />
        <nav>
          {["About", "Facilities", "Rules", "FAQ"].map((n) => (
            <Link key={n} to={"/" + n.toLowerCase()}>
              {n}
            </Link>
          ))}
        </nav>
        {login}
      </header>
      <main>
        {page === "/signup" ? (
          <section className="enroll join">
            <div className="join-art"><Dumbbell size={64}/><span>01 / 02</span></div>
            <small><University size={18} /> SRM UNIVERSITY-AP · STUDENTS</small>
            <h1>Student sign up</h1>
            <p>Start with your <strong>@srmap.edu.in</strong> Google account. Have your registration number and course details ready for the next step.</p>
            <a className="btn" href="/api/auth/login">Sign up with Google <ArrowUpRight size={18} /></a>
            <a href="/api/auth/login">Already registered? Sign in <ArrowRight size={16} /></a>
          </section>
        ) : page === "/" ? (
          <>
            <section className="hero">
              <div>
                <small>
                  <University size={16} /> SRM UNIVERSITY-AP &nbsp; / &nbsp;
                  CAMPUS SPORTS
                </small>
                <h1>
                  Make time
                  <br />
                  for <em>strength.</em>
                </h1>
                <p>
                  Find your campus gym slot, check in with your digital pass and
                  track every session in one place.
                </p>
                <div className="actions">
                  {login}
                  <Link to="/signup">
                    Student sign up <ArrowRight size={16} />
                  </Link>
                </div>
              </div>
              <div className="poster">
                <div className="print">
                  <small>SRM AP &nbsp; ✳ &nbsp; SPORTS OFFICE</small>
                  <span>SRM / AP</span>
                </div>
                <svg
                  viewBox="0 0 480 300"
                  aria-label="Illustration of a barbell on a collegiate training pass"
                >
                  <defs>
                    <linearGradient id="sunset" x2="0" y2="1">
                      <stop stopColor="#ffdf91"/><stop offset="1" stopColor="#f58a52"/>
                    </linearGradient>
                  </defs>
                  <circle cx="240" cy="150" r="132" fill="url(#sunset)" />
                  <path fill="#8ab992" d="M0 207 69 139 127 176 175 107 277 196 366 106 480 179V298H0Z"/>
                  <path fill="#488774" d="M0 163 90 204 123 185 196 232 317 173 370 199 480 130V300H0Z"/>
                  <path fill="#20574b" d="M0 250 Q111 197 260 233T480 174V300H0Z"/>
                  {[0,1,2,3,4,5].map(i=><path key={i} fill="none" stroke="#c6e8a5" strokeWidth="1.4" d={"M480 "+(195+i*10)+" Q250 215 "+(i*75)+" 299"}/>)}
                  <g
                    transform="rotate(-19 240 150)"
                    stroke="#f7eddb"
                    strokeWidth="3"
                    fill="#233c33"
                  >
                    <rect x="14" y="139" width="452" height="22" rx="5" />
                    {[0, 1].map((i) => (
                      <g
                        key={i}
                        transform={i ? "translate(480 0) scale(-1 1)" : ""}
                      >
                        <rect x="53" y="105" width="30" height="90" rx="7" />
                        <rect x="81" y="81" width="34" height="138" rx="8" />
                        <rect x="113" y="59" width="42" height="182" rx="10" />
                        <path d="M127 72v156M94 97v106" />
                      </g>
                    ))}
                  </g>
                </svg>
                <div className="stub">
                  <Ticket /> CAMPUS GYM &nbsp; / &nbsp; MEMBER ACCESS{" "}
                  <div className="barcode" />
                </div>
              </div>
            </section>
            <div className="steps">
              {[
                [
                  CalendarDays,
                  "Reserve a slot",
                  "Choose a recurring time during registration.",
                ],
                [
                  ScanLine,
                  "Scan your pass",
                  "Show your live QR code to your trainer.",
                ],
                [
                  ClipboardCheck,
                  "Track attendance",
                  "See your points and membership status.",
                ],
              ].map(([Icon, title, copy]: any, i) => (
                <div key={title}>
                  <Icon />
                  <small>0{i + 1}</small>
                  <h3>{title}</h3>
                  <p>{copy}</p>
                </div>
              ))}
            </div>
            <Link className="explore" to="/facilities"><MapPin/>Explore campus facilities <ArrowRight size={19}/></Link>
          </>
        ) : (
          <section className="sheet guide">
            <Link to="/">← Home</Link>
            {page === "/facilities" ? (
              <>
                <h2>Campus facilities</h2>
                <List path="/gyms">
                  {(g) => (
                    <div className="facility">
                      <div className="facility-icon"><Dumbbell/></div><div>
                      <h3>{g.name}</h3>
                      <MapPin size={15} /> {g.location} ·{" "}
                      {g.active ? g.opens + " – " + g.closes : "Closed"}
                      <p>{g.days.map((n: number) => days[n]).join(" · ")}</p>
                      </div></div>
                  )}
                </List>
              </>
            ) : page === "/rules" ? (
              <>
                <h2>Gym rules</h2>
                <article><Clock3/><h3>Keep to your slot</h3><p>Arrive for your assigned session and show your own live QR pass.</p></article>
                <article><ShieldCheck/><h3>Train safely</h3><p>Follow trainer instructions and report damaged equipment to staff.</p></article>
                <article><Dumbbell/><h3>Reset your station</h3><p>Return weights and equipment after use.</p></article>
              </>
            ) : page === "/faq" ? (
              <>
                <h2>Frequently asked questions</h2>
                <details open><summary>How do I get a seat?</summary>
                <p>
                  Eligible requests are accepted in server order. When a slot
                  fills, the next applicants join its waiting list.
                </p>
                </details>
                <details><summary>What if I miss a session?</summary>
                <p>
                  Submit a leave request. Approved leave is excluded from
                  retention scoring.
                </p>
                </details>
                <details><summary>Where is my QR pass?</summary><p>Open Overview after signing in. Show your live membership pass to the trainer. It refreshes every 45 seconds.</p></details>
                <details><summary>Can I change my time?</summary><p>Choose Find a slot, select a different time and request a transfer. A seat must be available.</p></details>
              </>
            ) : (
              <>
                <h2>About GymSlot</h2>
                <p>
                  SRM University-AP students can sign up with their university
                  Google accounts to book gym memberships. Attendance points
                  determine retention. They never change queue order.
                </p>
              </>
            )}
          </section>
        )}
      </main>
      <footer><Brand/><span>SRM University-AP · Campus Sports</span><Link to="/faq">Help & FAQ <ArrowUpRight size={16}/></Link></footer>
    </div>
  );
}

function Pass({ id }: { id: string }) {
  const q = useQuery({
    queryKey: ["pass", id],
    queryFn: async () => (await api.post("/allocations/" + id + "/pass")).data,
    refetchInterval: 45000,
    retry: false,
  });
  return (
    <div className="pass">
      <small><QrCode size={16}/> Student pass</small>
      {q.error ? (
        <p>{failure(q.error)}</p>
      ) : q.data ? (
        <>
          <QRCodeSVG value={q.data.token} size={174} marginSize={3} />
          <p>Show this code to your trainer</p>
          <small>Refreshes every 45 seconds</small>
        </>
      ) : (
        <p>Preparing pass…</p>
      )}
    </div>
  );
}
function Camera({ scan }: { scan: (token: string) => void }) {
  const video = useRef<HTMLVideoElement>(null);
  const [error, set] = useState("");
  useEffect(() => startScanner(video.current!, scan, set), []);
  return (
    <>
      <video muted playsInline ref={video} />
      {error}
    </>
  );
}

const profileChoices: Record<string, string[]> = {
  department: ["CSE", "ECE", "EEE", "Civil Engineering", "Mechanical Engineering",
    "Biological Sciences", "Chemistry", "Mathematics", "Physics", "Commerce",
    "Management", "Economics", "English", "Psychology", "History", "Liberal Arts"],
  programme: ["B.Tech", "M.Tech", "B.Sc", "M.Sc", "B.A.", "M.A.", "B.Com", "BBA", "MBA", "BCA", "MCA", "Ph.D."],
  year: Array.from({length: 10}, (_, i) => String(i + 1)),
  semester: Array.from({length: 20}, (_, i) => String(i + 1)),
  gender: ["male", "female", "unspecified"],
};

function ProfileChoice({name, initial}: {name: string; initial: string}) {
  const [choice, choose] = useState(initial);
  const labels: Record<string, string> = {
    gender: "Sex", department: "Department", programme: "Programme", year: "Year", semester: "Semester",
  };
  const display: Record<string, string> = {
    male: "Male", female: "Female", unspecified: "Prefer not to say",
    CSE: "CSE — Computer Science and Engineering",
    ECE: "ECE — Electronics and Communication Engineering",
    EEE: "EEE — Electrical and Electronics Engineering",
  };
  const options = profileChoices[name];
  const custom = choice === "__custom__";
  return <div style={{minWidth: 0}}>
    <label>{labels[name]}
      <select required name={custom ? undefined : name} value={choice}
        onChange={e => choose(e.target.value)} style={{width: "100%", textOverflow: "ellipsis"}}>
        <option disabled value="">Select {labels[name].toLowerCase()}</option>
        {initial && !options.includes(initial) && <option value={initial}>{initial}</option>}
        {options.map(value => <option key={value} value={value}>{display[value] ?? value}</option>)}
        {["department", "programme"].includes(name) && <option value="__custom__">Other (enter manually)</option>}
      </select>
    </label>
    {custom && <label>Enter {name}<input required name={name} pattern=".*\S.*" /></label>}
  </div>;
}

function Form({
  profile = false,
  fields,
  save,
  label = "Save",
  initial = {},
}: {
  profile?: boolean;
  fields: string;
  save: (v: Row) => any;
  label?: string;
  initial?: Row;
}) {
  const [busy, toggle] = useState(false);
  return (
    <form
      onSubmit={async (e) => {
        e.preventDefault();
        const values: Row = {};
        for (const input of Array.from(
          e.currentTarget.elements,
        ) as HTMLInputElement[]) {
          if (!input.name) continue;
          const v = input.value.trim(),
            k = input.name;
          if (input.type === "checkbox") values[k] = input.checked;
          else if (v)
            values[k] =
              input.type === "number" || (profile && ["year", "semester"].includes(k))
                ? Number(v)
                : input.type === "datetime-local"
                  ? new Date(v).toISOString()
                  : ["days", "closures", "eligible", "trainers"].includes(k) &&
                      input.type === "text"
                    ? v
                        .split(",")
                        .map((t) => (k === "days" ? Number(t) : t.trim()))
                    : v;
        }
        toggle(true);
        try {
          await save(values);
        } finally {
          toggle(false);
        }
      }}
    >
      {fields.split(" ").map((f) => {
        const [name, type = "text"] = f.replace("?", "").split(":");
        if (profile && profileChoices[name])
          return <ProfileChoice key={name} name={name} initial={String(initial[name] ?? "")} />;
        const props = {
          name,
          required: !f.includes("?") && type !== "checkbox",
          defaultValue: initial[name],
        };
        return (
          <label key={name}>
            {name.replaceAll("_", " ")}
            {type.includes("|") ? (
              <select {...props}>
                {type.split("|").map((o) => (
                  <option key={o}>{o}</option>
                ))}
              </select>
            ) : (
              <input
                {...props}
                type={type}
                defaultChecked={
                  type === "checkbox" ? (initial[name] ?? true) : undefined
                }
                step={type === "number" ? "any" : undefined}
              />
            )}
          </label>
        );
      })}
      <button disabled={busy}>{busy ? "Saving…" : label}</button>
    </form>
  );
}
function Facts({ row }: { row: Row }) {
  const technical = (value:unknown) => /^[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}$/i.test(String(value));
  const ids=Object.entries(row).filter(([,v])=>technical(v));
  function format(k:string,v:any) {
    if(typeof v==="boolean") return v?"Yes":"No";
    if(Array.isArray(v)) return v.length?(k==="days"?v.map(d=>days[d]):v).join(" · "):"None";
    if(typeof v==="object") return JSON.stringify(v);
    if(typeof v==="string" && /^\d{4}-\d\d-\d\dT/.test(v) && !isNaN(Date.parse(v)))
      return new Date(v).toLocaleString("en-GB",{dateStyle:"medium",timeStyle:"short",timeZone:"Asia/Kolkata"})+" IST";
    if(["role","status","event","delivery"].includes(k)) return <span className={"badge "+v}>{String(v).replaceAll("_"," ")}</span>;
    return String(v);
  }
  return (<>
    <dl>
      {Object.entries(row)
        .filter(
          ([k, v]) =>
            v !== null && !technical(v) &&
            !["seq", "comments", "rows", "photo", "policy"].includes(k),
        )
        .map(([k, v]) => (
          <div key={k}>
            <dt>{k.replaceAll("_", " ")}</dt>
            <dd>{format(k,v)}</dd>
          </div>
        ))}
    </dl>
    {!!ids.length && <details className="refs"><summary>Reference IDs</summary>
      <dl>{ids.map(([k,v])=><div key={k}><dt>{k}</dt><dd>{String(v)}</dd></div>)}</dl>
    </details>}
    </>
  );
}
function SlotFinder() {
  const slots=read("/slots"), windows=read("/windows",30000);
  const [period,setPeriod]=useState("All times");
  const [gym,setGym]=useState("");
  const [open,setOpen]=useState(false);
  if(slots.error || windows.error) return <p role="alert">Unable to load booking times. Please refresh.</p>;
  if(!slots.data || !windows.data) return <p>Finding sessions…</p>;
  const data:Row[]=slots.data;
  const results=data.filter(s=>(!gym || s.gym===gym) &&
    (period==="All times" || period===(s.start<"12:00"?"Morning":s.start<"17:00"?"Afternoon":"Evening")) &&
    (!open || (s.active && windows.data.some((w:Row)=>w.slot===s.id))))
    .sort((a,b)=>a.start.localeCompare(b.start));
  return <>
    <div className="filters">
      <select aria-label="Facility" value={gym} onChange={e=>setGym(e.target.value)}>
        <option value="">All facilities</option>
        {[...new Map(data.map(s=>[s.gym,s.facility]))].map(([id,name])=><option key={id} value={id}>{name}</option>)}
      </select>
      <div className="periods">{["All times","Morning","Afternoon","Evening"].map(p=>
        <button key={p} aria-pressed={period===p} onClick={()=>setPeriod(p)}>{p}</button>)}</div>
      <label><input type="checkbox" checked={open} onChange={e=>setOpen(e.target.checked)}/> Open registration only</label>
    </div>
    <p role="status">{results.length} {results.length===1?"slot":"slots"} · All times in IST</p>
    <div className="slot-grid">{results.map(s=><article key={s.id}><Booking s={s}/></article>)}</div>
    {!results.length && <div className="empty"><Search/>No slots match these filters.<button onClick={()=>{setPeriod("All times");setGym("");setOpen(false)}}>Clear filters</button></div>}
  </>;
}
function Booking({ s }: { s: Row }) {
  const windows = read("/windows");
  const membership = read("/allocations").data?.find(
    (m: Row) => m.status === "ACTIVE",
  );
  const key = useRef(crypto.randomUUID());
  const w = windows.data?.find((w: Row) => w.slot === s.id);
  const Icon = s.start<"12:00"?Sunrise:s.start<"17:00"?Sun:Moon;
  return (
    <>
      <div className="slot-label"><Icon size={22}/>{s.facility}</div>
      <h3>{s.start} – {s.end}</h3>
      <div className="week">{days.map((d,i)=><span key={d} className={s.days.includes(i)?"on":""} aria-label={d+(s.days.includes(i)?" scheduled":" off")}>{d}</span>)}</div>
      <p>{s.capacity} seats · {s.gender==="any"?"All genders":s.gender}</p>
      {w && s.active ? (
        membership ? (
          membership.slot === s.id ? (
            <span className="badge Live">Current membership</span>
          ) : (
            <button
              onClick={() =>
                confirm("Transfer your membership if a seat is free?") &&
                send(
                  "/allocations/" + membership.id + "/transfer",
                  {},
                  "post",
                  { window: w.id },
                )
              }
            >
              Request transfer
            </button>
          )
        ) : (
          <button
            onClick={() =>
              send("/allocations", {}, "post", { window: w.id }, key.current)
            }
          >
            {w.waitlist===false?"Apply for a seat":"Apply or join queue"}
          </button>
        )
      ) : (
        <span className="badge">Registration unavailable</span>
      )}
    </>
  );
}
function SessionBoard() {
  const [, tick] = useState(0);
  useEffect(()=>{const t=setInterval(()=>tick(v=>v+1),10000);return ()=>clearInterval(t)},[]);
  const initialScroll = useRef("");
  const sessions = read("/sessions", 20000), slots = read("/slots", 60000);
  const [selected, select] = useState("");
  const [all, expand] = useState(false);
  if (sessions.error || slots.error) return <p role="alert">Could not load the schedule. <button onClick={()=>{sessions.refetch(); slots.refetch()}}>Retry</button></p>;
  if (!sessions.data || !slots.data) return <p>Loading sessions…</p>;
  const list: Row[] = [...sessions.data].sort((a,b)=>a.start.localeCompare(b.start));
  const slotFor = (s:Row) => slots.data.find((x:Row)=>x.id===s.slot);
  const now = Date.now();
  const current = list.find(s=>Date.parse(s.start)<=now && now<Date.parse(s.end));
  const pick = list.find(s=>s.id===selected) || list.find(s=>s.status==="OPEN") ||
    current || list.find(s=>Date.parse(s.start)>now) || list.at(-1);
  const active = list.filter(s=>s.status==="OPEN").length;
  const status = (s:Row) => s.status==="SCHEDULED" ? (Date.parse(s.end)<=now ? "Ended" :
    Date.parse(s.start)-900000<=now ? "Ready" : "Upcoming") : s.status==="OPEN" ? "Live" :
    s.status==="FINAL" ? "Completed" : "Cancelled";
  return <>
    <div className="desk-layout">
      <div className="schedule">
        <div className="row-title"><h3>Today’s sessions</h3><b>{list.length}</b></div>
        <div className="session-list">
          {list.map(s=><button key={s.id} aria-pressed={pick?.id===s.id}
            ref={el=>{if(el && pick?.id===s.id && !selected && initialScroll.current!==s.id && el.parentElement){
              initialScroll.current=s.id;
              el.parentElement.scrollTop=Math.max(0,el.offsetTop-85)}}}
            onClick={()=>{select(s.id);useStore.getState().show("")}}>
            <span><strong>{s.start.slice(11,16)} – {s.end.slice(11,16)}</strong>
              <span>{slotFor(s)?.facility}</span></span>
            <span className={"badge "+status(s)}>{status(s)}</span>
          </button>)}
          {!list.length && <p>No sessions scheduled today.</p>}
        </div>
      </div>
      {pick ? <div className="focus-panel">
        <div className="session-hero">
          <svg viewBox="0 0 300 190" aria-hidden="true">
            <circle cx="204" cy="91" r="67" fill="#ffba69"/>
            <path fill="#86bd96" d="M0 144 70 91 106 112 157 67 201 106 272 40 300 60V190H0Z"/>
            <path fill="#428574" d="M0 155 77 129 139 145 252 87 300 102V190H0Z"/>
            <path fill="#225a50" d="M0 190 91 142 195 153 300 110V190Z"/>
            {[0,1,2,3,4].map(i=><path key={i} d={"M300 "+(131+i*5)+" Q140 147 "+(33+i*45)+" 205"} fill="none" stroke="#ddf6ae" strokeWidth="1.6"/>)}
          </svg>
          <small><Clock3 size={15}/> Session · {status(pick)}</small>
          <h2>{pick.start.slice(11,16)} – {pick.end.slice(11,16)}</h2>
          <div><MapPin size={16}/>{slotFor(pick)?.facility}</div>
          <div><Users size={16}/>{slotFor(pick)?.capacity} seats · {active} live sessions today</div>
        </div>
        <Desk key={pick.id} s={pick}/>
      </div> : <p>Check your assigned schedule below.</p>}
    </div>
    <details className="schedule-more" onToggle={e=>expand(e.currentTarget.open)}>
      <summary>Assigned schedule · {slots.data.length} slots</summary>
      {all && [...slots.data].sort((a,b)=>a.start.localeCompare(b.start)).map(s=>
        <article key={s.id}><strong>{s.start} – {s.end}</strong> · {s.facility} · {s.capacity} seats
        <p>{s.days.map((d:number)=>days[d]).join(" · ")} · {s.active?"Active":"Inactive"}</p></article>)}
    </details>
  </>;
}

function Desk({ s }: { s: Row }) {
  const [camera, toggle] = useState(false),
    [verified, set] = useState<Row>();
  const path = "/sessions/" + s.id;
  const roster = read(path + "/roster", 15000);
  const opens = Date.parse(s.start) - 900000, end = Date.parse(s.end);
  const ready = Date.now() >= opens && Date.now() < end;
  async function scan(data: Row) {
    toggle(false);
    set(await send(path + "/scan", data));
  }
  return (
    <div className="checkin">
      <h3><QrCode size={21}/> Check-in</h3>
      {s.status === "SCHEDULED" && (
        <>
          <p>{ready ? "Open the session to scan student passes or enter a registration number." :
            Date.now()>=end ? "The check-in window has ended." :
            "Check-in opens at "+new Date(opens).toLocaleTimeString("en-GB",{timeZone:"Asia/Kolkata",hour:"2-digit",minute:"2-digit"})+" IST, 15 minutes before the session."}</p>
          <button disabled={!ready} onClick={() => send(path + "/open")}>Open session <ArrowRight size={16}/></button>
        </>
      )}
      {["FINAL","CANCELLED"].includes(s.status) && <p>Check-in is closed for this session.</p>}
      {s.status === "OPEN" && (
        <>
          <button disabled={Date.now()>=end} onClick={() => toggle(!camera)}><ScanLine size={18}/>
            {camera ? "Stop camera" : "Scan QR"}
          </button>{" "}
          <button className="secondary" disabled={Date.now()<end} onClick={() => send(path + "/close")}>
            Finalize after end
          </button>
          {camera && <Camera scan={(token) => scan({ token })} />}
          <details><summary>Manual check-in</summary><Form
            fields="registration reason"
            save={scan}
            label="Manual check-in"
          /></details>
          {verified && (
            <div className="success" role="status"><CircleCheck/>
              {verified.photo && (
                <img
                  width={96}
                  src={verified.photo}
                  referrerPolicy="no-referrer"
                />
              )}
              <h3>
                {verified.name} · {verified.registration} · {verified.event}
              </h3>
            </div>
          )}
        </>
      )}
      <div className="row-title"><h3>Attendance roster</h3>
        <button className="secondary" aria-label="Refresh roster" onClick={()=>roster.refetch()}><RefreshCw size={16}/></button></div>
      {roster.error ? <p role="alert">{failure(roster.error)}</p> : roster.isLoading ? <p>Loading roster…</p> :
        !roster.data?.length ? <div className="empty"><ClipboardCheck size={26}/>No attendance recorded yet</div> :
        roster.data.map((r:Row)=><details key={r.id}><summary>{r.event} · {r.method} · {r.points} points</summary><Facts row={r}/></details>)}
    </div>
  );
}
function Summary({ admin }: { admin: boolean }) {
  const attend = read("/attendance"),
    members = read("/allocations"),
    slots = read("/slots");
  if (attend.error || members.error || slots.error)
    return <p>Unable to load activity.</p>;
  if (!attend.data || !members.data || !slots.data)
    return <p>Loading activity…</p>;
  const active = members.data.filter((m: Row) =>
    ["ACTIVE", "UNDER_REVIEW"].includes(m.status),
  );
  const cap = slots.data
    .filter((s: Row) => s.active)
    .reduce((n: number, s: Row) => n + s.capacity, 0);
  const records = attend.data.record.filter((r: Row) => r.event !== "EXCUSED");
  const present = records.filter((r: Row) => r.event !== "ABSENT");
  const recent:Row[]=[...records].sort((a,b)=>b.scheduled.localeCompare(a.scheduled)).slice(0,5);
  const groups=new Map<string,{capacity:number,booked:number}>();
  if(admin) for(const s of slots.data.filter((s:Row)=>s.active)){
    const g=groups.get(s.facility) || {capacity:0,booked:0};
    g.capacity+=s.capacity;
    g.booked+=active.filter((m:Row)=>m.slot===s.id).length;
    groups.set(s.facility,g);
  }
  return (
    <>
      <div className="stats">
        {Object.entries(
          admin
            ? {
                "Active members": active.length,
                "Seats left": cap - active.length,
                Waiting: members.data.filter(
                  (m: Row) => m.status === "WAITLISTED",
                ).length,
                "Under review": active.filter(
                  (m: Row) => m.status === "UNDER_REVIEW",
                ).length,
                Utilization: cap
                  ? Math.round((100 * active.length) / cap) + "%"
                  : "—",
                "Today’s visits": present.filter(
                  (r: Row) =>
                    r.scheduled.slice(0, 10) ===
                    new Date().toLocaleDateString("sv-SE", {
                      timeZone: "Asia/Kolkata",
                    }),
                ).length,
              }
            : {
                Points: attend.data.ledger.reduce(
                  (n: number, r: Row) => n + r.points,
                  0,
                ),
                Attendance: records.length
                  ? Math.round((100 * present.length) / records.length) + "%"
                  : "—",
                Visits: present.length,
              },
        ).map(([k, v]) => (
          <div key={k}>
            <small>{k==="Points"?<Award size={17}/>:k==="Attendance"||k==="Utilization"?<Activity size={17}/>:k==="Waiting"?<Clock3 size={17}/>:<Users size={17}/>}{k}</small>
            <h2>{v}</h2>
          </div>
        ))}
      </div>
      {admin && groups.size>0 && <section className="capacity">
        <h3>Facility occupancy</h3>
        {[...groups].map(([name,g])=><div key={name}>
          <div className="meter-label"><strong>{name}</strong><span>{g.booked} of {g.capacity} seats</span></div>
          <progress aria-label={name} value={g.booked} max={g.capacity}/>
        </div>)}
      </section>}
      <h3>Memberships</h3>
      <List path="/allocations">
        {(m) => {
          const s = slots.data.find((s: Row) => s.id === m.slot);
          return (
            <>
              <small className={"membership "+m.status}>
                {m.status} {m.position ? " · #" + m.position : ""}
              </small>
              <h3>
                {s?.facility} · {s?.start} – {s?.end}
              </h3>
              {admin ? (
                <Facts row={m} />
              ) : (
                <>
                  {["ACTIVE", "UNDER_REVIEW"].includes(m.status) && (
                    <Pass id={m.id} />
                  )}
                  {["ACTIVE", "UNDER_REVIEW", "WAITLISTED"].includes(
                    m.status,
                  ) && (
                    <button
                      className="cancel"
                      onClick={() =>
                        confirm("Release your seat or queue position?") &&
                        send("/allocations/" + m.id + "/cancel")
                      }
                    >
                      Cancel membership
                    </button>
                  )}
                </>
              )}
            </>
          );
        }}
      </List>
      {!admin && recent.length>0 && <section className="capacity"><h3>Recent attendance</h3>
        {recent.map(r=><div key={r.id} className="meter-label">
          <strong>{new Date(r.scheduled).toLocaleDateString("en-GB",{weekday:"short",day:"numeric",month:"short",timeZone:"Asia/Kolkata"})}</strong>
          <span className={"badge "+r.event}>{r.event}</span><span>{r.points} points</span>
        </div>)}</section>}
    </>
  );
}
function People(){
  const initial={department:"",programme:"",year:"",active:"",sort:"name"};
  const [filters,setFilters]=useState(initial);
  const [query,search]=useState(""),[term,setTerm]=useState("");
  const [page,jump]=useState(0),[size,resize]=useState(25);
  const [panel,open]=useState("Directory");
  const [student,edit]=useState<Row|null>(null);
  const [view,show]=useState<Row|null>(null);
  const [error,alert]=useState("");
  const modal=useRef<HTMLDialogElement>(null);
  const options=read("/students/filters"), photos=read("/students/photos");
  useEffect(()=>{
    const id=setTimeout(()=>{setTerm(query.trim());jump(0)},300);
    return ()=>clearTimeout(id);
  },[query]);
  useEffect(()=>{
    if(student || view) modal.current?.showModal();
    else modal.current?.close();
  },[student,view]);
  const params={...Object.fromEntries(Object.entries(filters).filter(([,v])=>v!=="")),q:term,offset:page*size,limit:size};
  const result=useQuery({queryKey:["/students/directory",params],
    queryFn:async()=>(await api.get("/students/directory",{params})).data});
  const total=result.data?.total??0;
  const pages=Math.max(1,Math.ceil(total/size));
  useEffect(()=>{if(result.data && page>=pages)jump(pages-1)},[page,pages,result.data]);
  function close(){edit(null);show(null);alert("")}
  function reset(){search("");setTerm("");setFilters(initial);jump(0)}
  function filter(key:keyof typeof initial,label:string,values:string[]){
    return <select aria-label={label} value={filters[key]} onChange={e=>{setFilters({...filters,[key]:e.target.value});jump(0)}}>
      {key!=="sort" && <option value="">{label}</option>}
      {values.map(v=><option key={v} value={v}>{key==="active"?(v==="true"?"Active":"Inactive"):key==="year"?"Year "+v:key==="sort"?"Sort by "+(v==="recent"?"newest":v):v}</option>)}
    </select>;
  }
  return <div className="people">
    <div className="people-top">
      <div className="people-tabs">{["Directory","Photo requests","Import"].map(k=>
        <button key={k} aria-pressed={panel===k} onClick={()=>open(k)}>{k}{k==="Photo requests" && photos.data?.length>0?" ("+photos.data.length+")":""}</button>)}</div>
      <button onClick={()=>edit({})}>+ Add student</button>
    </div>
    {panel==="Import"?<Import/>:panel==="Photo requests"?
      <List path="/students/photos">{r=><><Facts row={r}/><Form fields="approve:true|false" save={v=>send("/students/photo/"+r.id,{},"post",v)}/></>}</List>:
      <>
        <div className="people-tools">
          <label className="people-search"><Search size={19}/><input type="search" value={query}
            maxLength={160} aria-label="Find a student" placeholder="Search name, registration number or email" onChange={e=>search(e.target.value)}/></label>
          {filter("sort","Sort students",["name","registration","year","recent"])}
          <div className="people-filters">
            {filter("department","All departments",options.data?.department??[])}
            {filter("programme","All programmes",options.data?.programme??[])}
            {filter("year","All years",[...(options.data?.year??[])].sort((a,b)=>Number(a)-Number(b)))}
            {filter("active","All statuses",["true","false"])}
            <button className="secondary" onClick={reset}>Reset</button>
          </div>
        </div>
        {options.error && <p role="alert">Filters unavailable. <button onClick={()=>options.refetch()}>Retry</button></p>}
        {result.error?<p role="alert">Unable to load students. <button onClick={()=>result.refetch()}>Retry</button></p>:
        result.isLoading || query.trim()!==term?<p role="status">Searching students…</p>:
        <>
          <div className="people-count"><strong role="status">{total? (page*size+1)+"–"+Math.min(total,(page+1)*size)+" of "+total:"0"} {total===1?"student":"students"}</strong>
          <label>Rows<select value={size} onChange={e=>{resize(+e.target.value);jump(0)}}>{[10,25,50,100].map(n=><option key={n}>{n}</option>)}</select></label></div>
          {!total?<div className="empty"><Users/>No students found<button className="secondary" onClick={reset}>Clear filters</button></div>:
          <div className="directory">
            <div className="person headings"><small>Student</small><small>Registration</small><small>Course</small><small>Status</small><small>Action</small></div>
            {result.data.items.map((s:Row)=><div className="person" key={s.id}>
              <button className="person-name" onClick={()=>show(s)}><span>{s.name.slice(0,1).toUpperCase()}</span>
                <strong>{s.name}<span title={s.email}>{s.email}</span></strong></button>
              <span>{s.registration}</span>
              <span>{s.department} · {s.programme}<span>Year {s.year} · Sem {s.semester}</span></span>
              <span className={s.active?"badge ACTIVE":"badge"}>{s.active?"Active":"Inactive"}</span>
              <button aria-label={"Edit "+s.name} className="secondary" onClick={()=>edit(s)}>Edit</button>
            </div>)}
          </div>}
          {pages>1 && <div className="paging">
            <button className="secondary" disabled={!page} onClick={()=>jump(page-1)}>Previous</button>
            <label>Page <input key={page} type="number" min={1} max={pages} defaultValue={page+1}
              onKeyDown={e=>{if(e.key==="Enter")e.currentTarget.blur()}}
              onBlur={e=>{const n=Number(e.target.value);if(Number.isInteger(n)&&n>=1&&n<=pages)jump(n-1);else e.target.value=String(page+1)}}/> of {pages}</label>
            <button className="secondary" disabled={page+1>=pages} onClick={()=>jump(page+1)}>Next</button>
          </div>}
        </>}
      </>}
    <dialog ref={modal} aria-labelledby="person-title" onCancel={close}>
      <div className="people-top"><h3 id="person-title">{view?"Student profile":student?.id?"Edit student":"Add student"}</h3>
        <button className="secondary" onClick={close}>Close</button></div>
      {view && <><Facts row={view}/><button onClick={()=>{edit(view);show(null)}}>Edit student</button></>}
      {student && <>
        {student.id && <p>{student.email}</p>}
        <Form profile key={student.id??"new"} initial={student}
          fields={"name "+(student.id?"":"email:email ")+"registration department programme year:number semester:number gender active:checkbox"}
          label={student.id?"Save changes":"Add student"} save={async v=>{
            if(student.id)v.email=student.email;
            const saved=await send(student.id?"/students/"+student.id:"/students",v,student.id?"patch":"post");
            if(!saved){alert(useStore.getState().message);return}
            if(!student.id){open("Directory");reset();search(saved.registration)}
            close();
          }}/>
        {error && <p role="alert">{error}</p>}
      </>}
    </dialog>
  </div>
}

function Import() {
  const [batch, set] = useState<Row>(),
    [result, show] = useState<Row>();
  return (
    <article>
      <h3>Import CSV or Excel</h3>
      <p>
        Use columns registration, name, email, department, programme, year,
        semester and gender.
      </p>
      <input
        type="file"
        accept=".xlsx,.csv"
        onChange={async (e) => {
          const f = e.target.files?.[0];
          if (!f) return;
          set(undefined);
          show(undefined);
          const excel = f.name.endsWith(".xlsx");
          const content = excel
            ? btoa(
                Array.from(new Uint8Array(await f.arrayBuffer()), (b) =>
                  String.fromCharCode(b),
                ).join(""),
              )
            : await f.text();
          set({ excel, content });
        }}
      />
      {batch && (
        <button
          onClick={async () => show(await send("/students/import", batch))}
        >
          Preview
        </button>
      )}
      {result && (
        <>
          <pre>{JSON.stringify(result, null, 2)}</pre>
          {!result.imported && !Object.keys(result.errors).length && (
            <button
              onClick={async () =>
                show(await send("/students/import", { ...batch, commit: true }))
              }
            >
              Import
            </button>
          )}
        </>
      )}
    </article>
  );
}
function Facilities() {
  const gyms=read("/gyms/manage"), slots=read("/slots"), users=read("/users");
  const [expanded, setExpanded]=useState("");
  const [adding, setAdding]=useState(false);
  const [deleting,setDeleting]=useState("");
  async function remove(g:Row,items:Row[],s?:Row){
    const path=s?"/slots/"+s.id:"/gyms/"+g.id;
    const label=s?g.name+" · "+s.start+" – "+s.end:g.name+" and its "+items.length+" training slots";
    if(!confirm("Delete "+label+"?\n\nThis removes it from Facilities and booking. Historical records are kept. You cannot undo this here."))return;
    setDeleting(path);
    try {
      const result=await send(path,{},"delete");
      if(result){
        useStore.getState().show(s?"Training slot deleted":"Gym deleted");
        if(!s)setExpanded("");
      }
    }finally{setDeleting("")}
  }
  if(gyms.error || slots.error || users.error) return <p role="alert">Unable to load facilities. Refresh to try again.</p>;
  if(!gyms.data || !slots.data || !users.data) return <p>Loading facilities…</p>;
  const trainers:Row[]=users.data.filter((u:Row)=>u.active && (u.role==="TRAINER" || u.dual_role));
  const emails=(ids:string[]=[])=>ids.map(id=>users.data.find((u:Row)=>u.id===id)?.email || "Unavailable account").join(", ");
  return <>
    <datalist id="trainer-emails">{trainers.map(t=><option key={t.id} value={t.email}/>)}</datalist>
    <div className="gym-tools">
      <p>Select a gym to view its training slots.</p>
      <button onClick={()=>setAdding(!adding)} aria-expanded={adding}>{adding?"Cancel":"+ Add a gym"}</button>
    </div>
    {adding && <article><h3>Add a gym</h3><FacilityEditor trainers={trainers} done={id=>{setAdding(false); setExpanded(id)}}/></article>}
    {!gyms.data.length && !adding && <div className="empty"><Dumbbell/>Add your first gym to start scheduling.</div>}
    {gyms.data.map((g:Row)=>{
      const items:Row[]=slots.data.filter((s:Row)=>s.gym===g.id).sort((a:Row,b:Row)=>a.start.localeCompare(b.start));
      const open=expanded===g.id;
      return <article className="gym-card" key={g.id}>
        <div className="gym-heading">
        <button className="gym-toggle" aria-expanded={open} onClick={()=>setExpanded(open?"":g.id)}>
          <span className="facility-icon"><Dumbbell/></span>
          <span className="gym-summary">
            <strong>{g.name}</strong>
            <span><MapPin size={15}/>{g.location} · {g.opens} – {g.closes} · {g.active?"Active":"Inactive"}</span>
            <span><UserRound size={15}/>Trainer · {emails(g.trainers) || "Unassigned"}</span>
          </span>
          <span className="gym-count">{items.length} training {items.length===1?"slot":"slots"} <span aria-hidden="true">{open?"−":"+"}</span></span>
        </button>
        <button className="delete-facility" disabled={!!deleting} aria-label={"Delete gym "+g.name} onClick={()=>remove(g,items)}>
          <Trash2 size={16}/>{deleting==="/gyms/"+g.id?"Deleting…":"Delete gym"}
        </button>
        </div>
        {open && <div className="gym-body">
          <p>{g.days.map((d:number)=>days[d]).join(" · ")}{g.closures.length>0 && " | Closed on "+g.closures.join(", ")}</p>
          <details><summary>Edit gym & trainers</summary>
            <FacilityEditor key={JSON.stringify(g)} initial={g} trainers={trainers} done={()=>{}}/>
          </details>
          <div className="gym-tools"><h3>Training slots</h3><small>IST</small></div>
          <details><summary>+ Add a slot</summary>
            <FacilityEditor gym={g} trainers={trainers} done={()=>{}}/>
          </details>
          {!items.length && <p>No training slots yet.</p>}
          {items.map(s=><details key={s.id} className="slot-row">
            <summary><strong>{s.start} – {s.end}</strong> · {s.capacity} seats · {s.gender==="any"?"All genders":s.gender} · {s.active?"Active":"Inactive"}</summary>
            <p>{s.days.map((d:number)=>days[d]).join(" · ")}</p>
            <p>Trainers · {emails(s.trainers)||"Unassigned"}</p>
            <details><summary>Edit slot</summary>
              <FacilityEditor key={JSON.stringify(s)} gym={g} initial={s} trainers={trainers} done={()=>{}}/>
            </details>
            <details className="refs"><summary>Slot ID for registration</summary>{s.id}</details>
            <button className="delete-facility" disabled={!!deleting} aria-label={"Delete slot "+s.start+" – "+s.end} onClick={()=>remove(g,items,s)}>
              <Trash2 size={16}/>{deleting==="/slots/"+s.id?"Deleting…":"Delete slot"}
            </button>
          </details>)}
          <details className="refs"><summary>Gym ID</summary>{g.id}</details>
        </div>}
      </article>;
    })}
  </>;
}

function FacilityEditor({gym, initial={}, trainers, done}:{gym?:Row;initial?:Row;trainers:Row[];done:(id:string)=>void}) {
  const [error,setError]=useState("");
  const [busy,setBusy]=useState(false);
  const inherited:string[]=gym?.trainers || [];
  const existing:string[]=(initial.trainers || []).filter((id:string)=>!inherited.includes(id));
  const names=existing.map(id=>trainers.find(t=>t.id===id)?.email || "Unavailable account");
  const field=(name:string,type="text",fallback="")=><label>{name}<input name={name} type={type} defaultValue={initial[name]??fallback} required min={type==="number"?1:undefined}/></label>;
  return <form className="facility-editor" onSubmit={async e=>{
    e.preventDefault();
    const form=e.currentTarget, values=new FormData(form);
    const value=(key:string)=>String(values.get(key)??"").trim();
    const split=(key:string)=>value(key).split(",").map(v=>v.trim()).filter(Boolean);
    const ids=split("emails").map(email=>trainers.find(t=>t.email.toLowerCase()===email.toLowerCase())?.id);
    if(ids.some(id=>!id)) return setError("Choose an active trainer email. A Super Admin can add trainers in Accounts.");
    const selected=values.getAll("day").map(Number);
    if(!selected.length) return setError("Choose at least one training day.");
    const data={days:selected,active:values.has("active"),trainers:ids,...(gym?
      {gym:gym.id,start:value("start"),end:value("end"),capacity:Number(value("capacity")),gender:value("gender")}:
      {name:value("name"),location:value("location"),opens:value("opens"),closes:value("closes"),closures:split("closures")})};
    setBusy(true);setError("");
    try {
      const saved=await send((gym?"/slots":"/gyms")+(initial.id?"/"+initial.id:""),data,initial.id?"put":"post");
      if(!saved) return setError(useStore.getState().message);
      if(!initial.id) form.reset();
      const panel=form.closest("details");
      if(panel) panel.open=false;
      done(saved.id);
    } finally {setBusy(false)}
  }}>
    {gym?<>{field("start","time")}{field("end","time")}{field("capacity","number","30")}{field("gender","text","any")}</>:
      <>{field("name")}{field("location")}{field("opens","time")}{field("closes","time")}</>}
    <label className="wide">{gym?"Additional trainer emails":"Trainer email"}
      <input type="email" multiple name="emails" list="trainer-emails" defaultValue={names.join(", ")} placeholder="Choose a trainer or enter their university email"/>
    </label>
    <p className="wide">{gym?"Gym trainers are included automatically.":"Applies to all existing and future slots at this gym."} Separate multiple emails with commas.</p>
    <div className="wide weekdays">{days.map((day,i)=><label key={day}><input type="checkbox" name="day" value={i}
      disabled={!!gym && !gym.days.includes(i)} defaultChecked={(initial.days??gym?.days??[0,1,2,3,4,5]).includes(i)}/>{day}</label>)}</div>
    {!gym && <label>Closures<input name="closures" defaultValue={initial.closures?.join(", ")} placeholder="YYYY-MM-DD, YYYY-MM-DD"/></label>}
    <label className="enabled"><input name="active" type="checkbox" defaultChecked={initial.active??true}/>Active</label>
    {error && <p className="wide" role="alert">{error}</p>}
    <button disabled={busy}>{busy?"Saving…":initial.id?"Save changes":gym?"Add slot":"Add gym"}</button>
  </form>;
}

function RegistrationPage(){
  const gyms=read("/gyms"),slots=read("/slots"),windows=read("/windows",30000),members=read("/allocations");
  const students=useQuery({queryKey:["/students","registration"],queryFn:async()=>{
    const all:Row[]=[];
    for(;;){
      const page=(await api.get("/students",{params:{limit:500,offset:all.length}})).data;
      all.push(...page);
      if(page.length<500)return all;
    }
  }});
  const queries=[gyms,slots,windows,members,students];
  if(queries.some(q=>q.isLoading))return <p>Loading registrations…</p>;
  if(queries.some(q=>q.error))return <p role="alert">Unable to load registration data. <button onClick={()=>queries.forEach(q=>q.refetch())}>Retry</button></p>;
  return <Registration gyms={gyms.data} slots={slots.data} windows={windows.data} members={members.data} students={students.data??[]}
    post={async(path,data)=>{
      try{
        const result=await api.post(path,data);
        if(path.startsWith("/windows")){
          await qc.invalidateQueries({queryKey:["/windows"]});
          useStore.getState().show(path.endsWith("close")?"Registration closed":"Registration saved");
        }
        return result.data;
      }catch(e){throw new Error(failure(e))}
    }}/>;
}
function Panel({
  page,
  admin,
  student,
}: {
  page: string;
  admin: boolean;
  student: boolean;
}) {
  const form = (
    path: string,
    fields: string,
    params = false,
    initial?: Row,
    method = "post",
    label = "Save",
  ) => (
    <Form
      fields={fields}
      initial={initial}
      label={label}
      save={(x) => send(path, params ? {} : x, method, params ? x : {})}
    />
  );
  const facts = (path: string, part?: string) => (
    <List path={path} part={part}>
      {(r) => <Facts row={r} />}
    </List>
  );

  switch (page) {
    case "Overview":
      return <Summary admin={admin} />;
    case "Profile":
      return <Profile />;
    case "Find a slot":
      return <SlotFinder/>;
    case "Trainer desk":
      return <SessionBoard />;
    case "Attendance":
      return (
        <>
          <List path="/attendance" part="record">
            {(r) => (
              <>
                <Facts row={r} />
                {admin && (
                  <details>
                    <summary>Correct attendance</summary>
                    {form(
                      "/attendance/" + r.id + "/correct",
                      "event:PRESENT|GRACE|LATE|ABSENT|EXCUSED reason",
                      true,
                    )}
                  </details>
                )}
              </>
            )}
          </List>
          <h3>Point transactions</h3>
          {facts("/attendance", "ledger")}
        </>
      );
    case "Leave":
      return (
        <>
          {student && form("/leave", "day:date reason", true)}
          <List path="/attendance" part="leave">
            {(r) => (
              <>
                <Facts row={r} />
                {admin &&
                  r.status === "PENDING" &&
                  form("/leave/" + r.id, "approve:true|false", true)}
              </>
            )}
          </List>
        </>
      );
    case "Reviews":
      return (
        <>
          {admin && (
            <button onClick={() => send("/reviews/evaluate")}>
              Evaluate memberships
            </button>
          )}
          <List path="/reviews">
            {(r) => (
              <>
                <Facts row={r} />
                {["OPEN", "APPEALED"].includes(r.status) &&
                  (admin
                    ? form(
                        "/reviews/" + r.id + "/decision",
                        "retain:true|false reason",
                        true,
                      )
                    : r.status === "OPEN" &&
                      form("/reviews/" + r.id + "/appeal", "reason", true))}
              </>
            )}
          </List>
        </>
      );
    case "Inbox":
      return (
        <>
          {admin && <AnnouncementEditor />}
          <h3>Announcements</h3>
          <List path="/announcements">{r => <>
            <small>{new Date(r.created).toLocaleString("en-GB", {dateStyle:"medium", timeStyle:"short", timeZone:"Asia/Kolkata"})} IST</small>
            <div className="announcement-body">{r.message}</div>
          </>}</List>
          <h3>Personal alerts</h3>
          <List path="/notifications">
            {(r) => (
              <>
                {r.message}{" "}
                {!r.read && (
                  <button
                    onClick={() => send("/notifications/" + r.id, {}, "patch")}
                  >
                    Mark read
                  </button>
                )}
              </>
            )}
          </List>
        </>
      );
    case "Complaints":
      return (
        <>
          {!admin &&
            form(
              "/complaints",
              "category priority:NORMAL|HIGH|LOW description",
            )}
          <List path="/complaints">
            {(r) => (
              <>
                <Facts row={r} />
                {r.comments.map((c: Row) => (
                  <p key={c.id}>
                    {c.status} {c.message}
                  </p>
                ))}
                {form(
                  "/complaints/" + r.id + "/comments",
                  "message",
                  false,
                  {},
                  "post",
                  "Reply",
                )}
                {admin
                  ? form(
                      "/complaints/" + r.id,
                      "status:UNDER_REVIEW|IN_PROGRESS|RESOLVED|CLOSED|REJECTED staff? reason",
                      true,
                      {},
                      "patch",
                    )
                  : form(
                      "/complaints/" + r.id + "/feedback",
                      "rating:5|4|3|2|1",
                      true,
                    )}
              </>
            )}
          </List>
        </>
      );
    case "Facilities":
      return <Facilities/>;
    case "Booking registration":
      return <RegistrationPage/>;
    case "People":
      return <People/>;
    case "Accounts":
      return (
        <>
          {form(
            "/users",
            "email:email role:STUDENT|TRAINER|ADMIN|SUPER_ADMIN active:checkbox",
          )}
          {facts("/users")}
        </>
      );
    case "Policy":
      return <Policy />;
    case "Reports":
      return (
        <>
          {form(
            "/reports",
            "kind:roster|waiting|revoked|utilization|attendance|punctuality|points|low-score|trainer|peak|complaints|audit start:date? end:date? gym? slot? department?",
          )}
          <List path="/reports" interval={10000}>
            {(r) => (
              <>
                <Facts row={r} />
                {r.status === "READY" && (
                  <>
                    <a className="btn" href={"/api/reports/" + r.id}>
                      CSV
                    </a>{" "}
                    <a
                      className="btn"
                      href={"/api/reports/" + r.id + "?excel=true"}
                    >
                      Excel
                    </a>
                  </>
                )}
              </>
            )}
          </List>
        </>
      );
  }
}
function Profile() {
  const p = read("/students/me");
  return p.data ? (
    <>
      <article>
        <div className="profile-top">
          {p.data.photo ? <img width={74} height={74} alt="" src={p.data.photo} /> :
            <span>{p.data.name?.slice(0,1).toUpperCase()}</span>}
          <div><small>Student · {p.data.registration}</small><h3>{p.data.name}</h3>{p.data.email}</div>
        </div>
        <Facts row={Object.fromEntries(Object.entries(p.data).filter(([k])=>!["email","registration","name"].includes(k)))}/>
      </article>
      <Form fields="phone" label="Update phone" initial={p.data} save={(v) => send("/students/me", {}, "patch", v)} />
      <Form
        fields="url:url"
        label="Request photo change"
        save={(v) => send("/students/photo", {}, "post", v)}
      />
    </>
  ) : (
    <p>{p.error ? failure(p.error) : "Loading…"}</p>
  );
}
function Policy() {
  const p = read("/policy");
  return p.data ? (
    <>
      <p>
        Cutoff and grace are minutes from start. Threshold is average points per
        eligible session.
      </p>
      <Form
        fields="PRESENT:number GRACE:number LATE:number ABSENT:number cutoff:number grace:number minimum:number days:number threshold:number appeal_days:number"
        initial={p.data}
        save={(v) => send("/policy", v)}
      />
    </>
  ) : (
    <p>Loading policy…</p>
  );
}
function Enrollment({email}: {email: string}) {
  const [error, setError] = useState("");
  return <main><section className="enroll">
    <Brand />
    <small className="progress-step">Step 2 of 2 · Student registration</small>
    <h1>Complete your profile</h1>
    <p>Signed in as <strong>{email}</strong>. Enter your details as shown on your university record.</p>
    <Form profile fields="name registration department programme year semester gender"
      label="Save and open dashboard" save={async values => {
        setError("");
        try {
          await api.post("/students/me", values);
          location.replace("/");
        } catch (e) { setError(failure(e)); }
      }} />
    {error && <p role="alert">{error}</p>}
    <button onClick={async () => {await api.post("/auth/logout"); location.assign("/");}}>Sign out</button>
  </section></main>;
}

function App() {
  const { user, setUser, message, show } = useStore();
  const q = read("/auth/me");
  useEffect(() => {
    if (q.data) setUser(q.data);
  }, [q.data]);
  const [tab, set] = useState("");
  const profile = useQuery({
    queryKey: ["/students/me", user?.id],
    enabled: user?.role === "STUDENT",
    queryFn: async () => (await api.get("/students/me")).data,
  });
  if (q.isLoading) return <main>Opening GymSlot…</main>;
  if (!user)
    return (
      <Routes>
        <Route path="*" element={<Public />} />
      </Routes>
    );
  const student = user.role === "STUDENT",
    admin = user.role.endsWith("ADMIN");
  if (student && profile.isLoading) return <main>Loading your profile…</main>;
  if (student && axios.isAxiosError(profile.error) && profile.error.response?.status === 404)
    return <Enrollment email={user.email} />;
  const tabs = [
    ...(student
      ? ["Overview", "Find a slot", "Attendance", "Leave", "Reviews", "Profile"]
      : admin
        ? [
            "Overview",
            "People",
            "Facilities",
            "Booking registration",
            "Policy",
            "Attendance",
            "Leave",
            "Reviews",
            "Reports",
            ...(user.role === "SUPER_ADMIN" ? ["Accounts"] : []),
          ]
        : ["Trainer desk"]),
    "Inbox",
    "Complaints",
  ];
  const page = tab || tabs[0];
  const icons: Record<string, typeof Dumbbell> = {
    Overview:LayoutDashboard, People:Users, Facilities:Dumbbell, "Booking registration":CalendarClock,
    Policy:SlidersHorizontal, Attendance:ClipboardCheck, Leave:CalendarDays, Reviews:Activity,
    Reports:ChartColumn, Accounts:ShieldCheck, Inbox, Complaints:MessageSquare,
    "Trainer desk":ScanLine, "Find a slot":Ticket, Profile:UserRound,
  };
  return (
    <div className="portal">
      <header>
        <Brand />
        <div className="identity"><UserRound size={18}/><span>{user.email}</span></div>
        {user.dual_role && (
          <button onClick={async () => {
            try {
              await api.post("/auth/role", {}, {params: {role: admin ? "TRAINER" : "SUPER_ADMIN"}});
              location.replace("/");
            } catch (e) { show(failure(e)); }
          }}>
            <Repeat2 size={16}/>{admin ? "Switch to Trainer" : "Switch to Super Admin"}
          </button>
        )}
        <button
          onClick={async () => {
            await api.post("/auth/logout");
            location.assign("/");
          }}
        >
          <LogOut size={16} /> Sign out
        </button>
      </header>
      <main>
        <nav className="tabs" aria-label="Dashboard">
          <small>Workspace</small>
          {tabs.map((n) => {
            const Icon=icons[n] || Activity;
            return (
            <button
              key={n}
              aria-current={page===n?"page":undefined}
              className={page === n ? "selected" : ""}
              onClick={() => {
                set(n);
                show("");
              }}
            >
              <Icon size={18}/>{n}
            </button>
          )})}
        </nav>
        <section className="sheet">
          <small>SRM UNIVERSITY-AP / {user.role.replace("_"," ")}</small>
          <div className="page-title"><h2>{page}</h2>
            <span><CalendarDays size={16}/>{new Date().toLocaleDateString("en-GB",{weekday:"short",day:"numeric",month:"short",timeZone:"Asia/Kolkata"})} · IST</span>
          </div>
          {message && (
            <button role="status" className="toast" onClick={() => show("")}>
              {message} ×
            </button>
          )}
          <Panel key={page} page={page} student={student} admin={admin} />
        </section>
      </main>
    </div>
  );
}
createRoot(document.getElementById("root")!).render(
  <QueryClientProvider client={qc}>
    <BrowserRouter>
      <App />
    </BrowserRouter>
  </QueryClientProvider>,
);
