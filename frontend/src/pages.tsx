import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { z } from 'zod'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { BookOpen, Braces, ChevronDown, Copy, Download, FileText, FlaskConical, History, Plus, ScanLine, Search, Trash2, Upload } from 'lucide-react'
import { api, label, METHODS, percent, post, saveBlob } from './api'
import type { Definition, Entity, EvalResult, FieldSpec, Job, Method, Provider, Schema, Summary, Value } from './api'
import { Badge, ErrorBanner, SourceHighlight } from './workspace'

function Intro({section, title, text, Icon}: {section: string; title: string; text: string; Icon: typeof FileText}) {
  return <header className="page-head"><div><div className="eyebrow"><Icon size={15}/>{section}</div><h1>{title}</h1><p>{text}</p></div></header>
}

const blankField = (): FieldSpec => ({name:'',label:'', type:'string', required:false, aliases:[], allowed:[]})
const newDefinition = (): Definition => ({name:'', fields:[blankField()], conditions:[], rules:[]})
const formatJSON = (value: unknown) => JSON.stringify(value, null, 2)
const asBlob = (value: unknown) => new Blob([formatJSON(value)], {type:'application/json'})

export function SchemaBuilder({schemas, templates, notify}: {schemas: Schema[]; templates: Schema[]; notify: (value: string) => void}) {
  const cache = useQueryClient()
  const [editing, setEditing] = useState<Schema | null>(null)
  const [spec, setSpec] = useState<Definition>(newDefinition)
  const [advanced, setAdvanced] = useState(false)
  const [conditionText, setConditionText] = useState('[]')
  const [ruleText, setRuleText] = useState('[]')
  const [json, setJson] = useState<Value | null>(null)
  const [importValue, setImportValue] = useState('')
  const [mode, setMode] = useState<'builder' | 'import'>('builder')
  const [error, setError] = useState<Error | null>(null)
  const [editingVersion, setEditingVersion] = useState<number | null>(null)
  const locked = !!editing && templates.some(item => item.id === editing.id)
  const versions = useQuery({queryKey:['versions',editing?.id], enabled:!!editing,
    queryFn:() => api<Schema['latest'][]>(`/schemas/${editing?.id}/versions`)})
  function open(schema: Schema | null, version = schema?.latest) {
    setEditing(schema); setEditingVersion(version?.version ?? null)
    const definition = version?.definition ?? newDefinition()
    setSpec(structuredClone(definition)); setConditionText(formatJSON(definition.conditions))
    setRuleText(formatJSON(definition.rules)); setJson(version?.json_schema ?? null); setMode('builder'); setError(null)
  }
  function definition() {
    const name = z.string().trim().min(1, 'Enter a schema name').max(120).parse(spec.name)
    return {...spec, name, conditions:JSON.parse(conditionText), rules:JSON.parse(ruleText)}
  }
  const save = useMutation({
    mutationFn: () => post<Schema>(editing ? `/schemas/${editing.id}/versions` : '/schemas',definition()),
    onSuccess: (schema) => {open(schema); cache.invalidateQueries({queryKey:['schemas']}); cache.invalidateQueries({queryKey:['versions',schema.id]}); notify('Schema saved')},
  })
  const preview = useMutation({mutationFn: () => post<Value>('/schemas/validate',definition()),onSuccess:setJson})
  const manage = useMutation({
    mutationFn: async (action: 'import' | 'duplicate' | 'archive') => {
      if (action === 'import') return post<Schema>('/schemas/import',JSON.parse(importValue))
      if (action === 'duplicate') return post<Schema>(`/schemas/${editing?.id}/duplicate`,{})
      await api(`/schemas/${editing?.id}`,{method:'DELETE'}); return null
    },
    onSuccess: (schema) => {open(schema); cache.invalidateQueries({queryKey:['schemas']}); notify(schema ? 'Schema saved' : 'Schema archived')},
  })
  function update(index: number, patch: Partial<FieldSpec>) {
    setSpec({...spec, fields:spec.fields.map((field, i) => i === index ? {...field,...patch} : field)})
  }
  return <>
    <Intro section="CONFIGURATION" title="Schema builder" text="Define the fields, types, and validation rules for an extraction." Icon={Braces}/>
    <ErrorBanner error={error ?? save.error ?? preview.error ?? manage.error}/>
    <div className="split-layout">
      <aside className="panel">
        <div className="panel-title"><Braces size={17}/><h2>Schemas</h2><button className="icon-btn" title="New schema" aria-label="New schema" onClick={() => open(null)}><Plus size={18}/></button></div>
        <div className="list-menu">{schemas.map(schema => <button key={schema.id} className={schema.id === editing?.id?'selected':''}
          onClick={() => open(schema)}>{schema.name}<small>v{schema.latest.version}</small></button>)}</div>
        <div className="panel-inner"><button className="button secondary" onClick={() => {setMode('import'); setImportValue('')}}><Upload size={15}/> Import JSON Schema</button></div>
      </aside>
      <section className="panel">
        <div className="panel-title"><h2>{mode === 'import' ? 'Import JSON Schema' : editing?.name ?? 'New schema'}</h2>
          {editingVersion && <Badge text={`version ${editingVersion}`}/>}</div>
        <div className="panel-inner form-stack">
          {mode === 'import' ? <>
            <label>JSON Schema<textarea rows={12} value={importValue} onChange={e => setImportValue(e.target.value)} className="mono"
              placeholder={'{"type":"object","properties":{"name":{"type":"string"}}}'}/></label>
            <div className="button-row"><button className="button primary" onClick={() => manage.mutate('import')} disabled={!importValue.trim() || manage.isPending}>Import schema</button>
              <button className="button secondary" onClick={() => open(null)}>Cancel</button></div>
          </> : <>
            <div className="button-row">
              {editing && <><button className="button secondary small" onClick={() => manage.mutate('duplicate')}><Copy size={15}/> Duplicate</button>
                {!locked && <button className="button secondary small" onClick={() => window.confirm('Archive this schema? Existing runs will keep their schema version.') && manage.mutate('archive')}><Trash2 size={15}/> Archive</button>}
                <label className="inline-label">Version <select value={editingVersion ?? ''} onChange={e => {
                  const chosen = versions.data?.find(v => v.version === Number(e.target.value)); if (chosen) open(editing, chosen)
                }}>{(versions.data ?? [editing.latest]).map(v => <option key={v.id} value={v.version}>v{v.version}</option>)}</select></label></>}
              <button className="button secondary small" onClick={() => setAdvanced(!advanced)}>{advanced ? 'Hide constraints' : 'Show constraints'}</button>
            </div>
            <label>Schema name<input disabled={locked} value={spec.name} onChange={e => setSpec({...spec,name:e.target.value})}/></label>
            {spec.fields.map((field, index) => <fieldset key={index} disabled={locked} className="field-editor">
              <legend>Field {index + 1}</legend>
              <div className="form-grid">
                <label>Field key<input value={field.name} placeholder="invoice_number" onChange={e => update(index,{name:e.target.value})}/></label>
                <label>Display label<input value={field.label} onChange={e => update(index,{label:e.target.value})}/></label>
                <label>Type<select value={field.type} onChange={e => update(index,{type:e.target.value,allowed:[],minimum:null,maximum:null,min_length:null,max_length:null,pattern:null})}>
                  {['string','integer','number','boolean','date','enum','email','phone','currency','items'].map(type => <option key={type}>{type}</option>)}</select></label>
                <label>Requirement<select value={String(field.required)} onChange={e => update(index,{required:e.target.value === 'true'})}>
                  <option value="false">Optional</option><option value="true">Required</option></select></label>
                <label>Description<input value={field.description ?? ''} onChange={e => update(index,{description:e.target.value})}/></label>
                <label>Aliases, comma-separated<input defaultValue={field.aliases.join(', ')} key={editing?.id + ':' + editingVersion + ':' + index + ':aliases'}
                  onChange={e => update(index,{aliases:e.target.value.split(',').map(x => x.trim()).filter(Boolean)})}/></label>
                {field.type === 'enum' && <label>Allowed values, comma-separated<input defaultValue={field.allowed.join(', ')}
                  onChange={e => update(index,{allowed:e.target.value.split(',').map(x => x.trim()).filter(Boolean)})}/></label>}
                {advanced && <>
                  <label>Extraction instructions<input value={field.instructions ?? ''} onChange={e => update(index,{instructions:e.target.value})}/></label>
                  <label>Example<input value={field.example ?? ''} onChange={e => update(index,{example:e.target.value})}/></label>
                  <label>NER label<input value={field.ner ?? ''} onChange={e => update(index,{ner:e.target.value || null})}/></label>
                  {field.type === 'date' && <label>Numeric date format<select value={field.date_format ?? ''} onChange={e => update(index,{date_format:e.target.value || null})}>
                    <option value="">Flag ambiguous dates</option><option>DMY</option><option>MDY</option></select></label>}
                  {['number','integer'].includes(field.type) ? <>
                    <label>Minimum<input type="number" step="any" value={field.minimum ?? ''} onChange={e => update(index,{minimum:e.target.value || null})}/></label>
                    <label>Maximum<input type="number" step="any" value={field.maximum ?? ''} onChange={e => update(index,{maximum:e.target.value || null})}/></label>
                  </> : !['boolean','items'].includes(field.type) && <>
                    <label>Pattern<input value={field.pattern ?? ''} onChange={e => update(index,{pattern:e.target.value || null})}/></label>
                    <label>Case<select value={field.case ?? ''} onChange={e => update(index,{case:e.target.value || null})}><option value="">Preserve</option>
                      <option value="upper">Uppercase</option><option value="lower">Lowercase</option></select></label>
                    <label>Min. length<input type="number" min="0" value={field.min_length ?? ''} onChange={e => update(index,{min_length:e.target.value ? Number(e.target.value) : null})}/></label>
                    <label>Max. length<input type="number" min="0" value={field.max_length ?? ''} onChange={e => update(index,{max_length:e.target.value ? Number(e.target.value) : null})}/></label>
                  </>}
                </>}
              </div>
              {!locked && spec.fields.length > 1 && <button className="button secondary small" onClick={() => setSpec({...spec,fields:spec.fields.filter((_, i) => i !== index)})}><Trash2 size={14}/> Remove field</button>}
            </fieldset>)}
            {advanced && <>
              <label>Conditional requirements (JSON)<textarea disabled={locked} className="mono" rows={3} value={conditionText} onChange={e => setConditionText(e.target.value)}/></label>
              <label>Business rules (JSON)<textarea disabled={locked} className="mono" rows={3} value={ruleText} onChange={e => setRuleText(e.target.value)}/></label>
            </>}
            <div className="button-row">
              {!locked && <><button className="button secondary" onClick={() => setSpec({...spec,fields:[...spec.fields,blankField()]})}><Plus size={16}/> Add field</button>
                <button className="button primary" disabled={save.isPending || !spec.name.trim()} onClick={() => save.mutate()}>{editing ? 'Save new version' : 'Create schema'}</button></>}
              <button className="button secondary" disabled={preview.isPending || !spec.name.trim()} onClick={() => preview.mutate()}>Preview JSON Schema</button>
              {editing && <button className="button secondary" onClick={() => {
                try {saveBlob(asBlob(definition()),'extraction-definition.json')}
                catch (exception) {setError(exception instanceof Error ? exception : new Error('Invalid configuration JSON'))}
              }}><Download size={15}/> Definition</button>}
            </div>
            {json && <><button className="button secondary small" onClick={() => saveBlob(asBlob(json),'extraction-schema.json')}><Download size={15}/> JSON Schema</button>
              <pre className="code">{formatJSON(json)}</pre></>}
          </>}
        </div>
      </section>
    </div>
  </>
}

