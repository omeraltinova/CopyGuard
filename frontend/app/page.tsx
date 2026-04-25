'use client';

import { ChangeEvent, FormEvent, useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  AlertTriangle, CheckCircle2, FileUp, Flag, Moon, Pencil, Plus, RefreshCw,
  Search, Settings, Sun, Trash2, X,
} from 'lucide-react';
import { apiForm, apiGet, apiJson } from '@/lib/api';

/* ------------------------------------------------------------------ */
/*  Types                                                              */
/* ------------------------------------------------------------------ */

type Course = {
  id: string; name: string; instructor_name: string | null;
  assignment_count: number; assignments?: Assignment[];
};
type Assignment = {
  id: string; course_id: string; title: string; description: string | null;
  status: string; progress: number; submission_count: number; pair_count: number;
  submissions?: Submission[];
};
type Submission = {
  id: string; student_name: string; filename: string; text_length: number;
};
type Span = {
  a_start: number; a_end: number; b_start: number; b_end: number; kind: string;
};
type Pair = {
  id: string; submission_a_name: string; submission_b_name: string;
  submission_a_filename: string; submission_b_filename: string;
  minhash_score: number | null; embedding_score: number | null;
  llm_category: string | null; llm_confidence: number | null; llm_explanation: string | null;
  matched_spans: Span[]; reviewed: boolean; flagged: boolean;
};
type PairDetail = Pair & { submission_a_text: string; submission_b_text: string };

type AppSettings = {
  llm:     { model: string; api_key: string | null; api_base: string | null; max_tokens: number; temperature: number };
  embedding:{ mode: string; local_model: string; api_model: string; api_key: string | null };
  thresholds:{ minhash_jaccard: number; embedding_cosine: number; llm_trigger_minhash: number; llm_trigger_embedding: number };
};

/* ------------------------------------------------------------------ */
/*  Home                                                               */
/* ------------------------------------------------------------------ */

