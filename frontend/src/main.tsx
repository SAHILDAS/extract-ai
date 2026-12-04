import { StrictMode, useEffect, useState } from 'react'
import { createRoot } from 'react-dom/client'
import { QueryClient, QueryClientProvider, useQuery } from '@tanstack/react-query'
import { BookOpen, Braces, Check, CircleHelp, FileStack, FlaskConical, History, LayoutDashboard, ListChecks, Menu, Moon, ScanLine, Sun, X } from 'lucide-react'
import { api } from './api'
import type { Job, Schema } from './api'
import { ErrorBanner, Workspace } from './workspace'
import { EvaluationPage, HistoryPage, Learning, NerPage, SchemaBuilder, Templates } from './pages'
import { Overview } from './overview'
import './styles.css'

const links = [
  {id:'overview', title:'Overview', icon:LayoutDashboard},
  {id:'workspace', title:'Extraction workspace', icon:ScanLine},
  {id:'schemas', title:'Schema builder', icon:Braces},
  {id:'templates', title:'Templates', icon:FileStack},
  {id:'ner', title:'NER playground', icon:FlaskConical},
  {id:'review', title:'Review queue', icon:ListChecks},
  {id:'history', title:'Extraction history', icon:History},
  {id:'evaluation', title:'Evaluation', icon:FlaskConical},
  {id:'learn', title:'AI learning center', icon:BookOpen},
] as const
type Page = (typeof links)[number]['id']
const initialPage = (): Page => links.find(link => link.id === location.hash.slice(1))?.id ?? 'overview'

function App() {
  const [page, setPage] = useState<Page>(initialPage)
  const [theme, setTheme] = useState(() => localStorage.getItem('extractai-theme') ?? 'light')
  const [mobileOpen, setMobileOpen] = useState(false)
  const [job, setJob] = useState<Job | null>(null)
  const [template, setTemplate] = useState<Schema | null>(null)
  const [toast, setToast] = useState('')
  const [lastToast, setLastToast] = useState(0)
  const schemas = useQuery({queryKey:['schemas'], queryFn:() => api<Schema[]>('/schemas')})
  const templates = useQuery({queryKey:['templates'], queryFn:() => api<Schema[]>('/templates')})
  useEffect(() => {
    function changePage() {setPage(initialPage())}
    window.addEventListener('hashchange',changePage)
    return () => window.removeEventListener('hashchange',changePage)
  },[])
  useEffect(() => {document.documentElement.dataset.theme = theme; localStorage.setItem('extractai-theme',theme)},[theme])
  useEffect(() => {
    if (!toast) return
    const timer = setTimeout(() => setToast(''),3200)
    return () => clearTimeout(timer)
  },[toast,lastToast])
  function notify(msg: string) {setToast(msg); setLastToast(Date.now())}
  function go(next: Page) {setPage(next); location.hash = next; setMobileOpen(false)}
  function open(job: Job) {setJob(job); setTemplate(null); go('workspace')}
  function useTemplate(item: Schema) {setTemplate(item); setJob(null); go('workspace')}
  return <div className="shell">
    <aside className={`sidebar ${mobileOpen ? 'visible' : ''}`}>
      <a className="brand" href="#overview" onClick={() => go('overview')}><span className="brand-mark"><ScanLine size={24}/></span><span>Extract<span>AI</span><small>EXTRACTION STUDIO</small></span></a>
      <nav aria-label="Main navigation">
        <div className="nav-label">Workspace</div>
        {links.slice(0,5).map(({id,title,icon:Icon}) => <a href={`#${id}`} key={id} aria-current={page === id ? 'page' : undefined}
          className={page === id ? 'active' : ''} onClick={() => go(id)}><Icon size={18}/>{title}</a>)}
        <div className="nav-label">Operations</div>
        {links.slice(5,8).map(({id,title,icon:Icon}) => <a href={`#${id}`} key={id} aria-current={page === id ? 'page' : undefined}
          className={page === id ? 'active' : ''} onClick={() => go(id)}><Icon size={18}/>{title}</a>)}
        <div className="nav-label">Resources</div>
        <a href="#learn" aria-current={page === 'learn' ? 'page' : undefined} className={page === 'learn' ? 'active' : ''}
          onClick={() => go('learn')}><BookOpen size={18}/>AI learning center</a>
      </nav>
      <footer className="sidebar-foot"><span><i/> Local workspace</span><span>ExtractAI v0.1</span></footer>
    </aside>
    {mobileOpen && <button aria-label="Close menu" className="backdrop" onClick={() => setMobileOpen(false)}/>}
    <div className="area">
      <div className="topbar"><div>
        <button className="icon-btn menu-toggle" aria-label="Toggle navigation" onClick={() => setMobileOpen(!mobileOpen)}><Menu size={21}/></button>
        <span className="breadcrumb-root">ExtractAI</span><span className="slash">/</span><strong>{links.find(link => link.id === page)?.title}</strong>
      </div><div>
        <button className="icon-btn" title="AI learning center" aria-label="Open AI learning center" onClick={() => go('learn')}><CircleHelp size={20}/></button>
        <button className="icon-btn" aria-label={theme === 'light' ? 'Use dark theme' : 'Use light theme'} onClick={() => setTheme(theme === 'light' ? 'dark' : 'light')}>
          {theme === 'light' ? <Moon size={19}/> : <Sun size={19}/>}</button>
      </div></div>
      <main id="main">
        {['workspace','schemas','templates','history','review'].some(id => id === page) && <ErrorBanner error={schemas.error ?? templates.error}/>}
        {page === 'overview' && <Overview/>}
        {page === 'workspace' && <Workspace key={template?.id ?? 'overview'} initialTemplate={template}
          schemas={schemas.data ?? []} templates={templates.data ?? []} job={job} setJob={setJob} notify={notify}/>}
        {page === 'schemas' && <SchemaBuilder schemas={schemas.data ?? []} templates={templates.data ?? []} notify={notify}/>}
        {page === 'templates' && <Templates templates={templates.data ?? []} open={useTemplate}/>}
        {page === 'ner' && <NerPage/>}
        {(page === 'review' || page === 'history') && <HistoryPage key={page} schemas={schemas.data ?? []} reviewOnly={page === 'review'} open={open} notify={notify}/>}
        {page === 'evaluation' && <EvaluationPage/>}
        {page === 'learn' && <Learning/>}
      </main>
    </div>
    {toast && <div className="toast" role="status"><Check size={18}/>{toast}<button className="icon-btn" aria-label="Dismiss notification" onClick={() => setToast('')}><X size={17}/></button></div>}
  </div>
}

const cache = new QueryClient({defaultOptions:{queries:{retry:false, staleTime:15_000}}})
createRoot(document.getElementById('root')!).render(<StrictMode><QueryClientProvider client={cache}><App/></QueryClientProvider></StrictMode>)
