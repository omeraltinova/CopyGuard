'use client';

import { ChangeEvent, FormEvent, startTransition, useCallback, useEffect, useMemo, useRef, useState } from 'react';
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
  status: string; progress: number; submission_count: number; pair_count: number; run_count?: number;
  submissions?: Submission[];
};
type Submission = {
  id: string; student_name: string; filename: string; text_length: number;
};
type SpanKind = 'exact' | 'semantic' | 'mixed';
type HighlightRange = { start: number; end: number; kind: SpanKind; score?: number };
type Span = {
  a_start: number; a_end: number; b_start: number; b_end: number; kind: string; score?: number;
};
type Pair = {
  id: string; run_id: string | null; submission_a_name: string; submission_b_name: string;
  submission_a_filename: string; submission_b_filename: string;
  minhash_score: number | null; embedding_score: number | null;
  llm_category: string | null; llm_confidence: number | null; llm_explanation: string | null;
  matched_spans: Span[]; reviewed: boolean; flagged: boolean;
};
type PairFilter = 'all' | 'definite_copy' | 'copy_candidate' | 'ai_copy' | 'strong_exact' | 'strong_semantic' | 'flagged' | 'unreviewed';
type AnalysisMode = 'hybrid' | 'full_ai' | 'both';
type PairDetail = Pair & { submission_a_text: string; submission_b_text: string };
type AnalysisStatus = { id: string; status: string; progress: number; analyzed_at: string | null };
type AnalysisRun = {
  id: string; assignment_id: string; mode: 'hybrid' | 'full_ai'; status: string; progress: number;
  model: string | null; error_message: string | null; pair_count: number;
  created_at: string | null; started_at: string | null; completed_at: string | null;
};
type PairCompare = {
  pair_id: string; suspicious: boolean; flagged: boolean;
  minhash_score: number | null; embedding_score: number | null;
  llm_category: string | null; llm_confidence: number | null;
};
type RunComparison = {
  left_run: AnalysisRun | null; right_run: AnalysisRun | null;
  rows: {
    submission_a_name: string; submission_b_name: string;
    left: PairCompare | null; right: PairCompare | null;
    verdict: 'both_suspicious' | 'left_only' | 'right_only' | 'both_clean';
  }[];
  summary: { total?: number; both_suspicious?: number; left_only?: number; right_only?: number; both_clean?: number };
};
type AnalyzeResponse = { status: string; assignment_id: string; mode: AnalysisMode; runs: AnalysisRun[] };