export function Templates({templates, open}: {templates: Schema[]; open: (template: Schema) => void}) {
  return <>
    <Intro section="CONFIGURATION" title="Extraction templates" text="Try a predefined schema with a fictional sample document." Icon={FileText}/>
    <section className="card-grid">{templates.map(item => <article className="panel template-card" key={item.id}>
      <div className="empty-icon"><FileText size={22}/></div><h2>{item.name}</h2>
      <p>{item.latest.definition.fields.length} fields · {item.latest.definition.fields.filter(f => f.required).length} required</p>
      <div className="chips">{item.latest.definition.fields.map(field => <span className="badge neutral" key={field.name}>{field.label}</span>)}</div>
      <button className="button primary" onClick={() => open(item)}>Use template</button>
    </article>)}</section>
  </>
}

export function HistoryPage({reviewOnly, schemas, open, notify}: {
  reviewOnly: boolean; schemas: Schema[]; open: (job: Job) => void; notify: (value: string) => void
}) {
  const cache = useQueryClient()
  const [search, setSearch] = useState('')
  const [method, setMethod] = useState('')
  const [schema, setSchema] = useState('')
  const [status, setStatus] = useState('')
  const [offset, setOffset] = useState(0)
  const query = new URLSearchParams({search, offset:String(offset), limit:'20'})
  if (method) query.set('method',method)
  if (schema) query.set('schema_id',schema)
  if (reviewOnly || status) query.set('review',reviewOnly ? 'needs_review' : status)
  const history = useQuery({queryKey:['history',query.toString()],queryFn:() => api<Summary[]>(`/extractions?${query}`)})
  const action = useMutation({
    mutationFn: async ({id, kind}: {id: string; kind: 'open' | 'retry' | 'delete'}) => {
      if (kind === 'open') return api<Job>(`/extractions/${id}`)
      if (kind === 'retry') return post<Job>(`/extractions/${id}/retry`,{})
      await api(`/extractions/${id}`,{method:'DELETE'}); return null
    },
    onSuccess: (job) => {if (job) open(job); else notify('Extraction deleted'); cache.invalidateQueries({queryKey:['history']})},
  })
  return <>
    <Intro section="OPERATIONS" title={reviewOnly ? 'Review queue' : 'Extraction history'}
      text={reviewOnly ? 'Open records with validation errors or uncertain values.' : 'Reopen, compare provenance, or rerun previous extractions.'} Icon={History}/>
    <ErrorBanner error={history.error ?? action.error}/>
    <div className="toolbar">
      <label>Search by document<span className="search-wrap"><Search size={16}/><input value={search} placeholder="Document name" onChange={e => {setSearch(e.target.value); setOffset(0)}}/></span></label>
      <label>Method<select value={method} onChange={e => {setMethod(e.target.value); setOffset(0)}}><option value="">All methods</option>
        {Object.entries(METHODS).map(([id,title]) => <option key={id} value={id}>{title}</option>)}</select></label>
      <label>Schema<select value={schema} onChange={e => {setSchema(e.target.value); setOffset(0)}}><option value="">All schemas</option>
        {schemas.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}</select></label>
      {!reviewOnly && <label>Review status<select value={status} onChange={e => {setStatus(e.target.value); setOffset(0)}}><option value="">All statuses</option>
        {['ready','needs_review','approved'].map(value => <option key={value} value={value}>{label(value)}</option>)}</select></label>}
    </div>
    <section className="panel table-scroll">
      {history.isPending ? <div className="panel-inner">Loading runs…</div> : !history.data?.length ? <div className="empty-panel">
        <div className="empty-icon"><History size={23}/></div><strong>No runs match</strong></div> :
        <table><thead><tr><th>Document</th><th>Method</th><th>Run</th><th>Review</th><th>Created</th><th>Actions</th></tr></thead><tbody>
          {history.data.map(job => <tr key={job.id}><td><button className="text-link" onClick={() => action.mutate({id:job.id,kind:'open'})}>{job.document_name}</button>
            <small>{job.id.slice(0,8)}{job.parent_id ? ` · rerun of ${job.parent_id.slice(0,8)}` : ''}</small></td>
            <td>{METHODS[job.method]}{job.provider && <small>{job.provider}</small>}</td><td><Badge text={job.status}/><small>{job.duration_ms} ms</small></td>
            <td><Badge text={job.review_status}/></td><td>{new Date(job.created_at).toLocaleString()}</td>
            <td><div className="button-row"><button className="button secondary small" disabled={action.isPending} onClick={() => action.mutate({id:job.id,kind:'retry'})}>Rerun</button>
              <button className="icon-btn" disabled={action.isPending} aria-label={`Delete run ${job.id.slice(0,8)}`}
                onClick={() => window.confirm('Delete this extraction and its review history?') && action.mutate({id:job.id,kind:'delete'})}><Trash2 size={16}/></button></div></td></tr>)}
        </tbody></table>}
    </section>
    <div className="pagination"><button className="button secondary small" disabled={!offset} onClick={() => setOffset(offset - 20)}>Previous</button>
      <span>Page {offset / 20 + 1}</span><button className="button secondary small" disabled={history.data?.length !== 20} onClick={() => setOffset(offset + 20)}>Next</button></div>
  </>
}

