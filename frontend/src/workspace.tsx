import { useEffect, useRef, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { AlignLeft, Braces, ChevronDown, Check, Clipboard, Download, FileText, FlaskConical, ListChecks,
  LoaderCircle, PanelRight, Play, RotateCcw, ScanLine, UploadCloud } from 'lucide-react'
import { api, download, evidenceParts, label, METHODS, post, show } from './api'
import type { Candidate, Doc, Job, Method, Provider, Review, Schema, Value } from './api'

export function Badge({text, tone}: {text: string; tone?: string}) {
  return <span className={`badge ${tone ?? (['ready','completed','extracted','approved','human_corrected','human_verified'].includes(text)
    ? 'green' : ['failed','invalid','conflicting','unsupported','needs_review','ambiguous','partial'].includes(text) ? 'amber' : 'neutral')}`}>{label(text)}</span>
}

export function ErrorBanner({error}: {error?: Error | null}) {
  return error ? <div role="alert" className="error">{error.message}</div> : null
}

export function SourceHighlight({text, start, end}: {text: string; start?: number | null; end?: number | null}) {
  const mark = useRef<HTMLElement>(null)
  useEffect(() => { mark.current?.scrollIntoView?.({block:'nearest'}) }, [start, end, text])
  const parts = start == null || end == null ? null : evidenceParts(text, start, end)
  return <pre className="source-text">{parts ? <>{parts[0]}<mark ref={mark}>{parts[1]}</mark>{parts[2]}</> : text}</pre>
}

export function Workspace({schemas, templates, job, setJob, notify, initialTemplate}: {
  initialTemplate?: Schema | null; schemas: Schema[]; templates: Schema[]; job: Job | null; setJob: (job: Job | null) => void; notify: (message: string) => void
}) {
  const cache = useQueryClient()
  const [schema, setSchema] = useState(initialTemplate?.id ?? 'invoice')
  const [method, setMethod] = useState<Method>('rules')
  const [provider, setProvider] = useState<Provider>('mock')
  const [compare, setCompare] = useState<Method | ''>('')
  const [comparison, setComparison] = useState<Job | null>(null)
  const [sourceMode, setSourceMode] = useState<'paste' | 'upload'>('paste')
  const [text, setText] = useState(initialTemplate?.sample ?? '')
  const [uploaded, setUploaded] = useState<Doc | null>(null)
  const [field, setField] = useState<string | null>(null)
  const [selection, setSelection] = useState<Candidate | null>(null)
  const [tab, setTab] = useState<'fields' | 'json' | 'history'>('fields')
  const [value, setValue] = useState('')
  const [reason, setReason] = useState('')
  const [reviewer, setReviewer] = useState('local')
  const [showSource, setShowSource] = useState(true)
  const [showInspector, setShowInspector] = useState(true)
  const [exportVariant, setExportVariant] = useState<'raw' | 'normalized' | 'reviewed'>('reviewed')
  const [actionError, setActionError] = useState<Error | null>(null)
  const fileInput = useRef<HTMLInputElement>(null)
  const template = templates.find(item => item.id === schema)
  const selected = schemas.find(item => item.id === schema) ?? schemas[0]
  const isUploaded = sourceMode === 'upload' && !!uploaded
  const source = isUploaded ? uploaded.text : text
  const currentField = field ? job?.current.fields[field] : undefined
  const evidence = selection ?? currentField?.evidence
  const definition = job?.schema.definition.fields.find(item => item.name === field)
  const issues = job?.current.issues.filter(issue => field === null || issue.field === field) ?? []
  const modelOptions = useQuery({queryKey:['providers'], queryFn:() => api<{id: string; model: string | null; configured: boolean}[]>('/providers')})
  const versions = useQuery({queryKey:['versions', selected?.id], enabled:!!selected, queryFn:() => api<Schema['latest'][]>(`/schemas/${selected?.id}/versions`)})
  const [versionId, setVersionId] = useState('')
  const audit = useQuery({queryKey:['audit', job?.id, job?.revision], enabled:!!job && tab === 'history',
    queryFn:() => api<Review[]>(`/extractions/${job?.id}/review-history`)})

  useEffect(() => {
    if (job) {
      setField(null); setSelection(null); setReason(''); setValue(''); setTab('fields')
    }
  }, [job?.id])

  const upload = useMutation({
    mutationFn: (file: File) => {
      const form = new FormData()
      form.set('file', file)
      return api<Doc>('/documents', {method:'POST', body:form})
    },
    onSuccess: (doc) => { setUploaded(doc); setSourceMode('upload'); setJob(null); setComparison(null); notify('Document ready') },
  })
  const run = useMutation({
    mutationFn: async () => {
      if (!selected || !source.trim()) throw new Error('Select a schema and add source text')
      const doc = isUploaded ? uploaded : await post<Doc>('/documents/text', {text:source})
      const options = {document_id:doc.id, version_id:versionId || selected.latest.id, method, provider}
      return compare ? post<Job[]>('/extractions/compare', {...options, compare_with:compare})
                     : [await post<Job>('/extractions', options)]
    },
    onSuccess: ([first, second]) => {
      setJob(first); setComparison(second ?? null); setField(null); setSelection(null); setTab('fields')
      cache.invalidateQueries({queryKey:['history']})
      notify(first.status === 'completed' ? 'Extraction complete' : 'Extraction needs attention')
    },
  })
  const review = useMutation({
    mutationFn: ({action, correction}: {action: string; correction?: Value}) =>
      post<Job>(`/extractions/${job?.id}/review`, {action, field, revision:job?.revision, value:correction,
        reason, reviewer, start:selection?.start, end:selection?.end}),
    onSuccess: (updated) => {
      setJob(updated); setSelection(null); setReason(''); cache.invalidateQueries({queryKey:['history']})
      notify('Review saved')
    },
  })
  function openField(name: string) {
    setField(name); setSelection(null); setReason(''); setShowInspector(true)
    const previous = job?.current.fields[name]
    const previousValue = previous?.value
    setValue(previous?.value_text ?? (previousValue == null ? '' : typeof previousValue === 'string' ? previousValue : JSON.stringify(previousValue)))
  }
  function correct() {
    setActionError(null)
    review.mutate({action:'correct', correction:value})
  }
  function exportJob(format: 'json' | 'csv') {
    if (!job) return
    setActionError(null)
    download(`/extractions/${job.id}/export?format=${format}&variant=${exportVariant}`, `extractai-${exportVariant}.${format}`)
      .catch(setActionError)
  }
  const doc = job?.document ?? uploaded
  const headline = job ? job.schema.definition.name : 'Extraction workspace'
  const availableCompare = (Object.keys(METHODS) as Method[]).filter(key => key !== method)
  const recordJson = job?.current.record_json ?? JSON.stringify(job?.current.values ?? {}, null, 2)
  const completed = job ? Object.values(job.current.fields).filter(item => item.value !== null).length : 0

  return <>
    <header className="page-head">
      <div><div className="eyebrow"><ScanLine size={15}/> WORKSPACE</div><h1>{headline}</h1>
        <p>Extract structured data, check source evidence, and review each field.</p></div>
      <div className="head-actions">
        {job ? <button className="button secondary" onClick={() => {setJob(null); setComparison(null); setField(null); setReason('')}}>
          <RotateCcw size={16}/> New run
        </button> : <button className="button secondary" disabled={!template || run.isPending} onClick={() => {
          setSourceMode('paste'); setText(template?.sample ?? ''); setUploaded(null); setJob(null)
        }}><FlaskConical size={16}/> Load sample</button>}
        <button className="button primary" disabled={!source.trim() || !selected || run.isPending} onClick={() => run.mutate()}>
          {run.isPending ? <LoaderCircle className="spin" size={17}/> : <Play size={16}/>} {run.isPending ? 'Extracting…' : 'Run extraction'}
        </button>
      </div>
    </header>
    <ErrorBanner error={upload.error ?? run.error ?? review.error ?? actionError}/>
    <div className="toolbar">
      <label>Extraction schema <span className="select-wrap"><select value={selected?.id ?? ''} onChange={e => {
        setSchema(e.target.value); setVersionId('')
      }}><option value="" disabled>Select a schema</option>{schemas.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}</select><ChevronDown size={15}/></span></label>
      <label>Version <span className="select-wrap"><select value={versionId || selected?.latest.id || ''} onChange={e => setVersionId(e.target.value)}>
        {(versions.data ?? (selected ? [selected.latest] : [])).map(item => <option key={item.id} value={item.id}>v{item.version}</option>)}
      </select><ChevronDown size={15}/></span></label>
      <label>Method <span className="select-wrap"><select value={method} onChange={e => {
        const next = e.target.value as Method
        setMethod(next); if (compare === next) setCompare('')
      }}>{Object.entries(METHODS).map(([key, title]) => <option key={key} value={key}>{title}</option>)}</select><ChevronDown size={15}/></span></label>
      <label>Compare with <span className="select-wrap"><select value={compare} onChange={e => setCompare(e.target.value as Method | '')}>
        <option value="">None</option>{availableCompare.map(key => <option key={key} value={key}>{METHODS[key]}</option>)}
      </select><ChevronDown size={15}/></span></label>
      {(method === 'llm' || method === 'hybrid' || compare === 'llm' || compare === 'hybrid') &&
        <label>Provider <span className="select-wrap"><select value={provider} onChange={e => setProvider(e.target.value as Provider)}>
          <option value="mock">Mock · simulated</option><option value="ollama" disabled={!modelOptions.data?.some(item => item.id === 'ollama' && item.configured)}>Ollama · local</option>
        </select><ChevronDown size={15}/></span></label>}
    </div>
    {job?.current.warnings.map((warning) => <div className="warning" role="status" key={warning}>{warning}</div>)}
    <div className={`workspace-grid ${!showSource ? 'no-source' : ''} ${!showInspector ? 'no-inspector' : ''}`}>
      <section className="panel source-panel">
        <div className="panel-title"><FileText size={18}/><h2>Source document</h2><button className="icon-btn" aria-label={showSource ? 'Collapse source' : 'Expand source'} onClick={() => setShowSource(!showSource)}><ChevronDown className={showSource ? '' : 'rotate'} size={18}/></button></div>
        {showSource && <>
          {job ? <div className="source-display"><div className="meta-line">{job.document.name}<Badge text="ready"/></div>
            <SourceHighlight text={job.document.text} start={evidence?.start} end={evidence?.end}/></div> : <>
            <div className="mini-tabs">
              <button className={sourceMode === 'paste' ? 'active' : ''} onClick={() => setSourceMode('paste')}><AlignLeft size={15}/> Paste text</button>
              <button className={sourceMode === 'upload' ? 'active' : ''} onClick={() => setSourceMode('upload')}><UploadCloud size={15}/> Upload file</button>
            </div>
            {sourceMode === 'paste' ? <textarea className="source-input" maxLength={48000} value={text} onChange={e => setText(e.target.value)}
              aria-label="Source text" placeholder="Paste an invoice, employment record, or other text here…" /> :
              <div className="upload-zone" onDragOver={e => e.preventDefault()} onDrop={e => {
                e.preventDefault(); const file = e.dataTransfer.files[0]; if (file && !upload.isPending) upload.mutate(file)
              }}>
                <UploadCloud size={26}/><strong>{uploaded?.name ?? 'Drop a document here'}</strong><span>TXT or text-based PDF · up to 5 MiB</span>
                <button className="button secondary" disabled={upload.isPending} onClick={() => fileInput.current?.click()}>{upload.isPending ? 'Reading…' : 'Choose file'}</button>
                <input type="file" accept=".pdf,.txt" ref={fileInput} hidden onChange={e => {
                  const file = e.target.files?.[0]; if (file) upload.mutate(file); e.target.value = ''
                }}/>
                {uploaded && <SourceHighlight text={uploaded.text}/>}
              </div>}
          </>}
          <footer className="panel-foot"><span>{(job ? doc?.metadata.characters : Array.from(source).length)?.toLocaleString() ?? 0} characters</span>
            <span>{job ? doc?.metadata.token_estimate : Math.ceil(source.length / 4)} est. tokens</span>
            {!!doc?.metadata.page_count && <span>{doc.metadata.page_count} pages</span>}</footer>
        </>}
      </section>
      <section className="panel results-panel">
        <div className="panel-title"><ListChecks size={18}/><h2>Extracted fields</h2>{job && <Badge text={job.status}/>}</div>
        <div className="mini-tabs">
          <button className={tab === 'fields' ? 'active' : ''} onClick={() => setTab('fields')}>Fields {job && <span className="small-count">{completed}</span>}</button>
          <button className={tab === 'json' ? 'active' : ''} onClick={() => setTab('json')}><Braces size={15}/> JSON</button>
          <button className={tab === 'history' ? 'active' : ''} onClick={() => setTab('history')}>Review history</button>
        </div>
        {!job ? <div className="empty-panel"><div className="empty-icon"><ListChecks size={24}/></div><strong>No extraction results yet</strong>
          <p>Load a sample or add a source, then run extraction.</p></div> :
          tab === 'json' ? <div className="panel-inner">
            <button className="button secondary small" onClick={() => navigator.clipboard.writeText(recordJson)
              .then(() => notify('JSON copied')).catch(setActionError)}><Clipboard size={15}/> Copy JSON</button>
            <pre className="code">{recordJson}</pre>
            {job.original.raw_model !== null && <details><summary>Original model output</summary>
              <div className="chips"><Badge text={job.original.json_valid ? 'valid JSON' : 'JSON check unavailable or failed'}/>
                {job.original.response_valid !== undefined && <Badge text={job.original.response_valid ? 'valid candidate shape' : 'candidate shape check unavailable or failed'}/>}</div>
              <pre className="code">{job.original.raw_model}</pre></details>}
          </div> : tab === 'history' ? <div className="panel-inner">
            <ErrorBanner error={audit.error}/>{audit.isPending && <p>Loading history…</p>}
            {audit.data?.length === 0 && <p className="muted">Review actions appear here.</p>}
            {audit.data?.map(item => <article className="audit-item" key={item.id}><strong>{label(item.action)} · {item.field ? label(item.field) : 'Record'}</strong>
              <p>{item.reason || '—'}</p><span className="muted">{item.reviewer} · {new Date(item.created_at).toLocaleString()}</span>
              {item.before && <div className="mono">{show(item.before.value)} → {show(item.after?.value)}</div>}</article>)}
          </div> : <div className="result-list">
            {comparison && <div className="compare-title">Comparison · {METHODS[comparison.method]} · {comparison.duration_ms} ms · {comparison.provider ?? 'local'}</div>}
            {job.schema.definition.fields.map(item => {
              const result = job.current.fields[item.name]
              const other = comparison?.current.fields[item.name]
              return <button key={item.name} className={`result-row ${field === item.name ? 'selected' : ''}`} onClick={() => openField(item.name)}>
                <span><strong>{item.label || label(item.name)}</strong><small>{item.type}{item.required ? ' · required' : ''}</small></span>
                <span><span className="row-value">{Array.isArray(result.value) ? `${result.value.length} ${result.value.length === 1 ? 'item' : 'items'}`
                  : result.value_text ?? show(result.value)}</span>{other && <small>{METHODS[comparison!.method]} · {show(other.value)} · {label(other.status)}
                  {result.value !== null && JSON.stringify(result.value) === JSON.stringify(other.value) ? ' · agrees' : ''}</small>}</span>
                <Badge text={!result.schema_valid && result.value !== null ? 'invalid' : result.status}/></button>
            })}
          </div>}
        {job && <footer className="panel-foot"><span>{job.duration_ms.toLocaleString()} ms</span><span>{METHODS[job.method]}</span>
          {job.provider && <span>{job.provider === 'mock' ? 'Simulated mock' : 'Local Ollama'}</span>}
          {job.original.metrics.input_tokens !== null && <span>{job.original.metrics.input_tokens} in / {job.original.metrics.output_tokens ?? '—'} out</span>}
          <span>API cost {job.original.metrics.estimated_cost === 0 ? '$0' : '—'}</span></footer>}
      </section>
      <section className="panel inspect-panel">
        <div className="panel-title"><PanelRight size={18}/><h2>Validation inspector</h2><button className="icon-btn" aria-label={showInspector ? 'Collapse inspector' : 'Expand inspector'} onClick={() => setShowInspector(!showInspector)}><ChevronDown className={showInspector ? '' : 'rotate'} size={18}/></button></div>
        {showInspector && (!job ? <div className="empty-panel"><div className="empty-icon"><ScanLine size={24}/></div><strong>Evidence and validation</strong>
          <p>Select a field after extraction to see its source and review status.</p></div> :
          <div className="panel-inner inspector-body">
            {field && currentField ? <>
              <div className="spread"><strong>{definition?.label || label(field)}</strong><Badge text={currentField.status}/></div>
              <dl className="facts"><dt>Original value</dt><dd>{show(job.original.fields[field]?.raw)}</dd>
                <dt>Current value</dt><dd>{currentField.value_text ?? show(currentField.value)}</dd><dt>Method</dt><dd>{currentField.method ?? '—'}</dd>
                <dt>Schema</dt><dd>{currentField.schema_valid ? 'Pass' : 'Review'}</dd>
                <dt>Business rules</dt><dd>{currentField.business_valid ? 'Pass' : 'Review'}</dd>
                <dt>Evidence</dt><dd>{evidence ? label(evidence.evidence) : '—'}</dd></dl>
              {evidence?.quote && <blockquote>{evidence.quote}<small>{evidence.page ? `Page ${evidence.page} · ` : ''}{evidence.start ?? '—'}–{evidence.end ?? '—'}</small></blockquote>}
              {currentField.candidates.length > 0 && <details><summary>Candidates ({currentField.candidates.length})</summary>
                {currentField.candidates.map((item, i) => <button className="candidate" key={i} onClick={() => setSelection(item)}>
                  <span>{show(item.raw)}</span><small>{item.method} · {label(item.evidence)}</small></button>)}</details>}
              <div className="review-controls"><label>Corrected value<input value={value} onChange={e => setValue(e.target.value)}/></label>
                <label>Reason or comment<textarea value={reason} onChange={e => setReason(e.target.value)} rows={2}/></label>
                <label>Reviewer<input value={reviewer} onChange={e => setReviewer(e.target.value)}/></label>
                <div className="button-row"><button className="button primary small" disabled={!reason.trim() || review.isPending} onClick={correct}>Save correction</button>
                  <button className="button secondary small" disabled={review.isPending || currentField.value === null} onClick={() => review.mutate({action:'approve'})}>Verify</button></div>
                <div className="button-row">
                  {(['missing','not_applicable','reject','comment'] as const).map(action => <button key={action} className="button secondary small"
                    disabled={!reason.trim() || review.isPending} onClick={() => review.mutate({action})}>{label(action)}</button>)}</div>
              </div>
            </> : <div className="spread"><strong>Record validation</strong><Badge text={job.review_status}/></div>}
            {issues.length > 0 ? <ul className="issues">{issues.map((issue, index) => <li key={index}><strong>{label(issue.field)} · {issue.layer}</strong><span>{issue.message}</span></li>)}</ul>
              : <p className="validation-ok"><Check size={16}/> No validation issues {field ? 'for this field' : 'reported'}.</p>}
            {field && <button className="button secondary small" onClick={() => {setField(null); setSelection(null); setReason('')}}>View all issues</button>}
            {!field && <div className="review-controls">
              <label>Record comment<textarea rows={2} value={reason} onChange={e => setReason(e.target.value)}/></label>
              <label>Reviewer<input value={reviewer} onChange={e => setReviewer(e.target.value)}/></label>
              <div className="button-row"><button className="button primary small" disabled={review.isPending || job.review_status === 'approved'}
                onClick={() => review.mutate({action:'approve_record'})}><Check size={15}/> Approve record</button>
              <button className="button secondary small" disabled={!reason.trim() || review.isPending} onClick={() => review.mutate({action:'comment'})}>Add comment</button></div>
              <label>Export data <span className="select-wrap"><select value={exportVariant} onChange={e => setExportVariant(e.target.value as typeof exportVariant)}>
                <option value="reviewed">Reviewed · approved records</option><option value="normalized">Normalized · original run</option><option value="raw">Raw · original run</option>
              </select><ChevronDown size={15}/></span></label>
              <div className="button-row">{(['json','csv'] as const).map(format => <button key={format} className="button secondary small"
                disabled={exportVariant === 'reviewed' && job.review_status !== 'approved'} onClick={() => exportJob(format)}><Download size={15}/>{format.toUpperCase()}</button>)}</div>
            </div>}
          </div>)}
      </section>
    </div>
  </>
}
