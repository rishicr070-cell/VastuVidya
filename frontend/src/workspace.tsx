import {useEffect,useState,type FormEvent,type ReactNode} from 'react'
import {BookOpenText, Check, ClipboardList, Edit3, ExternalLink, Landmark, LockKeyhole, LogOut, Plus, Search, ShieldCheck, X} from 'lucide-react'
import {api, RequestError, type Audit, type Detail, type Meta, type Option, type Review, type Structure, type User} from './api'

type EditState = {record: Detail | null}
const blank = {structure_name:'',site_id:'',type_id:'',builder_id:'',construction_year:'',year_certainty:'Not dated',renovated_from:'',condition:'',summary:''}
const stringify = (value: number | string | null | undefined) => value == null ? '' : String(value)

function EditorSelect({label, options, value, onChange, required=false}:{label:string;options:Option[];value:string;onChange:(v:string)=>void;required?:boolean}) {
  return <label>{label}<select value={value} onChange={e=>onChange(e.target.value)} required={required}><option value="">{required?'Select an option':'None'}</option>{options.map(o=><option key={o.id} value={o.id}>{o.label}</option>)}</select></label>
}
function Feedback({message,error}:{message:string;error?:boolean}) {
  return message ? <div className={error?'feedback error':'feedback success'} role={error?'alert':'status'}>{!error&&<Check size={17}/>} {message}</div> : null
}
function RelationChoices({label,options,selected,onChange}:{label:string;options:Option[];selected:number[];onChange:(value:number[])=>void}) {
  return <details className="relation-choices"><summary>{label} <span>{selected.length} selected</span></summary>
    <div>{options.map(option=><label key={option.id}><input type="checkbox" checked={selected.includes(Number(option.id))}
      onChange={event=>onChange(event.target.checked ? [...selected,Number(option.id)] : selected.filter(value=>value!==Number(option.id)))}/>{option.label}</label>)}</div>
  </details>
}
function EditForm({state,meta,structures,onCancel,onSave}:{state:EditState;meta:Meta;structures:Structure[];onCancel:()=>void;onSave:(message:string)=>void}) {
  const record=state.record
  const [form,setForm]=useState({...blank,...(record&&{
    structure_name:record.structure_name,site_id:stringify(record.site_id),type_id:stringify(record.type_id),
    builder_id:stringify(record.builder_id),construction_year:stringify(record.construction_year),
    year_certainty:record.year_certainty,renovated_from:stringify(record.renovated_from),condition:stringify(record.condition),summary:stringify(record.summary),
  })})
  const [working,setWorking]=useState(false)
  const [materials,setMaterials]=useState(record?.materials.map(row=>row.material_id) ?? [])
  const [sources,setSources]=useState(record?.sources.map(row=>row.source_id) ?? [])
  const [message,setMessage]=useState('')
  const [issues,setIssues]=useState<Record<string,string>>({})
  function setter(key:keyof typeof blank) {return (value:string)=>setForm({...form,[key]:value})}
  function field(key:keyof typeof blank,label:string,props:React.InputHTMLAttributes<HTMLInputElement>={}) {
    return <label>{label}<input value={form[key]} onChange={e=>setter(key)(e.target.value)} {...props}/>{issues[key]&&<small className="field-error">{issues[key]}</small>}</label>
  }
  async function save(event:FormEvent) {
    event.preventDefault();setWorking(true);setMessage('');setIssues({})
    const num=(key:keyof typeof blank)=>form[key] ? Number(form[key]) : null
    try {
      await api(`/editor/structures${record?'/'+record.structure_id:''}`,{
        method:record?'PUT':'POST',body:JSON.stringify({...form,site_id:num('site_id'),type_id:num('type_id'),builder_id:num('builder_id'),
          construction_year:num('construction_year'),renovated_from:num('renovated_from'),
          summary:form.summary.trim()||null,condition:form.condition.trim()||null,materials,sources}),
      })
      onSave(record?'Structure updated.':'Structure added.')
    } catch(error) {
      if(error instanceof RequestError) setIssues(Object.fromEntries(error.issues.map(i=>[i.field,i.message])))
      setMessage((error as Error).message)
    } finally {setWorking(false)}
  }
  return <section className="panel editor-form"><div className="section-head"><h2>{record?'Edit structure':'Add structure'}</h2><button className="icon-button" onClick={onCancel} aria-label="Close form"><X size={19}/></button></div>
    <Feedback message={message} error/><form onSubmit={save} className="form-grid">
      {field('structure_name','Structure name',{required:true,maxLength:120,minLength:2})}
      <EditorSelect label="Site" value={form.site_id} onChange={setter('site_id')} options={meta.filters.sites} required/>
      <EditorSelect label="Structure type" value={form.type_id} onChange={setter('type_id')} options={meta.filters.types} required/>
      <EditorSelect label="Builder or patron" value={form.builder_id} onChange={setter('builder_id')} options={meta.filters.builders}/>
      {field('construction_year','Construction year (negative for BCE)',{type:'number',min:-10000,max:2100})}
      {field('year_certainty','Date certainty',{required:true,minLength:2,maxLength:80,list:'certainty-options'})}
      <datalist id="certainty-options"><option>Not dated</option><option>Approximate</option><option>Sources differ</option><option>Documented</option></datalist>
      <EditorSelect label="Restored from" value={form.renovated_from} onChange={setter('renovated_from')} options={structures.filter(r=>r.structure_id!==record?.structure_id).map(r=>({id:r.structure_id,label:r.structure_name}))}/>
      {field('condition','Present condition',{maxLength:160})}
      <RelationChoices label="Construction materials" options={meta.filters.materials} selected={materials} onChange={setMaterials}/>
      <RelationChoices label="Water sources" options={meta.filters.sources} selected={sources} onChange={setSources}/>
      <label className="full">Summary<textarea rows={4} maxLength={2000} value={form.summary} onChange={e=>setter('summary')(e.target.value)}/></label>
      <div className="form-actions full"><button className="button" type="button" onClick={onCancel}>Cancel</button><button className="button primary" disabled={working}>{working?'Saving…':'Save structure'}</button></div>
    </form>
  </section>
}
function ResourceForm({kind,meta,onClose,onSave}:{kind:'site'|'source';meta:Meta;onClose:()=>void;onSave:(text:string)=>void}) {
  const [region,setRegion]=useState('')
  const [period,setPeriod]=useState('')
  const [busy,setBusy]=useState(false)
  const [error,setError]=useState('')
  const title=kind==='site'?'Add heritage site':'Add source publication'
  async function submit(event:FormEvent<HTMLFormElement>) {
    event.preventDefault();setBusy(true);setError('')
    const values=Object.fromEntries(new FormData(event.currentTarget))
    const optionalNumber=(key:string)=>values[key] ? Number(values[key]) : null
    const payload=kind==='site'
      ? {...values,region_id:Number(region),period_id:period ? Number(period) : null,latitude:optionalNumber('latitude'),longitude:optionalNumber('longitude')}
      : values
    try {
      await api('/editor/'+(kind==='site'?'sites':'publications'),{method:'POST',body:JSON.stringify(payload)})
      onSave(kind==='site'?'Heritage site added.':'Source publication added.')
    } catch(err) {setError((err as Error).message)} finally {setBusy(false)}
  }
  return <section className="panel editor-form"><div className="section-head"><h2>{title}</h2><button type="button" className="icon-button" aria-label="Close resource form" onClick={onClose}><X size={19}/></button></div>
    <Feedback message={error} error/><form className="form-grid" onSubmit={submit}>
      {kind==='site'?<>
        <label>Site name<input name="site_name" required minLength={2} maxLength={140}/></label>
        <label>Site type<input name="site_type" required minLength={2} maxLength={100} placeholder="For example, fortified settlement"/></label>
        <EditorSelect label="Region" value={region} onChange={setRegion} options={meta.filters.regions} required/>
        <EditorSelect label="Period" value={period} onChange={setPeriod} options={meta.filters.periods}/>
        <label>Latitude<input name="latitude" type="number" step="any" min={-90} max={90}/></label>
        <label>Longitude<input name="longitude" type="number" step="any" min={-180} max={180}/></label>
      </>:<>
        <label>Publication title<input name="title" required minLength={2} maxLength={240}/></label>
        <label>Publisher<input name="publisher" required minLength={2} maxLength={160}/></label>
        <label className="full">Public source URL<input name="url" required type="url" maxLength={1500} placeholder="https://"/></label>
      </>}
      <div className="form-actions full"><button type="button" className="button" onClick={onClose}>Cancel</button><button className="button primary" disabled={busy}>{busy?'Saving…':title}</button></div>
    </form>
  </section>
}
function CitationForm({record,meta,onClose,onSave}:{record:Structure;meta:Meta;onClose:()=>void;onSave:(text:string)=>void}) {
  const [publication,setPublication]=useState('')
  const [topic,setTopic]=useState('')
  const [observation,setObservation]=useState('')
  const [busy,setBusy]=useState(false)
  const [error,setError]=useState('')
  async function submit(event:FormEvent) {
    event.preventDefault();setBusy(true);setError('')
    try {
      await api(`/editor/structures/${record.structure_id}/evidence`,{method:'POST',body:JSON.stringify({publication_id:Number(publication),topic,observation})})
      onSave('Observation added to the review queue.')
    } catch(err) {setError((err as Error).message)} finally {setBusy(false)}
  }
  return <section className="panel editor-form"><div className="section-head"><div><h2>Attach evidence</h2><p>{record.structure_name}</p></div><button className="icon-button" onClick={onClose} aria-label="Close citation form"><X size={19}/></button></div>
    <Feedback message={error} error/><form className="form-grid" onSubmit={submit}><EditorSelect label="Publication" options={meta.filters.publications} value={publication} onChange={setPublication} required/>
      <label>Topic<input value={topic} onChange={e=>setTopic(e.target.value)} required minLength={2} maxLength={90} placeholder="For example, construction date"/></label>
      <label className="full">What does the source establish?<textarea required minLength={4} maxLength={2000} rows={4} value={observation} onChange={e=>setObservation(e.target.value)}/></label>
      <div className="form-actions full"><button className="button" type="button" onClick={onClose}>Cancel</button><button className="button primary" disabled={busy}>{busy?'Submitting…':'Send for review'}</button></div>
    </form>
  </section>
}
function WorkspaceHeading({children}:{children:ReactNode}) {
  return <div className="page-title"><span className="stat-icon"><ShieldCheck size={23}/></span><h1>Editor workspace</h1><p>{children}</p></div>
}
export function Workspace({meta,onChange}:{meta:Meta|null;onChange:()=>void}) {
  const [user,setUser]=useState<User|null>(null)
  const [loading,setLoading]=useState(true)
  const [tab,setTab]=useState<'records'|'review'|'audit'>('records')
  const [records,setRecords]=useState<Structure[]>([])
  const [review,setReview]=useState<Review|null>(null)
  const [audit,setAudit]=useState<Audit[]>([])
  const [q,setQ]=useState('')
  const [edit,setEdit]=useState<EditState|null>(null)
  const [citation,setCitation]=useState<Structure|null>(null)
  const [resource,setResource]=useState<'site'|'source'|null>(null)
  const [notice,setNotice]=useState('')
  const [error,setError]=useState('')
  const [working,setWorking]=useState(false)
  const [confirmDelete,setConfirmDelete]=useState<Structure|null>(null)

  useEffect(()=>{api<{user:User|null}>('/session').then(result=>setUser(result.user)).catch(err=>setError(err.message)).finally(()=>setLoading(false))},[])
  async function reload() {
    if(!user)return
    try {
      if(tab==='records')setRecords((await api<{items:Structure[]}>('/structures?limit=100&sort=name')).items)
      if(tab==='review')setReview(await api<Review>('/editor/review'))
      if(tab==='audit'&&user.role==='admin')setAudit(await api<Audit[]>('/editor/audit'))
    } catch(err) {setError((err as Error).message)}
  }
  useEffect(()=>{void reload()},[user,tab])
  async function login(event:FormEvent<HTMLFormElement>) {
    event.preventDefault();setError('');setWorking(true)
    const fields=new FormData(event.currentTarget)
    try {
      setUser(await api<User>('/session',{method:'POST',body:JSON.stringify({username:fields.get('username'),password:fields.get('password')})}))
    } catch(err) {setError((err as Error).message)} finally {setWorking(false)}
  }
  async function logout() {
    try {await api('/session',{method:'DELETE'});setUser(null);setEdit(null);setCitation(null);setResource(null);setTab('records');setNotice('');setError('')}
    catch(err) {setError((err as Error).message)}
  }
  async function openEdit(id:number) {
    try {setCitation(null);setResource(null);setEdit({record:await api<Detail>('/structures/'+id)});setNotice('')}
    catch(err) {setError((err as Error).message)}
  }
  function saved(text:string) {
    setEdit(null);setCitation(null);setResource(null);setNotice(text);setError('');onChange();void reload()
  }
  async function changeEvidence(id:number,status:string) {
    setWorking(true);setError('')
    try {await api('/editor/evidence/'+id,{method:'PATCH',body:JSON.stringify({status})});saved('Evidence status updated.')}
    catch(err) {setError((err as Error).message)} finally {setWorking(false)}
  }
  async function deleteRecord() {
    if(!confirmDelete)return
    setWorking(true);setError('')
    try {await api('/editor/structures/'+confirmDelete.structure_id,{method:'DELETE'});saved('Structure removed.');setConfirmDelete(null)}
    catch(err) {setError((err as Error).message)} finally {setWorking(false)}
  }
  if(loading)return <div className="page"><WorkspaceHeading>Loading workspace…</WorkspaceHeading></div>
  if(!user)return <div className="page"><WorkspaceHeading>Maintain the atlas and review historical evidence.</WorkspaceHeading><section className="panel login">
    <span className="stat-icon"><LockKeyhole size={21}/></span><h2>Sign in</h2><Feedback message={error} error/>
    <form onSubmit={login}><label>Username<input name="username" required autoComplete="username"/></label><label>Password<input name="password" type="password" required autoComplete="current-password"/></label>
      <button className="button primary" disabled={working}>{working?'Signing in…':'Sign in'}</button></form>
  </section></div>
  const visible=records.filter(record=>(record.structure_name+' '+record.site_name).toLowerCase().includes(q.toLowerCase()))
  return <div className="page">
    <div className="workspace-head"><WorkspaceHeading>Manage structure records, citations, and editorial review.</WorkspaceHeading><div><span className="status cited">{user.username} · {user.role}</span><button className="button" onClick={()=>void logout()}><LogOut size={16}/> Sign out</button></div></div>
    <div className="record-tabs" aria-label="Workspace sections">
      <button className={tab==='records'?'active':''} onClick={()=>{setTab('records');setNotice('')}}>Structure records</button>
      <button className={tab==='review'?'active':''} onClick={()=>{setTab('review');setNotice('')}}>Evidence review</button>
      {user.role==='admin'&&<button className={tab==='audit'?'active':''} onClick={()=>{setTab('audit');setNotice('')}}>Audit log</button>}
    </div>
    <Feedback message={notice}/><Feedback message={error} error/>
    {tab==='records'&&<>
      <div className="editor-tools"><label className="wide-search"><Search size={18}/><input aria-label="Filter editor records" placeholder="Find a structure" value={q} onChange={e=>setQ(e.target.value)}/></label>
        <div className="editor-tool-buttons"><button className="button" onClick={()=>{setEdit(null);setCitation(null);setResource('site');setNotice('')}}><Plus size={16}/> Add site</button>
        <button className="button" onClick={()=>{setEdit(null);setCitation(null);setResource('source');setNotice('')}}><Plus size={16}/> Add source</button>
        <button className="button primary" onClick={()=>{setCitation(null);setResource(null);setEdit({record:null});setNotice('')}}><Plus size={17}/> Add structure</button></div></div>
      {edit&&meta&&<EditForm key={edit.record?.structure_id||'new'} state={edit} meta={meta} structures={records} onCancel={()=>setEdit(null)} onSave={saved}/>}
      {citation&&meta&&<CitationForm key={citation.structure_id} record={citation} meta={meta} onClose={()=>setCitation(null)} onSave={saved}/>}
      {resource&&meta&&<ResourceForm key={resource} kind={resource} meta={meta} onClose={()=>setResource(null)} onSave={saved}/>}
      {confirmDelete&&<div className="panel remove-confirm" role="alert"><h2>Delete {confirmDelete.structure_name}?</h2><p>Deleting this record also removes its junction rows, features, and linked source observations.</p><div className="form-actions"><button className="button" onClick={()=>setConfirmDelete(null)}>Cancel</button><button className="button danger" disabled={working} onClick={()=>void deleteRecord()}>Delete structure</button></div></div>}
      <section className="panel data-table"><table><thead><tr><th>Structure</th><th>Site</th><th>Type</th><th>Evidence</th><th>Actions</th></tr></thead><tbody>{visible.map(row=><tr key={row.structure_id}>
        <td><a href={'#/structure/'+row.structure_id}>{row.structure_name}</a></td><td>{row.site_name}</td><td>{row.type_name}</td><td>{row.citation_count} cited</td>
        <td><div className="table-actions"><button onClick={()=>void openEdit(row.structure_id)} aria-label={'Edit '+row.structure_name}><Edit3 size={15}/> Edit</button><button onClick={()=>{setEdit(null);setResource(null);setCitation(row);setNotice('')}} aria-label={'Attach evidence to '+row.structure_name}><BookOpenText size={15}/> Cite</button>
        {user.role==='admin'&&<button className="delete-text" onClick={()=>setConfirmDelete(row)} aria-label={'Delete '+row.structure_name}>Delete</button>}</div></td>
      </tr>)}</tbody></table>{!visible.length&&<p className="muted">No matching records.</p>}</section>
    </>}
    {tab==='review'&&review&&<>
      <section className="panel"><h2>Observations to review</h2>{!review.evidence.length&&<p className="muted">The review queue is empty.</p>}
        <div className="evidence-list">{review.evidence.map(row=><article key={row.evidence_id}><div><strong>{row.structure_name} · {row.topic}</strong><span className={'status '+row.status}>{row.status?.replace('_',' ')}</span></div><p>{row.observation}</p><a href={row.url} target="_blank" rel="noreferrer">{row.title} <ExternalLink size={13}/></a>
          {user.role==='admin'&&<div className="review-actions"><button className="button" disabled={working} onClick={()=>void changeEvidence(row.evidence_id,'cited')}>Approve citation</button><button className="button" disabled={working} onClick={()=>void changeEvidence(row.evidence_id,'contested')}>Mark contested</button></div>}</article>)}</div></section>
      <section className="panel detail-section"><h2>Imported inscriptions</h2><div className="evidence-list">{review.inscriptions.map(row=><article key={row.record_id}><div><strong>{row.linked_to}</strong><span className={'status '+row.verification_status}>{row.verification_status.replace('_',' ')}</span></div><p>{row.summary}</p></article>)}</div></section>
      <section className="panel detail-section"><h2>Structures without cited observations</h2><ul className="plain-list">{review.uncited.map(row=><li key={row.structure_id}><Landmark size={16}/><a href={'#/structure/'+row.structure_id}>{row.structure_name}</a><span>{row.site_name}</span></li>)}</ul></section>
    </>}
    {tab==='audit'&&<section className="panel data-table"><h2><ClipboardList size={21}/> Recent changes</h2><table><thead><tr><th>Record</th><th>Operation</th><th>Actor</th><th>Time</th></tr></thead><tbody>{audit.map(row=><tr key={row.audit_id}><td>{row.label}</td><td>{row.operation}</td><td>{row.actor}</td><td>{new Date(row.changed_at).toLocaleString()}</td></tr>)}</tbody></table>{!audit.length&&<p className="muted">Changes will appear here after an editor updates a record.</p>}</section>}
  </div>
}