export function NerPage() {
  const {register,setValue,handleSubmit,watch} = useForm({defaultValues:{text:''}})
  const text = watch('text')
  const [selected, setSelected] = useState<Entity | null>(null)
  const analysis = useMutation({mutationFn:(source: string) => post<{entities: Entity[]}>('/ner/analyze',{text:source}), onSuccess:() => setSelected(null)})
  return <>
    <Intro section="PLAYGROUND" title="Named entity recognition" text="Inspect spans predicted by spaCy’s English model and highlight them in context." Icon={ScanLine}/>
    <ErrorBanner error={analysis.error}/>
    <div className="two-col">
      <section className="panel"><div className="panel-title"><FileText size={17}/><h2>Source text</h2></div>
        <form className="panel-inner form-stack" onSubmit={handleSubmit(values => analysis.mutate(values.text))}>
          <textarea rows={7} aria-label="NER source" maxLength={48000} {...register('text', {onChange:() => {setSelected(null); analysis.reset()}})}/>
          <div className="button-row"><button type="button" className="button secondary" onClick={() => {
            setValue('text','Mira Example joined Aster Demo Studio in Pune on 15 March 2022 for ₹85,000.'); setSelected(null); analysis.reset()
          }}>Load sample</button><button type="submit" className="button primary" disabled={!text.trim() || analysis.isPending}>
            {analysis.isPending ? 'Analyzing…' : 'Find entities'}</button></div>
          {selected && <SourceHighlight text={text} start={selected.start} end={selected.end}/>}
        </form></section>
      <section className="panel"><div className="panel-title"><ScanLine size={17}/><h2>Detected entities</h2></div>
        {!analysis.data?.entities.length ? <div className="empty-panel"><strong>{analysis.data ? 'No entities detected' : 'Run analysis to see entities'}</strong></div> :
          <div className="result-list">{analysis.data.entities.map(item => <button className={`result-row ${item === selected ? 'selected' : ''}`}
            key={item.start} onClick={() => setSelected(item)}><strong>{item.text}</strong><span>{item.start}–{item.end}</span><Badge text={item.label}/></button>)}</div>}
        {selected && <div className="panel-inner"><blockquote>{selected.sentence}</blockquote></div>}</section>
    </div>
  </>
}

