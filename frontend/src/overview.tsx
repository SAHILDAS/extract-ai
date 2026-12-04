import { Braces, CheckCircle2, Database, FileScan, FileText, FlaskConical, Layers3, ListChecks, ScanLine, ShieldCheck, Workflow } from 'lucide-react'

const stages = [
  {icon:FileText, title:'Bring a source', description:'Paste text or upload a TXT or text-based PDF. Choose a template or define your own fields.'},
  {icon:ScanLine, title:'Extract candidates', description:'Compare rules, spaCy named entity recognition, and local LLM extraction on the same source.'},
  {icon:ListChecks, title:'Validate and review', description:'Check types, business rules, and source evidence. Resolve uncertain values and keep a record of corrections.'},
  {icon:Braces, title:'Export the record', description:'Approve the reviewed record and download JSON or CSV for downstream use.'},
]

const possibilities = [
  {icon:FileScan, title:'Read more document formats', description:'OCR and layout-aware parsing could open up scanned forms, receipts, and PDFs with complex tables.'},
  {icon:Workflow, title:'Process documents in batches', description:'Queues and review prioritization could help teams handle larger volumes and focus on the fields that need attention.'},
  {icon:Database, title:'Connect to downstream systems', description:'Approved records could feed accounting, onboarding, or data pipelines with schema versions and review history attached.'},
  {icon:ShieldCheck, title:'Support team review', description:'Role-based access, retention controls, and shared review queues could support sensitive workflows and auditable approvals.'},
]

export function Overview() {
  return <div className="overview">
    <section className="overview-hero" aria-labelledby="overview-title">
      <div className="overview-copy">
        <p className="overview-kicker"><ScanLine size={16}/> Structured data extraction</p>
        <h1 id="overview-title">From documents to data you can review.</h1>
        <p>ExtractAI turns unstructured text into structured records. Every field can be checked against its source, validated against a schema, and corrected before export.</p>
        <div className="button-row">
          <a className="button overview-primary" href="#workspace"><ScanLine size={17}/> Open extraction workspace</a>
          <a className="button overview-secondary" href="#templates">Browse templates</a>
        </div>
      </div>
      <figure className="overview-example">
        <figcaption>Synthetic invoice example</figcaption>
        <div className="example-source"><span><FileText size={15}/> Source text</span><p>Invoice number: <mark>SYN-2026-014</mark><br/>Due date: 30 March 2026<br/>Total: <mark>₹5,900</mark></p></div>
        <div className="example-record"><span><Braces size={15}/> Normalized fields</span><pre>{'{\n  "invoice_number": "SYN-2026-014",\n  "payment_due_date": "2026-03-30",\n  "total_amount": 5900,\n  "currency": "INR"\n}'}</pre></div>
        <div className="example-status"><CheckCircle2 size={16}/> Source values preserved for review</div>
      </figure>
    </section>

    <section className="overview-about panel" aria-labelledby="why-extractai">
      <div className="overview-about-copy"><h2 id="why-extractai">Why ExtractAI exists</h2>
        <p>Invoices, contact records, and employment documents carry information people can read but downstream systems need in consistent fields. ExtractAI is a local workspace for turning those documents into records while keeping the original text and each review decision available.</p>
      </div>
      <div className="overview-principle"><Layers3 size={21}/><h3>Extraction and validation are separate steps</h3>
        <p>A total can be a valid number and appear in the document while still belonging to the wrong field. Schema checks, source evidence, and human review each answer a different question.</p>
      </div>
    </section>

    <section className="overview-section" aria-labelledby="overview-workflow">
      <h2 id="overview-workflow">How it works</h2>
      <div className="overview-steps">{stages.map(({icon:Icon,title,description}) => <article className="panel overview-step" key={title}>
        <span className="overview-icon"><Icon size={21}/></span><h3>{title}</h3><p>{description}</p>
      </article>)}</div>
    </section>

    <section className="overview-benchmark panel" aria-labelledby="overview-benchmark">
      <div><h2 id="overview-benchmark">What we measured</h2>
        <p>Across 21 labeled synthetic records, rules captured more expected fields than the tested local model, even though the model returned valid JSON in every case.</p>
        <a className="button secondary" href="#evaluation"><FlaskConical size={16}/> Open evaluation</a>
      </div>
      <dl>
        <div><dt>Rule-based micro F1</dt><dd>93.0%</dd></div>
        <div><dt>Ollama Qwen micro F1</dt><dd>47.7%</dd></div>
      </dl>
    </section>

    <section className="overview-section" aria-labelledby="overview-future">
      <h2 id="overview-future">Where this could go</h2>
      <p>Possible next steps for a project that currently runs locally for one user.</p>
      <div className="overview-future">{possibilities.map(({icon:Icon,title,description}) => <article className="panel overview-opportunity" key={title}>
        <span className="overview-icon"><Icon size={21}/></span><div><h3>{title}</h3><p>{description}</p></div>
      </article>)}</div>
    </section>
  </div>
}
