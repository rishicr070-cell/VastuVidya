import {useEffect, useState, type FormEvent, type ReactNode} from 'react'
import {createRoot} from 'react-dom/client'
import {
  ArrowDown, ArrowLeft, ArrowRight, ArrowUpRight, BarChart3, BookOpenText, ChevronDown, ChevronLeft, ChevronRight,
  Compass, Droplet, ExternalLink, Filter, GitBranch, Landmark, Layers, MapPin,
  Menu, Search, Settings2, ShieldCheck, Sparkles, X,
} from 'lucide-react'
import {api, dateLabel, imageFor, type Detail, type Evidence, type FilterKey, type Insight, type Meta, type Site, type SiteDetail, type Structure} from './api'
import {Workspace} from './workspace'
import './style.css'

const links = [
  ['/', 'Explore atlas', Compass],
  ['/sites', 'Heritage sites', MapPin],
  ['/timeline', 'Restoration timeline', GitBranch],
  ['/insights', 'Data insights', BarChart3],
] as const
const kinds = [
  ['All structures',''],['Stepwells','1,2'],['Tanks & reservoirs','3,4,5,6,7'],['Canals','8'],['Drainage','13'],
] as const
type Route = {path:string; params:URLSearchParams}
function currentRoute(): Route {
  const [path, params] = (location.hash.slice(1) || '/').split('?')
  return {path, params: new URLSearchParams(params)}
}
function navigate(path: string, params?: URLSearchParams) {
  location.hash = path + (params?.size ? '?' + params.toString() : '')
}
function Brand() {
  return <a href="#/" className="brand"><span className="brand-mark"><Landmark size={22}/></span><span><strong>VastuVidya</strong><small>WATER HERITAGE ATLAS</small></span></a>
}
function App() {
  const [route,setRoute] = useState(currentRoute)
  const [meta,setMeta] = useState<Meta|null>(null)
  const [failure,setFailure] = useState('')
  const [menu,setMenu] = useState(false)
  const [topSearch,setTopSearch] = useState('')
  useEffect(() => {
    let previous = location.hash.split('?')[0]
    const handle = () => {
      setRoute(currentRoute()); setMenu(false)
      const next = location.hash.split('?')[0]
      if (previous !== next) window.scrollTo(0,0)
      previous = next
    }
    addEventListener('hashchange',handle)
    return () => removeEventListener('hashchange',handle)
  }, [])
  const refreshMeta = () => api<Meta>('/meta').then(setMeta).catch(error => setFailure(error.message))
  useEffect(() => { void refreshMeta() }, [])
  const title = route.path.startsWith('/structure/') ? 'Structure record' : route.path.startsWith('/site/') ? 'Site record'
    : route.path.startsWith('/workspace') ? 'Editor workspace' : links.find(([path])=>path===route.path)?.[1] || 'Explore atlas'
  function quickSearch(event:FormEvent) {
    event.preventDefault()
    if(topSearch.trim()) {
      navigate('/',new URLSearchParams({q:topSearch.trim()}))
      requestAnimationFrame(() => document.querySelector('#collection')?.scrollIntoView())
    }
  }
  return <div className="shell">
    {menu && <button className="mobile-shade" aria-label="Close menu" onClick={()=>setMenu(false)}/>}
    <aside className={menu ? 'sidebar open' : 'sidebar'}>
      <Brand/><div className="nav-label">DISCOVER</div>
      <nav aria-label="Atlas navigation">{links.map(([path,label,Icon])=><a key={path} href={'#'+path} className={route.path===path ? 'current' : ''} aria-current={route.path===path ? 'page' : undefined}><Icon size={18}/>{label}</a>)}</nav>
      <div className="sidebar-bottom"><div className="sidebar-note"><span><BookOpenText size={17}/></span><div><strong>Research collection</strong><small>Indian subcontinent</small></div></div>
      <a href="#/workspace" className={route.path.startsWith('/workspace') ? 'workspace-link current' : 'workspace-link'}><Settings2 size={17}/> Editor workspace</a></div>
    </aside>
    <main className="main">
      <header className="top"><div className="crumb"><button className="mobile-menu icon-button" onClick={()=>setMenu(!menu)} aria-label="Open navigation"><Menu size={22}/></button><span>Atlas</span><ChevronRight size={14}/><strong>{title}</strong></div>
      <form role="search" onSubmit={quickSearch} className="top-search"><Search size={17}/><input aria-label="Search the atlas" placeholder="Search the atlas" value={topSearch} onChange={e=>setTopSearch(e.target.value)}/><button aria-label="Run search" type="submit"><ArrowRight size={16}/></button></form></header>
      {failure && <div className="page"><Message title="The atlas is unavailable" detail={failure}><button className="button primary" onClick={()=>{setFailure('');void refreshMeta()}}>Try again</button></Message></div>}
      {!failure && <>
        {route.path==='/' && <Explore meta={meta} params={route.params}/>}
        {route.path==='/sites' && <Sites/>}
        {route.path.startsWith('/site/') && <SiteRecord id={route.path.split('/')[2]}/>}
        {route.path.startsWith('/structure/') && <Record id={route.path.split('/')[2]}/>}
        {route.path==='/timeline' && <TimelinePage/>}
        {route.path==='/insights' && <Insights meta={meta}/>}
        {route.path==='/workspace' && <Workspace meta={meta} onChange={refreshMeta}/>}
      </>}
      <footer className="footer">VastuVidya <span>Historical water engineering and settlement design</span></footer>
    </main>
  </div>
}
function Message({title,detail,children}:{title:string;detail?:string;children?:ReactNode}) {
  return <div className="message" role="status"><Compass size={26}/><h3>{title}</h3>{detail&&<p>{detail}</p>}{children}</div>
}
function useLoad<T>(path:string) {
  const [state,setState] = useState<{data:T|null;error:string;busy:boolean}>({data:null,error:'',busy:true})
  useEffect(() => {
    const controller = new AbortController()
    setState({data:null,error:'',busy:true})
    api<T>(path,{signal:controller.signal}).then(data=>setState({data,error:'',busy:false}))
      .catch(error=>{if(error.name!=='AbortError')setState({data:null,error:error.message,busy:false})})
    return () => controller.abort()
  },[path])
  return state
}
function useCatalogue(params:URLSearchParams) {
  return useLoad<{items:Structure[];total:number}>(`/structures?${params}`)
}
function Explore({meta,params}:{meta:Meta|null;params:URLSearchParams}) {
  const [input,setInput] = useState(params.get('q') || '')
  const [advanced,setAdvanced] = useState(false)
  const [offset,setOffset] = useState(0)
  const [category,setCategory] = useState('')
  const [filters,setFilters] = useState<Record<string,string>>({})
  const [sort,setSort] = useState('featured')
  const [mode,setMode] = useState('semantic')
  const q=params.get('q') || ''
  useEffect(()=>{setInput(q);setOffset(0)},[q])
  const query=new URLSearchParams({limit:'9',offset:String(offset),sort,mode,...(q ? {q} : {})})
  for (const [key,value] of Object.entries(filters)) if (value) query.set(key,value)
  if(category && !filters.kind) query.set('kinds',category)
  const results=useCatalogue(query)
  const search = (value:string) => {
    setInput(value)
    const target=new URLSearchParams()
    if (value.trim()) target.set('q',value.trim())
    navigate('/',target)
    requestAnimationFrame(()=>document.getElementById('collection')?.scrollIntoView({behavior:'smooth'}))
  }
  const activeFilters = Object.values(filters).filter(Boolean).length
  const stats = [
    [Landmark,meta?.counts.water_structure,'Water structures'],
    [MapPin,meta?.counts.site,'Heritage sites'],
    [Layers,meta?.counts.civilization_period,'Historical periods'],
    [BookOpenText,meta?.counts.publication,'Source publications'],
  ] as const
  return <div className="page explore">
    <section className="hero">
      <div className="hero-body">
        <div className="hero-label"><span/> THE WATER HERITAGE ATLAS</div>
        <h1>Water shaped<br/> <em>civilization.</em></h1>
        <p>Explore the stepwells, reservoirs, and water systems that sustained the Indian subcontinent.</p>
        <form className="hero-search" role="search" onSubmit={event=>{event.preventDefault();search(input)}}>
          <Search size={20}/><input value={input} onChange={e=>setInput(e.target.value)} aria-label="Search heritage structures" placeholder="Search places, structures, or ask a question"/><button type="submit">Explore <ArrowRight size={16}/></button>
        </form>
        <div className="examples"><span>Try</span>{['Rani ki Vav','Harappan drainage','Sandstone stepwells'].map(label=><button key={label} onClick={()=>search(label)}>{label}</button>)}</div>
      </div>
      <span className="hero-caption"><MapPin size={13}/> Stepwell architecture · Rajasthan <span>Illustration</span></span>
    </section>
    <div className="stats" aria-label="Catalogue totals">{stats.map(([Icon,n,label])=><div className="stat" key={label}><span className="stat-icon"><Icon size={21}/></span><div><strong>{n?.toLocaleString() ?? '–'}</strong><span>{label}</span></div></div>)}</div>
    <section className="collection" id="collection">
      <div className="section-head"><div><span className="eyebrow"><Compass size={15}/> THE COLLECTION</span><h2>{q ? 'Search the collection' : 'Explore water structures'}</h2><p>{q ? `Results for “${q}”` : 'Browse the engineering works that carried, stored, and conserved water.'}</p></div>
      <button className={'button filter-button'+(advanced?' active':'')} onClick={()=>setAdvanced(!advanced)} aria-expanded={advanced}><Filter size={17}/> Filters{activeFilters>0&&<b>{activeFilters}</b>}</button></div>
      {advanced&&meta&&<div className="advanced">{([
        ['place','Region','places'],['period','Period','periods'],['kind','Structure type','types'],['material','Material','materials'],['source','Water source','sources'],
      ] as [string,string,FilterKey][]).map(([key,label,bucket])=><label key={key}>{label}<select value={filters[key]||''} onChange={e=>{setOffset(0);if(key==='kind')setCategory('');setFilters({...filters,[key]:e.target.value})}}><option value="">Any {label.toLowerCase()}</option>{meta.filters[bucket].map(option=><option key={option.id} value={option.id}>{option.label}</option>)}</select></label>)}
      <button className="text-button" onClick={()=>{setFilters({});setOffset(0)}}>Clear filters</button></div>}
      <div className="collection-tools">
        <div className="chips" aria-label="Structure categories">{kinds.map(([label,key])=><button key={label} aria-pressed={category===key} className={category===key?'chosen':''} onClick={()=>{setOffset(0);setCategory(key);setFilters({...filters,kind:''})}}>{label}</button>)}</div>
        <div className="select-wrap"><select aria-label="Sort structures" value={sort} onChange={e=>{setSort(e.target.value);setOffset(0)}}><option value="featured">{q?'Relevance':'Featured'}</option><option value="oldest">Oldest first</option><option value="name">Name A–Z</option></select><ChevronDown size={14}/></div>
      </div>
      {(q||advanced)&&<div className="result-meta"><span>{results.data?.total ?? '…'} {results.data?.total===1?'structure':'structures'}{q&&' found'}</span>{q&&<div className="segmented" aria-label="Search mode"><button className={mode==='semantic'?'selected':''} onClick={()=>{setMode('semantic');setOffset(0)}}><Sparkles size={14}/> Smart search</button><button className={mode==='keyword'?'selected':''} onClick={()=>{setMode('keyword');setOffset(0)}}>Keyword</button><button onClick={()=>search('')} aria-label="Clear search"><X size={16}/></button></div>}</div>}
      {results.error&&<Message title="Couldn’t load structures" detail={results.error}><button className="button" onClick={()=>window.location.reload()}>Retry</button></Message>}
      {results.busy&&<div className="cards loading" aria-label="Loading structures"><div/><div/><div/></div>}
      {results.data?.items.length===0&&<Message title="No matching structures" detail="Try another search or clear some filters."><button className="button" onClick={()=>{setFilters({});setCategory('');setOffset(0);search('')}}>Clear search and filters</button></Message>}
      {results.data&&<div className="cards">{results.data.items.map(row=><StructureCard row={row} key={row.structure_id}/>)}</div>}
      {results.data&&results.data.total>9&&<div className="pager"><span>{offset+1}–{Math.min(offset+9,results.data.total)} of {results.data.total} structures</span><button className="icon-button" disabled={!offset} onClick={()=>setOffset(offset-9)} aria-label="Previous page"><ChevronLeft size={20}/></button><button className="icon-button" disabled={offset+9>=results.data.total} onClick={()=>setOffset(offset+9)} aria-label="Next page"><ChevronRight size={20}/></button></div>}
    </section>
  </div>
}
export function StructureCard({row}:{row:Structure}) {
  return <a className="structure-card" href={'#/structure/'+row.structure_id}>
    <div className="card-photo"><span className={'photo-asset '+imageFor(row)} aria-hidden="true"/><span className="photo-tag">{row.type_name}</span><span className="photo-credit">Illustration</span></div>
    <div className="card-body"><div className="location"><MapPin size={14}/>{row.state_country}<span>·</span>{dateLabel(row.construction_year,row.year_certainty)}</div><h3>{row.structure_name}<ArrowUpRight size={19}/></h3><p>{row.summary || [row.site_name,row.period_name].filter(Boolean).join(' · ')}</p></div>
  </a>
}
function PageTitle({icon,title,subtitle}:{icon:ReactNode;title:string;subtitle:string}) {
  return <div className="page-title"><span className="stat-icon">{icon}</span><h1>{title}</h1><p>{subtitle}</p></div>
}
function Sites() {
  const {data,error,busy}=useLoad<Site[]>('/sites')
  const [q,setQ]=useState('')
  const sites=data?.filter(site=>[site.site_name,site.state_country,site.period_name,...(site.structure_names ?? [])].join(' ').toLowerCase().includes(q.trim().toLowerCase()))
  return <div className="page"><PageTitle icon={<MapPin size={23}/>} title="Heritage sites" subtitle="Explore historic settlements and the water systems that served them."/>
    <label className="wide-search"><Search size={19}/><input value={q} onChange={e=>setQ(e.target.value)} placeholder="Find a site, water structure, or region" aria-label="Find a site"/></label>
    {busy&&<Message title="Loading sites…"/>}{error&&<Message title="Couldn’t load sites" detail={error}/>}
    {sites?.length===0&&<Message title="No matching sites"/>}
    <div className="site-grid">{sites?.map(site=><a key={site.site_id} className="site-card" href={'#/site/'+site.site_id}><span className="stat-icon"><MapPin size={19}/></span><div><h3>{site.site_name}</h3><p>{site.state_country} · {site.site_type}</p>{site.overview&&<p className="site-card-description">{site.overview}</p>}<small>{site.structure_count} {site.structure_count===1?'structure':'structures'}</small></div><ArrowUpRight size={17}/></a>)}</div>
  </div>
}
function EvidenceList({items}:{items:Evidence[]}) {
  if(!items.length)return <p className="muted">Source observations are pending for this record.</p>
  return <div className="evidence-list">{items.map((item,index)=><article key={item.evidence_id ?? index}>
    <div><strong>{item.topic}</strong>{item.status&&<span className={'status '+item.status}>{item.status.replace('_',' ')}</span>}</div>
    <p>{item.observation}</p><a href={item.url} target="_blank" rel="noreferrer">{item.publisher||item.title} <ExternalLink size={13}/></a>
  </article>)}</div>
}
function SiteRecord({id}:{id:string}) {
  const {data,error,busy}=useLoad<SiteDetail>('/sites/'+id)
  if(!data)return <div className="page"><Message title={busy?'Loading site…':'Site unavailable'} detail={error}/></div>
  const profile=data.evidence.find(item=>item.topic==='Overview')
  return <div className="page"><a className="back" href="#/sites"><ArrowLeft size={16}/> All sites</a>
    <PageTitle icon={<MapPin size={22}/>} title={data.site_name} subtitle={[data.state_country,data.site_type,data.period_name].filter(Boolean).join(' · ')}/>
    {profile&&<section className="panel site-profile"><h2>About the site</h2><p>{profile.observation}</p>
      <a className="text-button" href={profile.url} target="_blank" rel="noreferrer">Source: {profile.publisher ?? profile.title} <ExternalLink size={13}/></a></section>}
    {!!data.plans.length&&<section className="panel"><h2>Town planning</h2>{data.plans.map(plan=><article key={plan.plan_id}><h3>{plan.layout_type}</h3><p>{plan.description}</p><p className="muted">{plan.orientation||'Orientation undocumented'}{plan.has_citadel===true?' · Citadel recorded':''}</p></article>)}</section>}
    <section className="detail-section"><h2>Water structures</h2>{data.structures.length?<div className="cards">{data.structures.map(row=><StructureCard key={row.structure_id} row={row}/>)}</div>:<p className="muted">No structures are linked to this site yet.</p>}</section>
    <section className="panel"><h2>History and water engineering</h2><EvidenceList items={data.evidence.filter(item=>item!==profile)}/>{data.inscriptions.map(i=><article key={i.record_id}><strong>{i.script || 'Inscription'}</strong><p>{i.summary}</p><small className="muted">{i.verification_status.replace('_',' ')}</small></article>)}</section>
  </div>
}
function Stages({row}:{row:Detail}) {
  return <ol className="stages">{row.timeline.map(stage=><li key={stage.structure_id}>
    <div className="stage-dot"><Droplet size={13}/></div><div><span className="eyebrow">{dateLabel(stage.construction_year,stage.year_certainty)}{stage.construction_year!=null&&` · ${stage.year_certainty}`}</span>
    <a href={'#/structure/'+stage.structure_id}>{stage.structure_name}<ArrowUpRight size={16}/></a>
    {stage.builder_name&&<small>{stage.builder_name}</small>}{stage.summary&&<p>{stage.summary}</p>}
    {!!stage.citations.length&&<div className="stage-sources">{stage.citations.map(cite=><a key={cite.url} href={cite.url} target="_blank" rel="noreferrer">{cite.title} <ExternalLink size={12}/></a>)}</div>}
    {!stage.citations.length&&<small className="muted">Imported stage · citation pending</small>}</div></li>)}</ol>
}
function Record({id}:{id:string}) {
  const {data,error,busy}=useLoad<Detail>('/structures/'+id)
  const [tab,setTab]=useState('Overview')
  useEffect(()=>setTab('Overview'),[id])
  if(!data)return <div className="page"><Message title={busy?'Loading structure…':'Structure unavailable'} detail={error}/></div>
  const overview=data.evidence.find(item=>item.topic==='Overview'&&item.status==='cited')
  const overviewIndex=overview ? data.evidence.indexOf(overview) : -1
  const highlights=[...data.evidence.slice(overviewIndex+1),...data.evidence.slice(0,Math.max(0,overviewIndex))]
    .filter(item=>item.status==='cited'&&item.observation!==data.summary).slice(0,3)
  return <div className="page"><a className="back" href="#/"><ArrowLeft size={16}/> Explore atlas</a>
    <div className="record-hero"><span className={'photo-asset '+imageFor(data)} aria-hidden="true"/><div><span className="eyebrow">{data.type_name}</span><h1>{data.structure_name}</h1><p><MapPin size={16}/>{data.site_name} · {data.state_country}</p></div><span className="photo-credit">Illustration</span></div>
    <div className="record-tabs" aria-label="Structure sections">{['Overview','Evidence','Restoration timeline'].map(label=><button key={label} className={tab===label?'active':''} onClick={()=>setTab(label)}>{label}{label==='Evidence'&&<small>{data.evidence.length}</small>}</button>)}</div>
    {tab==='Overview'&&<div className="record-layout"><section className="panel"><h2>About the structure</h2><p>{data.summary||overview?.observation||highlights[0]?.observation||`${data.structure_name} is recorded at ${data.site_name}.`}</p>
      {overview&&<a className="text-button" href={overview.url} target="_blank" rel="noreferrer">Source: {overview.publisher ?? overview.title} <ExternalLink size={13}/></a>}
      {!!highlights.length&&<><h3>What the sources tell us</h3><EvidenceList items={highlights}/></>}
      <h3>Engineering features</h3>{data.features.length?<div className="detail-features">{data.features.map(feature=><div key={feature.feature_no}><strong>{feature.feature_name}</strong><p>{feature.description||feature.feature_type}</p></div>)}</div>:<p className="muted">No features catalogued yet.</p>}
      {!!data.inscriptions.length&&<><h3>Inscriptions</h3>{data.inscriptions.map(i=><div className="inscription" key={i.record_id}><strong>{i.script||'Inscription'} · {i.structure_id?'Structure evidence':'Site association'}</strong><p>{i.summary}</p><small>{i.verification_status.replace('_',' ')}</small></div>)}</>}
    </section><aside className="panel facts"><h2>Record details</h2><dl><dt>Construction</dt><dd>{dateLabel(data.construction_year,data.year_certainty)} {data.construction_year!=null&&<small>{data.year_certainty}</small>}</dd><dt>Period</dt><dd>{data.period_name||'Not catalogued'}</dd><dt>Builder</dt><dd>{data.builder_name||(data.evidence.some(item=>item.topic==='Patronage')?'See cited patronage below the overview':'Not catalogued')}</dd><dt>Materials</dt><dd>{data.materials.map(i=>i.material_name).join(', ')||'Not catalogued'}</dd><dt>Water sources</dt><dd>{data.sources.map(i=>i.source_name).join(', ')||'Not catalogued'}</dd></dl>
    {data.structure_id===45&&<p><a className="text-button" href="https://www.google.com/maps/search/?api=1&query=Bhadbhada+Dam+Bhopal" target="_blank" rel="noreferrer"><MapPin size={15}/> Bhojtal — Bhadbhada Dam and outlet <ExternalLink size={13}/></a></p>}
    <a className="text-button" href={'#/site/'+data.site_id}>View site <ArrowRight size={15}/></a></aside></div>}
    {tab==='Evidence'&&<section className="panel"><h2>Cited and reviewed observations</h2><EvidenceList items={data.evidence}/>{!!data.site_evidence.length&&<><h3>Site evidence</h3><EvidenceList items={data.site_evidence}/></>}{!!data.references.length&&<><h3>Thematic references</h3>{data.references.map(ref=><article className="inscription" key={ref.ref_id}><strong>{ref.title}</strong><p>{ref.relevance_note}</p></article>)}</>}</section>}
    {tab==='Restoration timeline'&&<section className="panel timeline-panel"><h2>Restoration timeline</h2><Stages row={data}/></section>}
  </div>
}
function TimelinePage() {
  const [choice,setChoice]=useState<number|null>(null)
  const {data,error,busy}=useLoad<Pick<Structure,'structure_id'|'structure_name'|'site_name'>[]>('/restorations')
  const selected=choice ?? data?.[0]?.structure_id
  return <div className="page"><PageTitle icon={<GitBranch size={23}/>} title="Restoration timeline" subtitle="Follow changes to historic water works and read the evidence for each recorded stage."/>
    {data?.length ? <div className="timeline-chooser"><label>Choose a restoration history<select value={selected} onChange={e=>setChoice(Number(e.target.value))}>{data.map(row=><option key={row.structure_id} value={row.structure_id}>{row.structure_name}</option>)}</select></label></div> : null}
    {selected&&<TimelineDetail id={selected}/>}
    {busy&&<Message title="Loading restoration histories…"/>}{error&&<Message title="Timeline unavailable" detail={error}/>}
    {data?.length===0&&<Message title="No restoration histories recorded"/>}
  </div>
}
function TimelineDetail({id}:{id:number}) {
  const {data,error,busy}=useLoad<Detail>('/structures/'+id)
  if(!data)return <Message title={busy?'Loading restoration history…':'Timeline unavailable'} detail={error}/>
  return <section className="panel timeline-panel"><h2>{data.structure_name}</h2><Stages row={data}/></section>
}
function Insights({meta}:{meta:Meta|null}) {
  const {data,error,busy}=useLoad<Insight>('/insights')
  const [dimension,setDimension]=useState<keyof Insight>('type')
  return <div className="page"><PageTitle icon={<BarChart3 size={23}/>} title="Data insights" subtitle="See how the atlas is distributed across structure types, regions, and periods."/>
    <div className="insight-summary"><div className="panel"><strong>{meta?.rows??'–'}</strong><span>Catalogue records</span></div><div className="panel"><strong>{meta?.counts.structure_evidence??'–'}</strong><span>Structure observations</span></div><div className="panel"><strong>{meta?.counts.publication??'–'}</strong><span>Source publications</span></div></div>
    {busy&&<Message title="Loading data insights…"/>}{error&&<Message title="Insights unavailable" detail={error}/>}
    {data&&<div className="panel"><div className="section-head"><h2>Structures by {dimension}</h2><a className="button" href="/api/export"><ArrowDown size={16}/> Download CSV</a></div><div className="chips">{(['type','region','period'] as const).map(name=><button className={dimension===name?'chosen':''} key={name} onClick={()=>setDimension(name)}>{name[0].toUpperCase()+name.slice(1)}</button>)}</div>
      <div className="chart">{data[dimension].map(row=><div key={row.label}><span>{row.label}</span><div className="bar-track"><div style={{width:`${row.count/(data[dimension][0]?.count||1)*100}%`}}/></div><strong>{row.count}</strong></div>)}</div></div>}
  </div>
}
createRoot(document.getElementById('root')!).render(<App/>)