export function EvaluationPage() {
  const [method,setMethod] = useState<Method>('rules')
  const [provider,setProvider] = useState<Provider>('mock')
  const [category,setCategory] = useState('')
  const [runs,setRuns] = useState<EvalResult[]>([])
  const [active,setActive] = useState(0)
  const [expanded,setExpanded] = useState<string | null>(null)
  const evaluation = useMutation({mutationFn:() => post<EvalResult>('/evaluations/run',{method,provider,category:category || null}),
    onSuccess: result => {setActive(runs.length); setRuns(previous => [...previous,result]); setExpanded(null)}})
  const result = runs[active]
  return <>
    <Intro section="MEASUREMENT" title="Extraction evaluation" text="Compare extraction methods against labeled synthetic contact, invoice, and employment records." Icon={FlaskConical}/>
    <ErrorBanner error={evaluation.error}/>
    <div className="toolbar">
      <label>Dataset<select value={category} onChange={e => setCategory(e.target.value)}><option value="">Synthetic v1 · all categories</option>
        <option value="contact">Contact</option><option value="invoice">Invoice</option><option value="employment">Employment</option></select></label>
      <label>Method<select value={method} onChange={e => setMethod(e.target.value as Method)}>
        {Object.entries(METHODS).map(([key,title]) => <option key={key} value={key}>{title}</option>)}</select></label>
      {(method === 'llm' || method === 'hybrid') && <label>Provider<select value={provider} onChange={e => setProvider(e.target.value as Provider)}>
        <option value="mock">Mock · simulated</option><option value="ollama">Ollama · local</option></select></label>}
      <div className="toolbar-action"><button className="button primary" disabled={evaluation.isPending} onClick={() => evaluation.mutate()}>
        <FlaskConical size={16}/>{evaluation.isPending ? 'Evaluating…' : 'Run evaluation'}</button></div>
    </div>
    {!result ? <div className="panel empty-panel"><div className="empty-icon"><FlaskConical size={24}/></div><strong>No evaluation run selected</strong></div> : <>
      <div className="button-row run-tabs">{runs.map((item, index) => <button key={item.id} className={`button ${index === active ? 'primary' : 'secondary'} small`}
        onClick={() => {setActive(index);setExpanded(null)}}>{METHODS[item.method]} {item.provider && `· ${item.provider}`}</button>)}
        <button className="button secondary small" onClick={() => saveBlob(asBlob(result),'evaluation-results.json')}><Download size={15}/> Export</button></div>
      <div className="metric-grid">{Object.entries({
        'Precision':percent(result.micro.precision),'Recall':percent(result.micro.recall),'F1':percent(result.micro.f1),
        'Record exact match':percent(result.record_exact_match),'Schema compliance':percent(result.schema_compliance),
        'Source span rate':percent(result.source_span_rate),'Mean latency':result.mean_ms === null ? '—' : `${result.mean_ms.toFixed(2)} ms`,
        'Cases':result.count}).map(([key,value]) => <article className="panel metric" key={key}><span>{key}</span><strong>{value}</strong></article>)}</div>
      {runs.length > 1 && <section className="panel"><div className="panel-title"><h2>Run comparison</h2></div><div className="panel-inner bar-chart">
        {runs.map((item,index) => <button className="chart-row" key={item.id} onClick={() => {setActive(index); setExpanded(null)}}>
          <span>{METHODS[item.method]} {item.provider && `· ${item.provider}`}</span><span className="chart-track"><span style={{width:`${(item.micro.f1 ?? 0)*100}%`}}/></span>
          <strong>{percent(item.micro.f1)}</strong></button>)}</div></section>}
      <div className="two-col evaluation-detail">
        <section className="panel table-scroll"><div className="panel-title"><h2>Field metrics</h2></div><table><thead><tr><th>Field</th><th>F1</th><th>Exact</th></tr></thead><tbody>
          {Object.entries(result.fields).map(([key,item]) => <tr key={key}><td>{label(key.split('.')[1])}<small>{key.split('.')[0]}</small></td>
            <td>{percent(item.f1)}</td><td>{percent(item.exact_match)}</td></tr>)}</tbody></table></section>
        <section className="panel"><div className="panel-title"><h2>Case inspection</h2></div><div className="list-menu case-list">
          {result.details.map(item => <div key={item.case_id}><button onClick={() => setExpanded(expanded === item.case_id ? null : item.case_id)}>
            {item.case_id} · {item.scenario}<ChevronDown size={16}/></button>
            {expanded === item.case_id && <div className="panel-inner"><SourceHighlight text={item.text}/><h3>Expected</h3><pre className="code">{formatJSON(item.expected)}</pre>
              <h3>Actual</h3><pre className="code">{formatJSON(item.actual)}</pre><div className="chips">{item.failure.map(category => <Badge key={category} text={category} tone="amber"/>)}</div></div>}</div>)}
        </div></section>
      </div>
    </>}
  </>
}