type AppSettings = {
  llm:     { provider: string; model: string; api_key: string | null; api_key_source?: 'env' | 'missing';
    api_base: string | null; max_tokens: number; temperature: number; full_ai_max_chars_per_submission: number;
    model_source?: 'env' | 'database'; api_base_source?: 'env' | 'database';
    max_tokens_source?: 'env' | 'database'; temperature_source?: 'env' | 'database';
    full_ai_max_chars_per_submission_source?: 'env' | 'database' };
  embedding:{ mode: string; local_model: string; local_model_source?: 'env' | 'database' };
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
  const [runs, setRuns]                     = useState<AnalysisRun[]>([]);
  const [selectedRunId, setSelectedRunId]   = useState('');
  const [runComparison, setRunComparison]   = useState<RunComparison | null>(null);
  const [pairFilter, setPairFilter]         = useState<PairFilter>('all');
  const [analysisMode, setAnalysisMode]     = useState<AnalysisMode>('hybrid');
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
  // refreshCourses her render'da yeni; yalnızca mount'ta getirmek istiyoruz
  // eslint-disable-next-line react-hooks/exhaustive-deps -- yalnızca ilk yükleme
  useEffect(() => { void refreshCourses(); }, []);
  useEffect(() => {
    if (!selectedAssignmentId) { setAssignment(null); setPairs([]); setRuns([]); setSelectedRunId(''); setRunComparison(null); setPairFilter('all'); setSelectedPair(null); return; }
    void refreshAssignment(selectedAssignmentId);
    void refreshRuns(selectedAssignmentId);
    setPairFilter('all');
    // eslint-disable-next-line react-hooks/exhaustive-deps -- seçim değişince tek yükleme; helper'lar güncel state'i kendileri okuyor
  }, [selectedAssignmentId]);

  useEffect(() => {
    if (!selectedAssignmentId || assignment?.status !== 'analyzing') return;

    let cancelled = false;
    let finalized = false;
    const source = new EventSource(`/api/assignments/${selectedAssignmentId}/events`);

    async function refreshAfterFinalStatus(status: AnalysisStatus) {
      const [nextAssignment, nextRuns, nextCourse] = await Promise.all([
        apiGet<Assignment>(`/api/assignments/${selectedAssignmentId}`),
        apiGet<AnalysisRun[]>(`/api/assignments/${selectedAssignmentId}/runs`),
        selectedCourseId ? apiGet<Course>(`/api/courses/${selectedCourseId}`) : Promise.resolve(null),
      ]);
      const nextRunId = nextRuns[0]?.id ?? '';
      const [nextPairs, nextComparison] = await Promise.all([
        apiGet<Pair[]>(`/api/assignments/${selectedAssignmentId}/pairs${nextRunId ? `?run_id=${nextRunId}` : ''}`),
        apiGet<RunComparison>(`/api/assignments/${selectedAssignmentId}/runs/compare`).catch(() => null),
      ]);
      if (cancelled) return;

      startTransition(() => {
        setAssignment(nextAssignment);
        setRuns(nextRuns);
        setSelectedRunId(nextRunId);
        setPairs(nextPairs);
        setRunComparison(nextComparison);
        if (nextCourse) setCourses(prev => prev.map(c => c.id === nextCourse.id ? nextCourse : c));
        setSelectedPair(cur => cur && nextPairs.some(pair => pair.id === cur.id) ? cur : null);
      });

      if (status.status === 'completed') setMessage('Analiz tamamlandı, sonuçlar güncellendi.');
      else if (status.status === 'failed') setError('Analiz başarısız oldu.');
      else if (status.status === 'draft') setMessage('Analiz sıfırlandı.');
    }

    function handleStatus(event: MessageEvent<string>) {
      const status = JSON.parse(event.data) as AnalysisStatus;
      if (status.id !== selectedAssignmentId || cancelled) return;

      if (status.status === 'completed' || status.status === 'failed' || status.status === 'draft') {
        finalized = true;
        source.close();
        void refreshAfterFinalStatus(status);
        return;
      }

      startTransition(() => {
        setAssignment(cur => cur && cur.id === selectedAssignmentId
          ? {...cur, status: status.status, progress: status.progress}
          : cur);
      });
    }

    source.addEventListener('status', handleStatus as EventListener);
    source.onerror = () => {
      if (!cancelled && !finalized) {
        setError('Analiz canlı bağlantısı koptu. Yeniden denemek için sayfayı yenileyebilir veya analizi sıfırlayabilirsiniz.');
      }
      source.close();
    };

    return () => {
      cancelled = true;
      source.removeEventListener('status', handleStatus as EventListener);
      source.close();
    };
  }, [assignment?.status, selectedAssignmentId, selectedCourseId]);

  /* toast auto-dismiss */
  useEffect(() => { (message || error) ? startToast() : undefined; }, [message, error]);
  function startToast() {
    clearTimeout(toastTimer.current);
    toastTimer.current = setTimeout(() => { setMessage(''); setError(''); }, 4500);
    return () => clearTimeout(toastTimer.current);
  }

  const selectedCourse = useMemo(() => courses.find(c => c.id === selectedCourseId), [courses, selectedCourseId]);
  const pairStats = getPairStats(pairs);
  const visiblePairs = pairs.filter(pair => filterPair(pair, pairFilter));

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
  async function refreshPairs(aid: string, runId = selectedRunId) {
    const query = runId ? `?run_id=${runId}` : '';
    setPairs(await apiGet<Pair[]>(`/api/assignments/${aid}/pairs${query}`));
  }
  async function refreshRuns(aid: string, preferredRunId = selectedRunId) {
    const data = await apiGet<AnalysisRun[]>(`/api/assignments/${aid}/runs`);
    const nextRunId = (preferredRunId && data.some(run => run.id === preferredRunId))
      ? preferredRunId
      : data[0]?.id ?? '';
    setRuns(data);
    setSelectedRunId(nextRunId);
    await refreshPairs(aid, nextRunId);
    await refreshComparison(aid);
  }
  async function refreshComparison(aid: string) {
    try { setRunComparison(await apiGet<RunComparison>(`/api/assignments/${aid}/runs/compare`)); }
    catch { setRunComparison(null); }
  }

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
      if (selectedAssignmentId === aid) { setSaId(''); setAssignment(null); setPairs([]); setRuns([]); setSelectedRunId(''); setRunComparison(null); setSelectedPair(null); }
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
      setRuns([]); setSelectedRunId(''); setRunComparison(null); setPairs([]); setSelectedPair(null);
      setFiles(null); await refreshAssignment(selectedAssignmentId); await refreshSelCourse();
      setMessage('Dosyalar yüklendi.');
    });
  }
  async function analyze() {
    if (!selectedAssignmentId) return;
    await runAction(async () => {
      const response = await apiJson<AnalyzeResponse>(`/api/assignments/${selectedAssignmentId}/analyze`,'POST',{mode: analysisMode});
      setSelectedPair(null);
      setPairs([]);
      setRuns(response.runs);
      setSelectedRunId(response.runs[0]?.id ?? '');
      setRunComparison(null);
      setAssignment(cur => cur ? {...cur, status: 'analyzing', progress: 0} : cur);
      await refreshSelCourse();
      setMessage(analysisMode === 'both' ? 'Hibrit + Tam AI analizi başlatıldı.' : analysisMode === 'full_ai' ? 'Tam AI analizi başlatıldı.' : 'Hibrit analiz başlatıldı.');
    });
  }
  async function resetAnalysis() {
    if (!selectedAssignmentId) return;
    const ok = window.confirm('Analiz durumu, eşleşme sonuçları ve işaretlemeler sıfırlansın mı? Yüklenen dosyalar kalır.');
    if (!ok) return;

    await runAction(async () => {
      const reset = await apiJson<Assignment>(`/api/assignments/${selectedAssignmentId}/reset-analysis`,'POST');
      setAssignment(reset);
      setPairs([]);
      setRuns([]);
      setSelectedRunId('');
      setRunComparison(null);
      setSelectedPair(null);
      await refreshSelCourse();
      setMessage('Analiz sıfırlandı. Baştan başlatabilirsiniz.');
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
      if (selectedAssignmentId) await refreshPairs(selectedAssignmentId, selectedRunId);
      if (selectedPair?.id===pid) setSelectedPair({...selectedPair,...patch});
    });
  }

  async function selectRun(runId: string) {
    if (!selectedAssignmentId) return;
    setSelectedRunId(runId);
    setSelectedPair(null);
    await refreshPairs(selectedAssignmentId, runId);
  }

  /* select course (with assignment-count safe) */
  const selectCourse = useCallback(async (cid: string) => {
    setScId(cid); setSaId('');
    setRuns([]); setSelectedRunId(''); setRunComparison(null);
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
                    <div className="rounded border border-ink/10 bg-parchment/30 p-2 dark:border-text-primary-dark/10 dark:bg-panel-dark/30">
                      <p className="mb-2 text-[10px] font-bold uppercase tracking-[0.18em] text-moss dark:text-brass">Analiz modu</p>
                      <div className="grid gap-2 sm:grid-cols-3">
                        <button
                          type="button"
                          className={`rounded border px-3 py-2 text-left transition ${
                            analysisMode === 'hybrid'
                              ? 'border-ember bg-ember/10 dark:border-ember/70 dark:bg-ember/15'
                              : 'border-ink/10 bg-paper hover:border-ink/25 dark:border-text-primary-dark/10 dark:bg-surface-dark dark:hover:border-text-primary-dark/25'
                          }`}
                          onClick={() => setAnalysisMode('hybrid')}
                        >
                          <strong className="block text-xs">Hibrit hızlı</strong>
                          <span className="mt-1 block text-[11px] text-ink/50 dark:text-text-primary-dark/50">MinHash + embedding ile aday bulur, AI sadece şüpheli çiftleri yorumlar.</span>
                        </button>
                        <button
                          type="button"
                          className={`rounded border px-3 py-2 text-left transition ${
                            analysisMode === 'full_ai'
                              ? 'border-ember bg-ember/10 dark:border-ember/70 dark:bg-ember/15'
                              : 'border-ink/10 bg-paper hover:border-ink/25 dark:border-text-primary-dark/10 dark:bg-surface-dark dark:hover:border-text-primary-dark/25'
                          }`}
                          onClick={() => setAnalysisMode('full_ai')}
                        >
                          <strong className="block text-xs">Tam AI</strong>
                          <span className="mt-1 block text-[11px] text-ink/50 dark:text-text-primary-dark/50">Her dosya çiftini doğrudan OpenRouter modeline gönderir; daha yavaş ve maliyetlidir.</span>
                        </button>
                        <button
                          type="button"
                          className={`rounded border px-3 py-2 text-left transition ${
                            analysisMode === 'both'
                              ? 'border-ember bg-ember/10 dark:border-ember/70 dark:bg-ember/15'
                              : 'border-ink/10 bg-paper hover:border-ink/25 dark:border-text-primary-dark/10 dark:bg-surface-dark dark:hover:border-text-primary-dark/25'
                          }`}
                          onClick={() => setAnalysisMode('both')}
                        >
                          <strong className="block text-xs">İkisini karşılaştır</strong>
                          <span className="mt-1 block text-[11px] text-ink/50 dark:text-text-primary-dark/50">Hibrit ve Tam AI runlarını ayrı kaydeder; sonuç farklarını gösterir.</span>
                        </button>
                      </div>
                    </div>
                    <div className="grid gap-2 sm:grid-cols-2">
                      <button className="rounded bg-ember py-3 text-sm font-bold text-paper transition hover:opacity-80 disabled:opacity-40 dark:bg-ember/80 dark:text-text-primary-dark" disabled={busy||assignment.status==='analyzing'||assignment.submission_count<2} onClick={()=>void analyze()}><Search className="mr-1.5 inline h-4 w-4" />{analysisButtonText(assignment.status, analysisMode)}</button>
                      <button className="rounded border border-ember/30 py-3 text-sm font-bold text-ember transition hover:bg-ember/10 disabled:opacity-40 dark:border-ember/60 dark:hover:bg-ember/15" disabled={busy||(assignment.status==='draft'&&pairs.length===0)} onClick={()=>void resetAnalysis()}><RefreshCw className="mr-1.5 inline h-4 w-4" />Analizi sıfırla</button>
                    </div>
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
                {runs.length===0 && pairs.length===0 ? (
                  <EmptyState text="Analiz tamamlanınca şüpheli çiftler burada listelenir." />
                ) : (
                  <div className="space-y-2">
                    {runs.length > 0 && (
                      <RunHistory
                        runs={runs}
                        selectedRunId={selectedRunId}
                        comparison={runComparison}
                        onSelectRun={runId => void selectRun(runId)}
                        onOpenPair={pairId => void openPair(pairId)}
                      />
                    )}
                    {pairs.length===0 ? (
                      <EmptyState text="Seçili run için kayıtlı çift yok. Run başarısızsa hata mesajını üstte kontrol edin." />
                    ) : <div className="rounded border border-ink/10 bg-parchment/30 p-2 dark:border-text-primary-dark/10 dark:bg-panel-dark/30">
                      <div className="mb-2 flex flex-wrap items-center gap-1.5">
                        {PAIR_FILTERS.map(filter => (
                          <button
                            key={filter.key}
                            className={`rounded px-2 py-1 text-[11px] font-medium transition ${
                              pairFilter === filter.key
                                ? 'bg-ink text-paper dark:bg-text-primary-dark dark:text-surface-dark'
                                : 'bg-paper text-ink/60 hover:bg-ink/5 dark:bg-surface-dark dark:text-text-primary-dark/60 dark:hover:bg-text-primary-dark/10'
                            }`}
                            onClick={() => setPairFilter(filter.key)}
                          >
                            {filter.label} <span className="ml-1 tabular-nums opacity-70">{pairFilterCount(pairStats, filter.key)}</span>
                          </button>
                        ))}
                      </div>
                      <div className="space-y-1 text-[11px] text-ink/45 dark:text-text-primary-dark/45">
                        <p><strong>Yüksek olasılıklı kopya:</strong> AI kelime kopyası veya çok güçlü birebir skor/kanıt; nihai karar için yine inceleyin.</p>
                        <p><strong>Kopya adayı:</strong> AI kelime kopyası/paraphrase, flagli, MinHash ≥ %30 veya embedding ≥ %70 olan çiftler.</p>
                        <p><strong>Birebir güçlü:</strong> kelime dizisi örtüşmesi yüksek; <strong>Anlamsal güçlü:</strong> anlam benzerliği yüksek, birebir metin olmayabilir.</p>
                      </div>
                    </div>}
                    {pairs.length > 0 && (
                      <>
                    {visiblePairs.length===0 ? (
                      <EmptyState text="Bu filtrede gösterilecek çift yok." />
                    ) : visiblePairs.map(pair => {
                      const summary = summarizeSpans(pair.matched_spans);
                      return (
                        <div key={pair.id} className="flex flex-col gap-2 rounded border border-ink/10 bg-paper p-3 transition sm:flex-row sm:items-center sm:justify-between dark:border-text-primary-dark/10 dark:bg-surface-dark">
                          <div className="min-w-0">
                            <strong className="text-xs sm:text-sm">{pair.submission_a_name} ↔ {pair.submission_b_name}</strong>
                            <p className="mt-0.5 flex flex-wrap gap-x-2 text-[11px] text-ink/50 dark:text-text-primary-dark/50">
                              <span>MinHash: {formatScore(pair.minhash_score)}</span>
                              {pair.embedding_score!==null && <span>Embed: {formatScore(pair.embedding_score)}</span>}
                              {pair.llm_category && <span className="rounded bg-brass/15 px-1 text-brass dark:bg-brass/20">{llmCategoryLabel(pair.llm_category)}</span>}
                              <span>{summary.exact} birebir</span>
                              {summary.semantic > 0 && <span>{summary.semantic} anlamsal</span>}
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
                      );
                    })}
                      </>
                    )}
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
                        <HighlightLegend pair={selectedPair} />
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
            <legend className={sectionCls}>LLM Sağlayıcı (OpenRouter)</legend>
            <div className="mt-2 space-y-3">
              <label className="block">
                <span className={labelCls}>Model {draft?.llm.model_source==='env' && <span className="normal-case text-ink/35 dark:text-text-primary-dark/35">(.env)</span>}</span>
                <input className={inputCls} readOnly={draft?.llm.model_source==='env'} value={draft?.llm.model??''} onChange={e=>update('llm','model',e.target.value)} placeholder="anthropic/claude-3.5-haiku" />
                {draft?.llm.model_source==='env' && (
                  <p className="mt-0.5 text-[10px] text-moss/90 dark:text-brass/80">KOPYA_TESPIT_LLM_MODEL ile; arayüzden değişmez.</p>
                )}
              </label>
              <label className="block">
                <span className={labelCls}>API Base {draft?.llm.api_base_source==='env' && <span className="normal-case text-ink/35">(.env)</span>}</span>
                <input className={inputCls} readOnly={draft?.llm.api_base_source==='env'} value={draft?.llm.api_base??''} onChange={e=>update('llm','api_base',e.target.value||null)} placeholder="https://openrouter.ai/api/v1" />
                {draft?.llm.api_base_source==='env' && <p className="mt-0.5 text-[10px] text-moss/90 dark:text-brass/80">KOPYA_TESPIT_LLM_API_BASE</p>}
              </label>
              <label className="block">
                <span className={labelCls}>API Key</span>
                <div className={`rounded border px-3 py-2 text-xs ${settings?.llm.api_key_source==='env' ? 'border-moss/30 bg-moss/10 text-moss dark:bg-moss/15' : 'border-ember/30 bg-ember/10 text-ember dark:bg-ember/15'}`}>
                  {settings?.llm.api_key_source==='env'
                    ? '.env / ortam degiskeninden okunuyor.'
                    : 'Eksik: .env dosyasina KOPYA_TESPIT_OPENROUTER_API_KEY ekleyin.'}
                </div>
              </label>
              <div className="flex gap-2">
                <label className="flex-1">
                  <span className={labelCls}>Max Token {draft?.llm.max_tokens_source==='env' && <span className="normal-case text-ink/35">(.env)</span>}</span>
                  <input className={inputCls} type="number" readOnly={draft?.llm.max_tokens_source==='env'} value={draft?.llm.max_tokens??1000} onChange={e=>update('llm','max_tokens',Number(e.target.value))} />
                </label>
                <label className="w-24">
                  <span className={labelCls}>Temp {draft?.llm.temperature_source==='env' && <span className="normal-case text-ink/35">(.env)</span>}</span>
                  <input className={inputCls} type="number" step="0.1" min="0" max="1" readOnly={draft?.llm.temperature_source==='env'} value={draft?.llm.temperature??0} onChange={e=>update('llm','temperature',Number(e.target.value))} />
                </label>
              </div>
              <label className="block">
                <span className={labelCls}>Tam AI karakter limiti {draft?.llm.full_ai_max_chars_per_submission_source==='env' && <span className="normal-case text-ink/35">(.env)</span>}</span>
                <input className={inputCls} type="number" min="1000" step="1000" readOnly={draft?.llm.full_ai_max_chars_per_submission_source==='env'} value={draft?.llm.full_ai_max_chars_per_submission??12000} onChange={e=>update('llm','full_ai_max_chars_per_submission',Number(e.target.value))} />
                <p className="mt-0.5 text-[10px] text-ink/45 dark:text-text-primary-dark/45">Tam AI modunda her dosya çiftinde model başına gönderilecek metin sınırı. Artırmak maliyeti ve rate-limit riskini yükseltir.</p>
              </label>
            </div>
          </fieldset>

          {/* Embedding */}
          <fieldset>
            <legend className={sectionCls}>Embedding (Yerel)</legend>
            <div className="mt-2 space-y-3">
              <label className="block">
                <span className={labelCls}>Yerel Model {draft?.embedding.local_model_source==='env' && <span className="normal-case text-ink/35">(.env)</span>}</span>
                <input className={inputCls} readOnly={draft?.embedding.local_model_source==='env'} value={draft?.embedding.local_model??''} onChange={e=>update('embedding','local_model',e.target.value)} placeholder="intfloat/multilingual-e5-large" />
                {draft?.embedding.local_model_source==='env' && (
                  <p className="mt-0.5 text-[10px] text-moss/90 dark:text-brass/80">KOPYA_TESPIT_EMBEDDING_LOCAL_MODEL ile; arayüzden değişmez.</p>
                )}
              </label>
              <p className="text-[11px] text-ink/50 dark:text-text-primary-dark/50">
                Embedding her zaman yerel olarak <code>sentence-transformers</code> ile uretilir. Model ilk calistirmada ~2 GB indirilir, sonra cihazda cache&apos;lenir.
              </p>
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

function RunHistory({
  runs,
  selectedRunId,
  comparison,
  onSelectRun,
  onOpenPair,
}: {
  runs: AnalysisRun[];
  selectedRunId: string;
  comparison: RunComparison | null;
  onSelectRun: (runId: string) => void;
  onOpenPair: (pairId: string) => void;
}) {
  const disagreements = (comparison?.rows ?? []).filter(row => row.verdict === 'left_only' || row.verdict === 'right_only');
  return (
    <div className="space-y-2 rounded border border-ink/10 bg-parchment/30 p-2 dark:border-text-primary-dark/10 dark:bg-panel-dark/30">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-[10px] font-bold uppercase tracking-[0.18em] text-moss dark:text-brass">Analiz runları</p>
        {comparison?.left_run && comparison.right_run && (
          <span className="rounded bg-brass/15 px-2 py-1 text-[11px] text-brass dark:bg-brass/20">
            Fark: {(comparison.summary.left_only ?? 0) + (comparison.summary.right_only ?? 0)}
          </span>
        )}
      </div>
      <div className="grid gap-2 md:grid-cols-2">
        {runs.map(run => (
          <button
            key={run.id}
            className={`rounded border px-3 py-2 text-left transition ${
              selectedRunId === run.id
                ? 'border-ember bg-ember/10 dark:border-ember/70 dark:bg-ember/15'
                : 'border-ink/10 bg-paper hover:border-ink/25 dark:border-text-primary-dark/10 dark:bg-surface-dark dark:hover:border-text-primary-dark/25'
            }`}
            onClick={() => onSelectRun(run.id)}
          >
            <span className="flex items-center justify-between gap-2">
              <strong className="text-xs">{analysisModeLabel(run.mode)}</strong>
              <StatusBadge status={run.status} />
            </span>
            <span className="mt-1 block text-[11px] text-ink/50 dark:text-text-primary-dark/50">
              {run.pair_count} çift · {run.model ?? 'model yok'} · {formatDateTime(run.created_at)}
            </span>
            {run.error_message && <span className="mt-1 block text-[11px] text-ember">{run.error_message}</span>}
          </button>
        ))}
      </div>
      {comparison?.left_run && comparison.right_run && (
        <div className="rounded border border-ink/10 bg-paper/70 p-2 dark:border-text-primary-dark/10 dark:bg-surface-dark/70">
          <p className="text-[11px] text-ink/55 dark:text-text-primary-dark/55">
            Karşılaştırma: Hibrit ve Tam AI aynı çiftlerde ne kadar ayrışıyor.
            İkisi de şüpheli: {comparison.summary.both_suspicious ?? 0} ·
            Sadece hibrit: {comparison.summary.left_only ?? 0} ·
            Sadece Tam AI: {comparison.summary.right_only ?? 0}
          </p>
          {disagreements.length > 0 && (
            <div className="mt-2 space-y-1">
              {disagreements.slice(0, 6).map((row, index) => {
                const target = row.verdict === 'left_only' ? row.left : row.right;
                return (
                  <div key={`${row.submission_a_name}-${row.submission_b_name}-${index}`} className="flex flex-wrap items-center justify-between gap-2 rounded bg-parchment/40 px-2 py-1.5 text-[11px] dark:bg-panel-dark/40">
                    <span>{row.submission_a_name} ↔ {row.submission_b_name}</span>
                    <button
                      className="rounded border border-ink/15 px-2 py-1 hover:bg-ink/5 dark:border-text-primary-dark/15 dark:hover:bg-text-primary-dark/10"
                      disabled={!target?.pair_id}
                      onClick={() => target?.pair_id && onOpenPair(target.pair_id)}
                    >
                      {comparisonVerdictLabel(row.verdict)}
                    </button>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      )}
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
    queued:    'bg-ink/10 text-ink dark:bg-text-primary-dark/15 dark:text-text-primary-dark/70',
    running:   'bg-ember/15 text-ember dark:bg-ember/20',
    analyzing: 'bg-ember/15 text-ember dark:bg-ember/20',
    completed: 'bg-moss/15 text-moss dark:bg-moss/20',
    failed:    'bg-ember/15 text-ember dark:bg-ember/20',
  };
  const labels: Record<string,string> = {
    draft:'taslak', queued:'sırada', running:'çalışıyor', analyzing:'analiz', completed:'tamam', failed:'hata',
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

function analysisButtonText(status: string, mode: AnalysisMode) {
  if (status === 'analyzing') return 'Analiz sürüyor';
  if (mode === 'full_ai') return 'Tam AI analizini başlat';
  if (mode === 'both') return 'İkisini çalıştır ve karşılaştır';
  return 'Analizi başlat';
}

function analysisModeLabel(mode: string) {
  return mode === 'full_ai' ? 'Tam AI' : 'Hibrit';
}

function comparisonVerdictLabel(verdict: string) {
  const labels: Record<string,string> = {
    both_suspicious: 'İkisi de şüpheli',
    left_only: 'Sadece hibrit şüpheli',
    right_only: 'Sadece Tam AI şüpheli',
    both_clean: 'İkisi de temiz',
  };
  return labels[verdict] ?? verdict;
}

function formatDateTime(value: string | null) {
  if (!value) return 'tarih yok';
  return new Intl.DateTimeFormat('tr-TR', {
    day: '2-digit',
    month: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
  }).format(new Date(value));
}

function llmCategoryLabel(c: string) {
  const m: Record<string,string>={kelime_kopya:'Kelime kopyası',paraphrase:'Paraphrase',ortak_kaynak:'Ortak kaynak',rastlanti:'Rastlantı'};
  return m[c]??c;
}

const PAIR_FILTERS: { key: PairFilter; label: string }[] = [
  { key: 'all', label: 'Tümü' },
  { key: 'definite_copy', label: 'Yüksek olasılık' },
  { key: 'copy_candidate', label: 'Kopya adayı' },
  { key: 'ai_copy', label: 'AI kopya' },
  { key: 'strong_exact', label: 'Birebir güçlü' },
  { key: 'strong_semantic', label: 'Anlamsal güçlü' },
  { key: 'flagged', label: 'Flagli' },
  { key: 'unreviewed', label: 'İncelenmemiş' },
];

function filterPair(pair: Pair, filter: PairFilter) {
  switch (filter) {
    case 'definite_copy':
      return isDefiniteCopy(pair);
    case 'copy_candidate':
      return isCopyCandidate(pair);
    case 'ai_copy':
      return pair.llm_category === 'kelime_kopya' || pair.llm_category === 'paraphrase';
    case 'strong_exact':
      return (pair.minhash_score ?? 0) >= 0.3;
    case 'strong_semantic':
      return (pair.embedding_score ?? 0) >= 0.7;
    case 'flagged':
      return pair.flagged;
    case 'unreviewed':
      return !pair.reviewed;
    case 'all':
    default:
      return true;
  }
}

function isCopyCandidate(pair: Pair) {
  if (!pair.flagged && (pair.llm_category === 'rastlanti' || pair.llm_category === 'ortak_kaynak')) return false;
  return (
    pair.flagged
    || pair.llm_category === 'kelime_kopya'
    || pair.llm_category === 'paraphrase'
    || (pair.minhash_score ?? 0) >= 0.3
    || (pair.embedding_score ?? 0) >= 0.7
  );
}

function isDefiniteCopy(pair: Pair) {
  const summary = summarizeSpans(pair.matched_spans);
  return (
    pair.llm_category === 'kelime_kopya'
    || (pair.minhash_score ?? 0) >= 0.5
    || ((pair.minhash_score ?? 0) >= 0.35 && summary.exact >= 3)
  );
}

function getPairStats(pairs: Pair[]) {
  return {
    all: pairs.length,
    definite_copy: pairs.filter(isDefiniteCopy).length,
    copy_candidate: pairs.filter(isCopyCandidate).length,
    ai_copy: pairs.filter(pair => pair.llm_category === 'kelime_kopya' || pair.llm_category === 'paraphrase').length,
    strong_exact: pairs.filter(pair => (pair.minhash_score ?? 0) >= 0.3).length,
    strong_semantic: pairs.filter(pair => (pair.embedding_score ?? 0) >= 0.7).length,
    flagged: pairs.filter(pair => pair.flagged).length,
    unreviewed: pairs.filter(pair => !pair.reviewed).length,
  } satisfies Record<PairFilter, number>;
}

function pairFilterCount(stats: Record<PairFilter, number>, filter: PairFilter) {
  return stats[filter] ?? 0;
}

function HighlightLegend({ pair }: { pair: PairDetail }) {
  const rawSummary = summarizeSpans(pair.matched_spans);
  const leftSummary = summarizeHighlightRanges(
    buildHighlightRanges(pair.submission_a_text, pair.matched_spans, 'a'),
  );
  const rightSummary = summarizeHighlightRanges(
    buildHighlightRanges(pair.submission_b_text, pair.matched_spans, 'b'),
  );
  return (
    <div className="mt-2 space-y-1.5 text-[11px] text-ink/55 dark:text-text-primary-dark/55">
      <div className="flex flex-wrap items-center gap-2">
        <span className="inline-flex items-center gap-1">
          <span className="inline-block h-2.5 w-2.5 rounded-sm bg-ember/55 ring-1 ring-ember/40" />
          Birebir
        </span>
        <span className="inline-flex items-center gap-1">
          <span className="inline-block h-2.5 w-2.5 rounded-sm bg-moss/35 ring-1 ring-moss/40 dark:bg-moss/50" />
          Anlamsal
        </span>
        <span className="inline-flex items-center gap-1">
          <span className="inline-block h-2.5 w-2.5 rounded-sm bg-brass/45 ring-1 ring-brass/40" />
          Örtüşen
        </span>
        {rawSummary.maxSemanticScore !== null && <span>En yüksek anlamsal: {formatScore(rawSummary.maxSemanticScore)}</span>}
      </div>
      <div className="flex flex-wrap gap-x-3 gap-y-1 text-ink/45 dark:text-text-primary-dark/45">
        <span>Kanıt: {rawSummary.exact} birebir, {rawSummary.semantic} anlamsal</span>
        <span>Gösterim A: {leftSummary.total} blok</span>
        <span>Gösterim B: {rightSummary.total} blok</span>
      </div>
    </div>
  );
}

function renderHighlighted(text: string, spans: Span[], side: 'a'|'b') {
  const ranges = buildHighlightRanges(text, spans, side);
  if (ranges.length === 0) return text;

  const parts:React.ReactNode[]=[];let cur=0;
  ranges.forEach((range, index) => {
    if (range.start > cur) parts.push(<span key={`p-${index}`}>{text.slice(cur,range.start)}</span>);
    parts.push(
      <mark key={`m-${index}`} className={highlightClass(range.kind)} title={highlightTitle(range.kind, range.score ?? null)}>
        {text.slice(range.start,range.end)}
      </mark>
    );
    cur = range.end;
  });
  if (cur < text.length) parts.push(<span key="p-last">{text.slice(cur)}</span>);
  return parts;
}

function buildHighlightRanges(text: string, spans: Span[], side: 'a'|'b'): HighlightRange[] {
  const ranges = spans.flatMap(span => {
    const start = Math.max(0, Math.min(text.length, side === 'a' ? span.a_start : span.b_start));
    const end = Math.max(0, Math.min(text.length, side === 'a' ? span.a_end : span.b_end));
    return end > start ? [{start, end, kind: normalizeSpanKind(span.kind), score: span.score}] : [];
  }).sort((a,b)=>a.start-b.start || b.end-a.end);

  const merged: HighlightRange[] = [];
  for (const range of ranges) {
    const last = merged[merged.length-1];
    const shouldMerge = last && (range.start <= last.end || (range.start <= last.end + 1 && range.kind === last.kind));
    if (!last || !shouldMerge) {
      merged.push({...range});
      continue;
    }

    last.end = Math.max(last.end, range.end);
    last.kind = combineSpanKind(last.kind, range.kind);
    if (typeof range.score === 'number') last.score = Math.max(last.score ?? 0, range.score);
  }

  return merged;
}

function summarizeHighlightRanges(ranges: HighlightRange[]) {
  let exact = 0;
  let semantic = 0;
  let mixed = 0;
  for (const range of ranges) {
    if (range.kind === 'mixed') mixed += 1;
    else if (range.kind === 'semantic') semantic += 1;
    else exact += 1;
  }
  return { exact, semantic, mixed, total: ranges.length };
}

function combineSpanKind(left: SpanKind, right: SpanKind): SpanKind {
  if (left === right) return left;
  return 'mixed';
}

function summarizeSpans(spans: Span[]) {
  let exact = 0;
  let semantic = 0;
  let maxSemanticScore: number | null = null;

  for (const span of spans) {
    if (normalizeSpanKind(span.kind) === 'semantic') {
      semantic += 1;
      if (typeof span.score === 'number') maxSemanticScore = Math.max(maxSemanticScore ?? 0, span.score);
    } else {
      exact += 1;
    }
  }

  return { exact, semantic, maxSemanticScore };
}

function normalizeSpanKind(kind: string): Exclude<SpanKind, 'mixed'> {
  return kind === 'semantic' ? 'semantic' : 'exact';
}

function highlightClass(kind: SpanKind) {
  const classes: Record<SpanKind,string> = {
    exact: 'rounded-sm bg-ember/45 px-0.5 text-ink ring-1 ring-ember/30 dark:bg-ember/35 dark:text-text-primary-dark',
    semantic: 'rounded-sm bg-moss/30 px-0.5 text-ink ring-1 ring-moss/25 dark:bg-moss/45 dark:text-text-primary-dark',
    mixed: 'rounded-sm bg-brass/45 px-0.5 text-ink ring-1 ring-brass/40 dark:bg-brass/35 dark:text-text-primary-dark',
  };
  return classes[kind];
}

function highlightTitle(kind: SpanKind, semanticScore: number | null) {
  if (kind === 'exact') return 'Birebir 5+ kelime eşleşmesi';
  const scoreText = semanticScore !== null ? ` (${formatScore(semanticScore)})` : '';
  if (kind === 'semantic') return `Anlamsal benzerlik${scoreText}`;
  return `Birebir + anlamsal örtüşme${scoreText}`;
}