export default function Home() {
  /* ---- state ---- */
  const [courses, setCourses]               = useState<Course[]>([]);
  const [selectedCourseId, setScId]         = useState('');
  const [selectedAssignmentId, setSaId]     = useState('');
  const [courseName, setCourseName]         = useState('');
  const [assignmentTitle, setAtitle]        = useState('');
  const [showCourseInput, setShowCIn]       = useState(false);
  const [showAssignmentInput, setShowAIn]   = useState(false);
  const [assignment, setAssignment]          = useState<Assignment | null>(null);
  const [pairs, setPairs]                   = useState<Pair[]>([]);
  const [selectedPair, setSelectedPair]      = useState<PairDetail | null>(null);
  const [files, setFiles]                   = useState<FileList | null>(null);
  const [busy, setBusy]                     = useState(false);
  const [message, setMessage]               = useState('');
  const [error, setError]                   = useState('');
  const [dark, setDark]                     = useState(false);
  const [editCourseId, setEditCourseId]          = useState('');
  const [editCourseName, setEditCourseName]      = useState('');
  const [editAssignmentId, setEditAssignmentId]  = useState('');
  const [editAssignmentTitle, setEditAssignmentTitle]= useState('');
  const [settingsShow, setSettingsShow]     = useState(false);

  const toastTimer = useRef<ReturnType<typeof setTimeout>>();

  /* theme hydration */
  useEffect(() => {
    const s = localStorage.getItem('theme');
    const prefers = window.matchMedia('(prefers-color-scheme: dark)').matches;
    setDark(s === 'dark' || (!s && prefers));
  }, []);
  useEffect(() => {
    document.documentElement.classList.toggle('dark', dark);
    localStorage.setItem('theme', dark ? 'dark' : 'light');
  }, [dark]);

  /* load courses once */
  useEffect(() => { void refreshCourses(); }, []);
  useEffect(() => {
    if (!selectedAssignmentId) { setAssignment(null); setPairs([]); setSelectedPair(null); return; }
    void refreshAssignment(selectedAssignmentId);
    void refreshPairs(selectedAssignmentId);
  }, [selectedAssignmentId]);

  /* toast auto-dismiss */
  useEffect(() => { (message || error) ? startToast() : undefined; }, [message, error]);
  function startToast() {
    clearTimeout(toastTimer.current);
    toastTimer.current = setTimeout(() => { setMessage(''); setError(''); }, 4500);
    return () => clearTimeout(toastTimer.current);
  }

  const selectedCourse = useMemo(() => courses.find(c => c.id === selectedCourseId), [courses, selectedCourseId]);

  /* ---- API helpers ---- */
  async function refreshCourses() {
    const data = await apiGet<Course[]>('/api/courses');
    setCourses(data);
    if (!selectedCourseId && data.length) {
      setScId(data[0].id);
      const d = await apiGet<Course>(`/api/courses/${data[0].id}`);
      setCourses(prev => prev.map(c => c.id === d.id ? d : c));
    }
  }
  async function refreshSelCourse() {
    if (!selectedCourseId) return;
    const d = await apiGet<Course>(`/api/courses/${selectedCourseId}`);
    setCourses(prev => prev.map(c => c.id === d.id ? d : c));
  }
  async function refreshAssignment(aid: string) { setAssignment(await apiGet<Assignment>(`/api/assignments/${aid}`)); }
  async function refreshPairs(aid: string) { setPairs(await apiGet<Pair[]>(`/api/assignments/${aid}/pairs`)); }

  async function runAction(fn: () => Promise<void>) {
    setBusy(true); setError('');
    try { await fn(); } catch (e) { setError(e instanceof Error ? e.message : 'Beklenmeyen hata.'); }
    finally { setBusy(false); }
  }

  /* ---- actions ---- */
  async function createCourse(e: FormEvent) { e.preventDefault();
    await runAction(async () => {
      const c = await apiJson<Course>('/api/courses','POST',{name:courseName});
      setCourseName(''); setShowCIn(false); setScId(c.id);
      await refreshCourses(); setMessage('Ders oluşturuldu.');
    });
  }
  async function createAssignment(e: FormEvent) { e.preventDefault();
    if (!selectedCourseId) return;
    await runAction(async () => {
      const a = await apiJson<Assignment>(`/api/courses/${selectedCourseId}/assignments`,'POST',{title:assignmentTitle});
      setAtitle(''); setShowAIn(false); setSaId(a.id);
      await refreshSelCourse(); setMessage('Ödev oluşturuldu.');
    });
  }
  async function deleteCourse(cid: string, ev: React.MouseEvent) { ev.stopPropagation();
    await runAction(async () => {
      await apiJson(`/api/courses/${cid}`,'DELETE');
      if (selectedCourseId === cid) { setScId(''); setSaId(''); setAssignment(null); setPairs([]); setSelectedPair(null); }
      await refreshCourses(); setMessage('Ders silindi.');
    });
  }
  async function deleteAssignment(aid: string, ev: React.MouseEvent) { ev.stopPropagation();
    await runAction(async () => {
      await apiJson(`/api/assignments/${aid}`,'DELETE');
      if (selectedAssignmentId === aid) { setSaId(''); setAssignment(null); setPairs([]); setSelectedPair(null); }
      await refreshSelCourse(); setMessage('Ödev silindi.');
    });
  }
  async function deleteSubmission(sid: string) {
    await runAction(async () => {
      await apiJson(`/api/submissions/${sid}`,'DELETE');
      if (selectedAssignmentId) { await refreshAssignment(selectedAssignmentId); await refreshSelCourse(); }
      setMessage('Dosya silindi.');
    });
  }
  async function renameCourse(cid: string) {
    if (!editCourseName.trim()) return;
    await runAction(async () => {
      await apiJson(`/api/courses/${cid}`,'PATCH',{name:editCourseName});
      setEditCourseId(''); setEditCourseName(''); await refreshCourses(); setMessage('Ders adı güncellendi.');
    });
  }
  async function renameAssignment(aid: string) {
    if (!editAssignmentTitle.trim()) return;
    await runAction(async () => {
      await apiJson(`/api/assignments/${aid}`,'PATCH',{title:editAssignmentTitle});
      setEditAssignmentId(''); setEditAssignmentTitle('');
      if (selectedAssignmentId === aid) await refreshAssignment(aid);
      await refreshSelCourse(); setMessage('Ödev adı güncellendi.');
    });
  }
  async function uploadFiles(e: FormEvent) { e.preventDefault();
    if (!selectedAssignmentId || !files?.length) return;
    await runAction(async () => {
      const fd = new FormData(); Array.from(files).forEach(f => fd.append('files',f));
      await apiForm(`/api/assignments/${selectedAssignmentId}/submissions`,fd);
      setFiles(null); await refreshAssignment(selectedAssignmentId); await refreshSelCourse();
      setMessage('Dosyalar yüklendi.');
    });
  }
  async function analyze() {
    if (!selectedAssignmentId) return;
    await runAction(async () => {
      await apiJson(`/api/assignments/${selectedAssignmentId}/analyze`,'POST');
      setMessage('Analiz başlatıldı.');
      for (let i=0;i<30;i++) {
        const s = await apiGet<{status:string;progress:number}>(`/api/assignments/${selectedAssignmentId}/status`);
        setAssignment(cur => cur ? {...cur, status:s.status, progress:s.progress} : cur);
        if (s.status==='completed'||s.status==='failed') break;
        await new Promise(r=>setTimeout(r,800));
      }
      await refreshAssignment(selectedAssignmentId); await refreshPairs(selectedAssignmentId); await refreshSelCourse();
      setMessage('Analiz tamamlandı.');
    });
  }
  async function openPair(pid: string) {
    await runAction(async () => {
      setSelectedPair(await apiGet<PairDetail>(`/api/pairs/${pid}`));
      setMessage('Eşleşme detayı açıldı.');
    });
  }
  async function updatePair(pid: string, patch: Partial<Pair>) {
    await runAction(async () => {
      await apiJson(`/api/pairs/${pid}`,'PATCH',patch);
      if (selectedAssignmentId) await refreshPairs(selectedAssignmentId);
      if (selectedPair?.id===pid) setSelectedPair({...selectedPair,...patch});
    });
  }

  /* select course (with assignment-count safe) */
  const selectCourse = useCallback(async (cid: string) => {
    setScId(cid); setSaId('');
    const d = await apiGet<Course>(`/api/courses/${cid}`);
    setCourses(prev => prev.map(c => c.id === d.id ? d : c));
  }, []);

  /* ---- render ---- */
  return (
    <main className="relative min-h-screen bg-paper text-ink dark:bg-surface-dark dark:text-text-primary-dark">
      {/* NAVBAR */}
      <nav className="sticky top-0 z-20 border-b border-ink/15 bg-paper/90 px-4 py-2 backdrop-blur-sm lg:px-6 dark:border-text-primary-dark/15 dark:bg-surface-dark/90">
        <div className="mx-auto flex max-w-[1800px] items-center justify-between gap-4">
          {/* brand */}
          <div className="flex items-center gap-3">
            <div className="flex h-8 w-8 items-center justify-center bg-ink text-paper dark:bg-text-primary-dark dark:text-surface-dark">
              <Search className="h-4 w-4" />
            </div>
            <div>
              <h1 className="text-base font-bold leading-tight tracking-[-0.03em] md:text-lg">Kopya Tespit</h1>
              <p className="text-[10px] uppercase tracking-[0.2em] text-moss dark:text-brass">Local-first</p>
            </div>
          </div>

          {/* breadcrumb */}
          <div className="hidden min-w-0 flex-1 items-center gap-1.5 text-sm md:flex">
            <span className={selectedCourse ? 'font-medium' : 'text-ink/40 dark:text-text-primary-dark/40'}>
              {selectedCourse?.name ?? 'Ders seçilmedi'}
            </span>
            {assignment && (
              <>
                <span className="text-ink/30 dark:text-text-primary-dark/30">·</span>
                <span className="font-medium truncate">{assignment.title}</span>
                <StatusBadge status={assignment.status} />
              </>
            )}
          </div>

          {/* actions */}
          <div className="flex shrink-0 items-center gap-1.5">
            <IconBtn onClick={() => setDark(v=>!v)} title="Tema değiştir">
              {dark ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </IconBtn>
            <IconBtn onClick={() => { setSettingsShow(true); }} title="Ayarlar">
              <Settings className="h-4 w-4" />
            </IconBtn>
            <IconBtn onClick={() => void refreshCourses()} title="Yenile">
              <RefreshCw className="h-4 w-4" />
            </IconBtn>
            <button className="rounded bg-ink px-3 py-1.5 text-[11px] font-medium text-paper transition hover:bg-ink/80 dark:bg-text-primary-dark dark:text-surface-dark dark:hover:opacity-80"
              onClick={async () => {
                try { const r = await apiGet<{ok:boolean}>('/api/health'); setMessage(r.ok ? 'Health: OK' : 'Health: FAIL'); }
                catch { setError('Health: baglanti yok'); }
              }}>
              Health
            </button>
          </div>
        </div>
      </nav>

      {/* MAIN LAYOUT */}
      <div className="mx-auto grid max-w-[1800px] lg:grid-cols-[15rem_1fr]">
        {/* SIDEBAR */}
        <aside className="flex flex-col border-b border-ink/10 bg-parchment/30 lg:sticky lg:top-[53px] lg:h-[calc(100vh-53px)] lg:border-b-0 lg:border-r dark:border-text-primary-dark/10 dark:bg-panel-dark/30">
          <div className="flex-1 overflow-y-auto p-3">
            {/* courses */}
            <div className="mb-5">
              <div className="mb-2 flex items-center justify-between">
                <h2 className="text-[10px] font-bold uppercase tracking-[0.2em] text-moss dark:text-brass">Dersler</h2>
                <IconBtnSm onClick={() => setShowCIn(v=>!v)} title="Yeni ders">
                  {showCourseInput ? <X className="h-3 w-3" /> : <Plus className="h-3 w-3" />}
                </IconBtnSm>
              </div>
              {showCourseInput && (
                <form className="mb-2 flex gap-1.5" onSubmit={e=>void createCourse(e)}>
                  <input autoFocus className="min-w-0 flex-1 rounded border border-ink/20 bg-paper px-2 py-1.5 text-xs outline-none transition focus:border-ink/50 dark:border-text-primary-dark/20 dark:bg-surface-dark dark:text-text-primary-dark dark:focus:border-text-primary-dark/50" placeholder="Ders adı" value={courseName} onChange={e=>setCourseName(e.target.value)} />
                  <button className="rounded bg-ink px-2.5 py-1.5 text-xs font-medium text-paper transition hover:opacity-80 disabled:opacity-40 dark:bg-text-primary-dark dark:text-surface-dark" disabled={busy||!courseName.trim()}>Ekle</button>
                </form>
              )}
              <div className="space-y-0.5">
                {courses.map(course => (
                  <div key={course.id} className={`group flex items-center rounded border transition ${
                    selectedCourseId===course.id ? 'border-ink bg-paper dark:border-text-primary-dark dark:bg-surface-dark' : 'border-transparent hover:border-ink/20 dark:hover:border-text-primary-dark/20'
                  }`}>
                    {editCourseId===course.id ? (
                      <form className="flex flex-1 items-center px-2 py-1" onSubmit={e=>{e.preventDefault();void renameCourse(course.id)}}>
                        <input autoFocus className="w-full bg-transparent text-xs outline-none" value={editCourseName} onChange={e=>setEditCourseName(e.target.value)} onBlur={()=>void renameCourse(course.id)} onKeyDown={e=>{      if(e.key==='Escape'){setEditCourseId('');setEditCourseName('')}}} />
                      </form>
                    ) : (
                      <button className="flex flex-1 items-center justify-between px-2.5 py-2 text-left text-xs" onClick={()=>void selectCourse(course.id)}>
                        <span className="truncate font-medium">{course.name}</span>
                        <span className="ml-1.5 shrink-0 rounded-full bg-ink/10 px-1.5 py-0.5 text-[10px] tabular-nums dark:bg-text-primary-dark/10">{course.assignment_count}</span>
                      </button>
                    )}
                    <button className="mr-0.5 hidden shrink-0 rounded p-1 text-ink/30 transition hover:text-ember group-hover:block dark:text-text-primary-dark/30 dark:hover:text-ember" onClick={ev=>{ev.stopPropagation();setEditCourseId(course.id);setEditCourseName(course.name)}} title="Yeniden adlandır"><Pencil className="h-3 w-3" /></button>
                    <button className="mr-0.5 hidden shrink-0 rounded p-1 text-ink/30 transition hover:text-ember group-hover:block dark:text-text-primary-dark/30 dark:hover:text-ember" onClick={ev=>void deleteCourse(course.id,ev)} title="Sil"><Trash2 className="h-3 w-3" /></button>
                  </div>
                ))}
              </div>
            </div>

            {/* assignments */}
            <div>
              <div className="mb-2 flex items-center justify-between">
                <h2 className="text-[10px] font-bold uppercase tracking-[0.2em] text-moss dark:text-brass">Ödevler</h2>
                <IconBtnSm onClick={() => setShowAIn(v=>!v)} disabled={!selectedCourseId} title="Yeni ödev">
                  {showAssignmentInput ? <X className="h-3 w-3" /> : <Plus className="h-3 w-3" />}
                </IconBtnSm>
              </div>
              {showAssignmentInput && (
                <form className="mb-2 flex gap-1.5" onSubmit={e=>void createAssignment(e)}>
                  <input autoFocus className="min-w-0 flex-1 rounded border border-ink/20 bg-paper px-2 py-1.5 text-xs outline-none transition focus:border-ink/50 dark:border-text-primary-dark/20 dark:bg-surface-dark dark:text-text-primary-dark dark:focus:border-text-primary-dark/50" placeholder="Ödev başlığı" value={assignmentTitle} onChange={e=>setAtitle(e.target.value)} />
                  <button className="rounded bg-ink px-2.5 py-1.5 text-xs font-medium text-paper transition hover:opacity-80 disabled:opacity-40 dark:bg-text-primary-dark dark:text-surface-dark" disabled={busy||!assignmentTitle.trim()||!selectedCourseId}>Ekle</button>
                </form>
              )}
              <div className="space-y-0.5">
                {(selectedCourse?.assignments??[]).map(item => (
                  <div key={item.id} className={`group flex items-center rounded border transition ${
                    selectedAssignmentId===item.id ? 'border-ember bg-paper dark:border-ember/70 dark:bg-surface-dark' : 'border-transparent hover:border-ink/20 dark:hover:border-text-primary-dark/20'
                  }`}>
                    {editAssignmentId===item.id ? (
                      <form className="flex flex-1 items-center px-2 py-1" onSubmit={e=>{e.preventDefault();void renameAssignment(item.id)}}>
                        <input autoFocus className="w-full bg-transparent text-xs outline-none" value={editAssignmentTitle} onChange={e=>setEditAssignmentTitle(e.target.value)} onBlur={()=>void renameAssignment(item.id)} onKeyDown={e=>{      if(e.key==='Escape'){setEditAssignmentId('');setEditAssignmentTitle('')}}} />
                      </form>
                    ) : (
                      <button className="flex flex-1 flex-col px-2.5 py-2 text-left text-xs" onClick={()=>setSaId(item.id)}>
                        <span className="truncate font-medium">{item.title}</span>
                        <span className="mt-0.5 flex items-center gap-1.5 text-[10px] text-ink/50 dark:text-text-primary-dark/50">
                          {item.submission_count} dosya · {item.pair_count} çift
                          <StatusBadge status={item.status} />
                        </span>
                      </button>
                    )}
                    <button className="mr-0.5 hidden shrink-0 rounded p-1 text-ink/30 transition hover:text-ember group-hover:block dark:text-text-primary-dark/30 dark:hover:text-ember" onClick={ev=>{ev.stopPropagation();setEditAssignmentId(item.id);setEditAssignmentTitle(item.title)}} title="Yeniden adlandır"><Pencil className="h-3 w-3" /></button>
                    <button className="mr-0.5 hidden shrink-0 rounded p-1 text-ink/30 transition hover:text-ember group-hover:block dark:text-text-primary-dark/30 dark:hover:text-ember" onClick={ev=>void deleteAssignment(item.id,ev)} title="Sil"><Trash2 className="h-3 w-3" /></button>
                  </div>
                ))}
              </div>
            </div>
          </div>

          {/* sidebar footer */}
          <div className="border-t border-ink/10 px-3 py-2 dark:border-text-primary-dark/10">
            <p className="text-[10px] text-ink/40 dark:text-text-primary-dark/40">
              {courses.length} ders · {courses.reduce((s,c)=>s+c.assignment_count,0)} ödev
            </p>
          </div>
        </aside>

        {/* MAIN CONTENT */}
        <section className="min-w-0 p-4 lg:p-6">
          {/* content grid */}
          <div className="grid gap-5 xl:grid-cols-[minmax(0,1fr)_minmax(22rem,0.85fr)]">
            {/* LEFT */}
            <section className="space-y-5">
              {/* Upload & Analyze */}
              <Panel title="Dosya yükle ve analiz et">
                {!assignment ? (
                  <EmptyState text="Devam etmek için sol menüden bir ders ve ödev seç." />
                ) : (
                  <div className="space-y-4">
                    <div className="grid gap-2 sm:grid-cols-4">
                      <Metric label="Durum" value={assignment.status} />
                      <Metric label="İlerleme" value={`${Math.round(assignment.progress*100)}%`} />
                      <Metric label="Dosya" value={String(assignment.submission_count)} />
                      <Metric label="Çift" value={String(assignment.pair_count)} />
                    </div>
                    {assignment.status==='analyzing' && (
                      <div className="h-1.5 w-full overflow-hidden rounded-full border border-ink/10 bg-parchment/60 dark:border-text-primary-dark/10 dark:bg-panel-dark/60">
                        <div className="h-full rounded-full bg-ember transition-all duration-700 ease-out dark:bg-ember/80" style={{width:`${Math.round(assignment.progress*100)}%`}} />
                      </div>
                    )}
                    <form className="flex flex-col gap-2 sm:flex-row" onSubmit={e=>void uploadFiles(e)}>
                      <input className="flex-1 rounded border border-dashed border-ink/25 bg-paper px-3 py-2.5 text-sm outline-none transition focus:border-ink/50 dark:border-text-primary-dark/25 dark:bg-surface-dark dark:text-text-primary-dark dark:focus:border-text-primary-dark/50" type="file" accept=".docx,.pdf" multiple onChange={(e:ChangeEvent<HTMLInputElement>)=>setFiles(e.target.files)} />
                      <button className="rounded bg-moss px-4 py-2.5 text-sm font-medium text-paper transition hover:opacity-80 disabled:opacity-40 dark:bg-moss/70 dark:text-text-primary-dark" disabled={busy||!files?.length}><FileUp className="mr-1.5 inline h-4 w-4" />Yükle</button>
                    </form>
                    <button className="w-full rounded bg-ember py-3 text-sm font-bold text-paper transition hover:opacity-80 disabled:opacity-40 dark:bg-ember/80 dark:text-text-primary-dark" disabled={busy||assignment.submission_count<2} onClick={()=>void analyze()}><Search className="mr-1.5 inline h-4 w-4" />Analizi başlat</button>
                    <div className="grid gap-2 sm:grid-cols-2">
                      {(assignment.submissions??[]).map(sub => (
                        <div key={sub.id} className="group flex items-center justify-between rounded border border-ink/10 bg-paper px-3 py-2 text-sm transition dark:border-text-primary-dark/10 dark:bg-surface-dark">
                          <div className="min-w-0"><strong className="text-xs sm:text-sm">{sub.student_name}</strong><span className="block truncate text-[11px] text-ink/50 dark:text-text-primary-dark/50">{sub.filename}</span></div>
                          <button className="ml-1 shrink-0 rounded p-1.5 text-ink/20 opacity-0 transition hover:text-ember group-hover:opacity-100 dark:text-text-primary-dark/20 dark:hover:text-ember" onClick={()=>void deleteSubmission(sub.id)} title="Sil"><Trash2 className="h-3.5 w-3.5" /></button>
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </Panel>

              {/* Pairs */}
              <Panel title="Şüpheli çiftler">
                {pairs.length===0 ? (
                  <EmptyState text="Analiz tamamlanınca şüpheli çiftler burada listelenir." />
                ) : (
                  <div className="space-y-2">
                    {pairs.map(pair => (
                      <div key={pair.id} className="flex flex-col gap-2 rounded border border-ink/10 bg-paper p-3 transition sm:flex-row sm:items-center sm:justify-between dark:border-text-primary-dark/10 dark:bg-surface-dark">
                        <div className="min-w-0">
                          <strong className="text-xs sm:text-sm">{pair.submission_a_name} ↔ {pair.submission_b_name}</strong>
                          <p className="mt-0.5 flex flex-wrap gap-x-2 text-[11px] text-ink/50 dark:text-text-primary-dark/50">
                            <span>MinHash: {formatScore(pair.minhash_score)}</span>
                            {pair.embedding_score!==null && <span>Embed: {formatScore(pair.embedding_score)}</span>}
                            {pair.llm_category && <span className="rounded bg-brass/15 px-1 text-brass dark:bg-brass/20">{llmCategoryLabel(pair.llm_category)}</span>}
                            <span>{pair.matched_spans.length} pasaj</span>
                            {pair.reviewed && <span className="text-moss dark:text-brass">✓ İncelendi</span>}
                          </p>
                        </div>
                        <div className="flex gap-1.5">
                          <button className="rounded border border-ink/20 px-3 py-1.5 text-xs transition hover:bg-ink/5 dark:border-text-primary-dark/20 dark:hover:bg-text-primary-dark/10" onClick={()=>void openPair(pair.id)}>İncele</button>
                          <button className={`rounded px-3 py-1.5 text-xs font-medium transition ${pair.flagged ? 'bg-ember text-paper dark:bg-ember/80 dark:text-text-primary-dark' : 'bg-ink text-paper dark:bg-text-primary-dark dark:text-surface-dark'}`} onClick={()=>void updatePair(pair.id,{flagged:!pair.flagged})}>
                            <Flag className="mr-1 inline h-3 w-3" />{pair.flagged?'Flagli':'Flag'}
                          </button>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </Panel>
            </section>

            {/* RIGHT */}
            <section className="space-y-5">
              {/* Compare */}
              <Panel title="Karşılaştırma">
                {!selectedPair ? (
                  <EmptyState text="Bir eşleşmeyi incele butonuyla aç." />
                ) : (
                  <div className="space-y-3">
                    <div className="flex flex-wrap items-start justify-between gap-2">
                      <div>
                        <strong className="text-sm">{selectedPair.submission_a_name} ↔ {selectedPair.submission_b_name}</strong>
                        <p className="mt-0.5 text-xs text-ink/50 dark:text-text-primary-dark/50">
                          MinHash: {formatScore(selectedPair.minhash_score)}
                          {selectedPair.embedding_score!==null && ` · Embed: ${formatScore(selectedPair.embedding_score)}`}
                        </p>
                        {selectedPair.llm_category && (
                          <div className="mt-2 rounded border border-brass/30 bg-brass/5 px-3 py-2 text-xs dark:border-brass/20 dark:bg-brass/10">
                            <strong>AI:</strong> {llmCategoryLabel(selectedPair.llm_category)}
                            {selectedPair.llm_confidence!==null && <span className="ml-1">(%{Math.round(selectedPair.llm_confidence*100)})</span>}
                            {selectedPair.llm_explanation && <p className="mt-1 text-ink/60 dark:text-text-primary-dark/50">{selectedPair.llm_explanation}</p>}
                          </div>
                        )}
                      </div>
                      <button className="rounded border border-ink/20 px-2.5 py-1.5 text-xs transition hover:bg-ink/5 dark:border-text-primary-dark/20 dark:hover:bg-text-primary-dark/10" onClick={()=>void updatePair(selectedPair.id,{reviewed:true})}>İncelendi</button>
                    </div>
                    <div className="grid gap-3 lg:grid-cols-2">
                      <TextBox title={selectedPair.submission_a_filename}>
                        {renderHighlighted(selectedPair.submission_a_text, selectedPair.matched_spans, 'a')}
                      </TextBox>
                      <TextBox title={selectedPair.submission_b_filename}>
                        {renderHighlighted(selectedPair.submission_b_text, selectedPair.matched_spans, 'b')}
                      </TextBox>
                    </div>
                  </div>
                )}
              </Panel>
            </section>
          </div>
        </section>
      </div>

      {/* TOAST */}
      {(message || error) && (
        <div className={`pointer-events-none fixed bottom-5 right-5 z-50 animate-slide-up rounded border px-4 py-3 text-sm shadow-lg backdrop-blur-sm ${
          error ? 'border-ember bg-ember/10 text-ember dark:border-ember/60 dark:bg-ember/15' : 'border-moss/30 bg-moss/10 text-ink dark:border-moss/40 dark:bg-moss/10 dark:text-text-primary-dark'
        }`}>
          <div className="pointer-events-auto flex items-center gap-2">
            {error ? <AlertTriangle className="h-4 w-4 shrink-0" /> : <CheckCircle2 className="h-4 w-4 shrink-0" />}
            <span>{error||message}</span>
          </div>
        </div>
      )}

      {/* SETTINGS MODAL */}
      {settingsShow && (
        <SettingsModal
          onClose={() => setSettingsShow(false)}
          dark={dark}
        />
      )}
    </main>
  );
}

/* ================================================================== */
/*  SettingsModal                                                      */
/* ================================================================== */

function SettingsModal({ onClose, dark }: { onClose: ()=>void; dark: boolean }) {
  const [settings, setSettings]     = useState<AppSettings | null>(null);
  const [draft, setDraft]           = useState<AppSettings | null>(null);
  const [showKey, setShowKey]       = useState(false);
  const [busy, setBusy]             = useState(false);
  const [msg, setMsg]               = useState('');
  const overlay = useRef<HTMLDivElement>(null);

  useEffect(() => {
    (async () => {
      try { const d=await apiGet<AppSettings>('/api/settings'); setSettings(d); setDraft(structuredClone(d)); }
      catch { setMsg('Ayarlar yüklenemedi.'); }
    })();
  }, []);

  useEffect(() => {
    function onKey(e: KeyboardEvent) { if (e.key==='Escape') onClose(); }
    document.addEventListener('keydown',onKey);
    return ()=>document.removeEventListener('keydown',onKey);
  }, [onClose]);

  function update(section: string, key: string, value: unknown) {
    setDraft(prev => prev ? {...prev,[section]:{...(prev as Record<string,unknown>)[section] as Record<string,unknown>,[key]:value}} : prev);
  }
  async function save() {
    if (!draft) return; setBusy(true);
    try {
      const u=await apiJson<AppSettings>('/api/settings','PUT',draft);
      setSettings(u); setDraft(structuredClone(u)); setMsg('Kaydedildi.');
      setTimeout(onClose,600);
    } catch(e) { setMsg(e instanceof Error?e.message:'Kaydedilemedi.'); }
    finally { setBusy(false); }
  }

  const inputCls = 'w-full rounded border bg-paper px-2.5 py-2 text-xs outline-none transition focus:border-ink/50 dark:border-text-primary-dark/15 dark:bg-surface-dark dark:text-text-primary-dark dark:focus:border-text-primary-dark/50';
  const labelCls = 'mb-1 block text-[10px] font-medium uppercase tracking-[0.12em] text-ink/40 dark:text-text-primary-dark/40';
  const sectionCls = 'text-[11px] font-bold uppercase tracking-[0.13em] text-moss dark:text-brass';

  return (
    <div ref={overlay} className="fixed inset-0 z-50 flex items-start justify-center overflow-y-auto bg-black/40 px-4 pb-10 pt-[12vh] backdrop-blur-sm" onClick={e=>{if(e.target===overlay.current)onClose()}}>
      <div className="w-full max-w-lg animate-scale-in rounded-lg border border-ink/15 bg-paper shadow-2xl dark:border-text-primary-dark/15 dark:bg-surface-dark">
        {/* header */}
        <div className="flex items-center justify-between border-b border-ink/10 px-5 py-3.5 dark:border-text-primary-dark/10">
          <h2 className="flex items-center gap-2.5 text-sm font-bold">
            <Settings className="h-4 w-4 text-moss dark:text-brass" /> Ayarlar
          </h2>
          <button className="rounded p-1 text-ink/40 transition hover:text-ink dark:text-text-primary-dark/40 dark:hover:text-text-primary-dark" onClick={onClose}><X className="h-4 w-4" /></button>
        </div>

        {/* body */}
        <div className="max-h-[60vh] space-y-6 overflow-y-auto px-5 py-4">
          {msg && (
            <div className="rounded border border-ink/10 bg-parchment/60 px-3 py-2 text-xs dark:border-text-primary-dark/10 dark:bg-panel-dark/60">{msg}</div>
          )}

          {/* LLM */}
          <fieldset>
            <legend className={sectionCls}>LLM Sağlayıcı</legend>
            <div className="mt-2 space-y-3">
              <label className="block">
                <span className={labelCls}>Model</span>
                <input className={inputCls} value={draft?.llm.model??''} onChange={e=>update('llm','model',e.target.value)} placeholder="openrouter/anthropic/claude-3.5-haiku" />
              </label>
              <label className="block">
                <span className={labelCls}>API Key</span>
                <div className="flex gap-1.5">
                  <input className={inputCls} type={showKey?'text':'password'} value={(()=>{
                    if (!draft?.llm.api_key) return '';
                    if (settings?.llm.api_key?.startsWith('****')||settings?.llm.api_key?.endsWith('...')) return '';
                    return draft.llm.api_key;
                  })()} placeholder="sk-..." onChange={e=>update('llm','api_key',e.target.value||null)} />
                  <button className="rounded border border-ink/15 px-2.5 text-[10px] transition hover:bg-ink/5 dark:border-text-primary-dark/15 dark:hover:bg-text-primary-dark/5" onClick={()=>setShowKey(v=>!v)}>{showKey?'Gizle':'Göster'}</button>
                </div>
              </label>
              <div className="flex gap-2">
                <label className="flex-1">
                  <span className={labelCls}>Max Token</span>
                  <input className={inputCls} type="number" value={draft?.llm.max_tokens??1000} onChange={e=>update('llm','max_tokens',Number(e.target.value))} />
                </label>
                <label className="w-24">
                  <span className={labelCls}>Temp</span>
                  <input className={inputCls} type="number" step="0.1" min="0" max="1" value={draft?.llm.temperature??0} onChange={e=>update('llm','temperature',Number(e.target.value))} />
                </label>
              </div>
            </div>
          </fieldset>

          {/* Embedding */}
          <fieldset>
            <legend className={sectionCls}>Embedding</legend>
            <div className="mt-2 space-y-3">
              <label className="block">
                <span className={labelCls}>Mod</span>
                <select className={inputCls} value={draft?.embedding.mode??'local'} onChange={e=>update('embedding','mode',e.target.value)}>
                  <option value="local">Yerel (sentence-transformers)</option>
                  <option value="api">API (LiteLLM)</option>
                </select>
              </label>
              <label className="block">
                <span className={labelCls}>Yerel Model</span>
                <input className={inputCls} value={draft?.embedding.local_model??''} onChange={e=>update('embedding','local_model',e.target.value)} />
              </label>
              <label className="block">
                <span className={labelCls}>API Model</span>
                <input className={inputCls} value={draft?.embedding.api_model??''} onChange={e=>update('embedding','api_model',e.target.value)} />
              </label>
            </div>
          </fieldset>

          {/* Thresholds */}
          <fieldset>
            <legend className={sectionCls}>Eşik Değerleri</legend>
            <div className="mt-2 grid gap-2 sm:grid-cols-2">
              {([
                ['minhash_jaccard','MinHash Jaccard',0,1,0.05],
                ['embedding_cosine','Embedding Cosine',0,1,0.05],
                ['llm_trigger_minhash','LLM Tetik (MH)',0,1,0.05],
                ['llm_trigger_embedding','LLM Tetik (Emb)',0,1,0.05],
              ] as const).map(([k,lb,min,max,step])=>(
                <label key={k} className="block">
                  <span className={labelCls}>{lb}</span>
                  <input className={inputCls} type="number" step={step} min={min} max={max} value={draft?.thresholds?.[k]??0} onChange={e=>update('thresholds',k,Number(e.target.value))} />
                </label>
              ))}
            </div>
          </fieldset>
        </div>

        {/* footer */}
        <div className="flex gap-2 border-t border-ink/10 px-5 py-3.5 dark:border-text-primary-dark/10">
          <button className="flex-1 rounded bg-ink py-2.5 text-xs font-medium text-paper transition hover:opacity-80 disabled:opacity-40 dark:bg-text-primary-dark dark:text-surface-dark" disabled={busy} onClick={()=>void save()}>Kaydet</button>
          <button className="rounded border border-ink/15 px-5 py-2.5 text-xs transition hover:bg-ink/5 dark:border-text-primary-dark/15 dark:hover:bg-text-primary-dark/5" onClick={onClose}>Kapat</button>
        </div>
      </div>
    </div>
  );
}

/* ================================================================== */
/*  Shared components                                                  */
/* ================================================================== */

function Panel({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className="rounded-lg border border-ink/10 bg-paper/70 p-4 shadow-sm transition dark:border-text-primary-dark/10 dark:bg-surface-dark/70">
      <h2 className="mb-3 text-sm font-bold tracking-[-0.02em]">{title}</h2>
      {children}
    </section>
  );
}

function Metric({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded border border-ink/10 bg-parchment/50 p-3 transition dark:border-text-primary-dark/10 dark:bg-panel-dark/50">
      <span className="text-[10px] font-medium uppercase tracking-[0.15em] text-moss dark:text-brass">{label}</span>
      <strong className="mt-0.5 block text-lg tabular-nums">{value}</strong>
    </div>
  );
}

function EmptyState({ text }: { text: string }) {
  return (
    <div className="rounded-lg border border-dashed border-ink/15 bg-parchment/30 px-5 py-6 text-center text-sm text-ink/50 dark:border-text-primary-dark/15 dark:bg-panel-dark/30 dark:text-text-primary-dark/50">
      {text}
    </div>
  );
}

function TextBox({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <article className="max-h-[26rem] overflow-auto rounded border border-ink/10 bg-parchment/30 p-3 transition dark:border-text-primary-dark/10 dark:bg-panel-dark/30">
      <h3 className="mb-2 text-xs font-bold uppercase tracking-[0.08em] text-ink/50 dark:text-text-primary-dark/50">{title}</h3>
      <div className="whitespace-pre-wrap text-xs leading-6">{children}</div>
    </article>
  );
}

function StatusBadge({ status }: { status: string }) {
  const map: Record<string,string> = {
    draft:     'bg-ink/10 text-ink dark:bg-text-primary-dark/15 dark:text-text-primary-dark/70',
    analyzing: 'bg-ember/15 text-ember dark:bg-ember/20',
    completed: 'bg-moss/15 text-moss dark:bg-moss/20',
    failed:    'bg-ember/15 text-ember dark:bg-ember/20',
  };
  const labels: Record<string,string> = {
    draft:'taslak', analyzing:'analiz', completed:'tamam', failed:'hata',
  };
  return <span className={`inline-block shrink-0 rounded-full px-1.5 py-0.5 text-[9px] font-medium uppercase tracking-[0.06em] ${map[status]??map.draft}`}>{labels[status]??status}</span>;
}

function IconBtn({ onClick, title, children, disabled }: { onClick:()=>void; title?:string; children:React.ReactNode; disabled?:boolean }) {
  return (
    <button className="rounded border border-ink/15 p-1.5 transition hover:bg-ink hover:text-paper disabled:opacity-30 dark:border-text-primary-dark/15 dark:hover:bg-text-primary-dark dark:hover:text-surface-dark" onClick={onClick} title={title} disabled={disabled}>{children}</button>
  );
}

function IconBtnSm({ onClick, title, children, disabled }: { onClick:()=>void; title?:string; children:React.ReactNode; disabled?:boolean }) {
  return (
    <button className="flex h-5 w-5 items-center justify-center rounded border border-ink/20 text-ink/60 transition hover:bg-ink hover:text-paper disabled:opacity-25 dark:border-text-primary-dark/20 dark:text-text-primary-dark/60 dark:hover:bg-text-primary-dark dark:hover:text-surface-dark" onClick={onClick} title={title} disabled={disabled}>{children}</button>
  );
}

function formatScore(s: number|null) { return s===null?'-':`%${Math.round(s*100)}`; }

function llmCategoryLabel(c: string) {
  const m: Record<string,string>={kelime_kopya:'Kelime kopyası',paraphrase:'Paraphrase',ortak_kaynak:'Ortak kaynak',rastlanti:'Rastlantı'};
  return m[c]??c;
}

function renderHighlighted(text: string, spans: Span[], side: 'a'|'b') {
  const ranges = spans
    .map(s=>({start:side==='a'?s.a_start:s.b_start,end:side==='a'?s.a_end:s.b_end}))
    .filter(r=>r.start>=0&&r.end>r.start)
    .sort((a,b)=>a.start-b.start);
  const merged:{start:number;end:number}[]=[];
  for(const r of ranges){const l=merged[merged.length-1];if(!l||r.start>l.end)merged.push({...r});else l.end=Math.max(l.end,r.end);}
  const parts:React.ReactNode[]=[];let cur=0;
  merged.forEach((r,i)=>{
    if(r.start>cur)parts.push(<span key={`p-${i}`}>{text.slice(cur,r.start)}</span>);
    parts.push(<mark key={`m-${i}`} className="rounded-sm bg-brass/40 px-0.5 text-ink dark:bg-brass/25 dark:text-text-primary-dark">{text.slice(r.start,r.end)}</mark>);
    cur=r.end;
  });
  if(cur<text.length)parts.push(<span key="p-last">{text.slice(cur)}</span>);
  return parts;
}