export function Learning() {
  const concepts = [
    ['Information extraction','Turn source text into named fields. A retrieval system would return the invoice. An extraction system returns the invoice number and total.'],
    ['Rules and NER','Rules use explicit labels or patterns. NER predicts labeled spans such as DATE or PERSON. A date span may refer to an invoice date, a due date, or neither.'],
    ['Structured outputs','JSON parsing checks syntax. JSON Schema checks shape. Business rules check relationships such as subtotal plus tax. Evidence and human review assess support for the selected attribute.'],
    ['Normalization','Preserve the raw value and standardize its representation. ₹1,25,000.50 becomes the decimal 125000.50. A numeric date such as 03/04/2026 may require an explicit input format.'],
    ['Evidence and uncertainty','Offsets identify a source passage. Multiple competing candidates, missing spans, and invalid values warrant review. Agreement is one observable signal.'],
    ['Evaluation','Compare against labeled expected values. An incorrect populated field counts as a false positive and a false negative. A correctly missing field contributes to missing-field accuracy.'],
  ]
  return <>
    <Intro section="LEARNING" title="AI learning center" text="Explore the concepts demonstrated by the workspace and evaluation runner." Icon={BookOpen}/>
    <section className="card-grid">{concepts.map(([title,text]) => <article key={title} className="panel template-card"><BookOpen size={21}/>
      <h2>{title}</h2><p>{text}</p></article>)}</section>
  </>
}
