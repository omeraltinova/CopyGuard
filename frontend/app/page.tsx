'use client';

import { ChangeEvent, FormEvent, startTransition, useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  AlertTriangle, CheckCircle2, ChevronDown, ChevronLeft, ChevronRight, Circle, Eye, FileUp, Flag,
  Maximize2, Moon, Pause, Pencil, Play, Plus, RefreshCw, Search, Settings, StopCircle, Sun, Trash2, X,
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
  topic_cluster: number | null; topic_keywords: string[];
  included_in_analysis: boolean;
};
type SubmissionDetail = Submission & { extracted_text: string };
type SpanKind = 'exact' | 'semantic' | 'mixed';
type HighlightRange = { start: number; end: number; kind: SpanKind; score?: number };
type Span = {
  a_start: number; a_end: number; b_start: number; b_end: number; kind: string; score?: number;
};
type SectionScore = { section: string; semantic: number; ngram: number };
type Pair = {
  id: string; run_id: string | null;
  submission_a_name: string; submission_b_name: string;
  submission_a_filename: string; submission_b_filename: string;
  minhash_score: number | null; embedding_score: number | null; document_semantic_score: number | null; tfidf_score: number | null;
  chunk_overlap_score: number | null;
  llm_category: string | null; llm_confidence: number | null; llm_explanation: string | null;
  matched_spans: Span[];
  max_section_semantic: number | null; max_section_ngram: number | null;
  max_section_label: string | null; section_breakdown: SectionScore[];
  hybrid_score: number; risk_band: 'low' | 'medium' | 'high';
  reviewed: boolean; flagged: boolean;
};
type PairFilter = 'all' | 'definite_copy' | 'copy_candidate' | 'ai_copy' | 'strong_exact' | 'strong_semantic' | 'flagged' | 'unreviewed';
type AnalysisMode = 'hybrid' | 'full_ai' | 'both';
type PairDetail = Pair & { submission_a_text: string; submission_b_text: string };
type AnalysisStatus = { id: string; status: string; progress: number; analyzed_at: string | null };
type AnalysisRun = {
  id: string; assignment_id: string; mode: 'hybrid' | 'full_ai'; status: string; progress: number;
  model: string | null; error_message: string | null; pair_count: number;
  skip_llm: boolean; llm_pair_count: number | null;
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
  llm: {
    provider: string; model: string; api_key: string | null; api_key_source?: 'env' | 'missing';
    api_base: string | null; max_tokens: number; temperature: number; full_ai_max_chars_per_submission: number;
    model_source?: 'env' | 'database'; api_base_source?: 'env' | 'database';
    max_tokens_source?: 'env' | 'database'; temperature_source?: 'env' | 'database';
    full_ai_max_chars_per_submission_source?: 'env' | 'database';
  };
  embedding: { mode: string; local_model: string; local_model_source?: 'env' | 'database' };
  thresholds: {
    minhash_jaccard: number; embedding_cosine: number;
    llm_trigger_minhash: number; llm_trigger_embedding: number;
    section_ngram: number; tfidf_cosine: number;
  };
  scoring: {
    semantic_weight: number; tfidf_weight: number; chunk_weight: number;
    minhash_weight: number; section_weight: number;
    low_threshold: number; high_threshold: number;
  };
  clustering: { max_k: number; top_terms: number };
};
type LLMModelOption = { id: string; name?: string | null; context_length?: number | null };
type LLMModelsResponse = { ok: boolean; models_url?: string; models: LLMModelOption[] };
type LLMProviderPreset = {
  id: string;
  label: string;
  apiBase: string | null;
  protocol: string;
  note: string;
};
type WorkflowStep = { label: string; hint: string; status: 'done' | 'active' | 'waiting' };
type SettingsTab = 'llm' | 'model' | 'thresholds' | 'scoring' | 'local' | 'advanced';
type AssignmentTab = 'prepare' | 'files' | 'review' | 'reports';

const LLM_PROVIDER_PRESETS: LLMProviderPreset[] = [
  { id: 'openrouter', label: 'OpenRouter', apiBase: 'https://openrouter.ai/api/v1', protocol: 'OpenAI uyumlu', note: 'Tek anahtarla çoklu model kataloğu' },
  { id: 'openai', label: 'OpenAI', apiBase: 'https://api.openai.com/v1', protocol: 'OpenAI', note: 'GPT modelleri ve /models listesi' },
  { id: 'anthropic', label: 'Claude', apiBase: 'https://api.anthropic.com/v1', protocol: 'Anthropic', note: 'Claude Messages API' },
  { id: 'gemini', label: 'Gemini', apiBase: 'https://generativelanguage.googleapis.com/v1beta/openai', protocol: 'OpenAI uyumlu', note: 'Google Gemini OpenAI uyumlu endpoint' },
  { id: 'custom_openai', label: 'Özel OpenAI', apiBase: null, protocol: 'OpenAI uyumlu', note: 'Kendi /v1 veya /chat/completions URL adresiniz' },
  { id: 'custom_anthropic', label: 'Özel Anthropic', apiBase: null, protocol: 'Anthropic', note: 'Kendi /v1 veya /messages URL adresiniz' },
];

const SETTINGS_TABS: { id: SettingsTab; label: string }[] = [
  { id: 'llm', label: 'LLM' },
  { id: 'model', label: 'Model' },
  { id: 'thresholds', label: 'Eşikler' },
  { id: 'scoring', label: 'Skor' },
  { id: 'local', label: 'Yerel' },
  { id: 'advanced', label: 'Gelişmiş' },
];

const ASSIGNMENT_TABS: { id: AssignmentTab; label: string }[] = [
  { id: 'prepare', label: 'Hazırlık' },
  { id: 'files', label: 'Dosyalar' },
  { id: 'review', label: 'İnceleme' },
  { id: 'reports', label: 'Raporlar' },
];

/* ------------------------------------------------------------------ */
/*  Home                                                               */
/* ------------------------------------------------------------------ */

export default function Home() {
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
  const [hybridSkipLLM, setHybridSkipLLM]  = useState(true);
  const [assignmentTab, setAssignmentTab] = useState<AssignmentTab>('prepare');
  const [selectedPair, setSelectedPair]      = useState<PairDetail | null>(null);
  const [expandComparison, setExpandComparison] = useState(false);
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [files, setFiles]                   = useState<FileList | null>(null);
  const [busy, setBusy]                     = useState(false);
  const [message, setMessage]               = useState('');
  const [error, setError]                   = useState('');
  const [dark, setDark]                     = useState(false);
  const [editCourseId, setEditCourseId]          = useState('');
  const [editCourseName, setEditCourseName]      = useState('');
  const [editAssignmentId, setEditAssignmentId]  = useState('');
  const [editAssignmentTitle, setEditAssignmentTitle] = useState('');
  const [settingsShow, setSettingsShow]     = useState(false);
  const [selectedSubmissionIds, setSelectedSubmissionIds] = useState<Set<string>>(new Set());
  const [submissionBulkMode, setSubmissionBulkMode] = useState(false);
  const [submissionPreview, setSubmissionPreview] = useState<SubmissionDetail | null>(null);
  const [submissionPreviewOpen, setSubmissionPreviewOpen] = useState(false);
  const [submissionPreviewLoading, setSubmissionPreviewLoading] = useState(false);
  const [submissionsPopupOpen, setSubmissionsPopupOpen] = useState(false);
  const selectAllRef = useRef<HTMLInputElement>(null);

  const toastTimer = useRef<ReturnType<typeof setTimeout>>();

  useEffect(() => {
    const s = localStorage.getItem('theme');
    const prefers = window.matchMedia('(prefers-color-scheme: dark)').matches;
    setDark(s === 'dark' || (!s && prefers));
  }, []);
  useEffect(() => {
    document.documentElement.classList.toggle('dark', dark);
    localStorage.setItem('theme', dark ? 'dark' : 'light');
  }, [dark]);

  // eslint-disable-next-line react-hooks/exhaustive-deps
  useEffect(() => { void refreshCourses(); }, []);
  useEffect(() => {
    if (!selectedAssignmentId) {
      setAssignment(null); setPairs([]); setRuns([]); setSelectedRunId('');
      setRunComparison(null); setPairFilter('all'); setSelectedPair(null);
      setSelectedSubmissionIds(new Set());
      setSubmissionBulkMode(false);
      return;
    }
    setSelectedSubmissionIds(new Set());
    setSubmissionBulkMode(false);
    setSubmissionsPopupOpen(false);
    setAssignmentTab('prepare');
    void refreshAssignment(selectedAssignmentId);
    void refreshRuns(selectedAssignmentId);
    setPairFilter('all');
    // eslint-disable-next-line react-hooks/exhaustive-deps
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
        setSelectedPair(cur => cur && nextPairs.some(p => p.id === cur.id) ? cur : null);
      });
      if (status.status === 'completed') setMessage('Analiz tamamlandı.');
      else if (status.status === 'failed') setError('Analiz başarısız oldu.');
      else if (status.status === 'draft') setMessage('Analiz sıfırlandı.');
      else if (status.status === 'paused') setMessage('Analiz durduruldu. Devam etmek için "Devam et" butonuna tıklayın.');
    }

    function handleStatus(event: MessageEvent<string>) {
      const status = JSON.parse(event.data) as AnalysisStatus;
      if (status.id !== selectedAssignmentId || cancelled) return;
      if (status.status === 'completed' || status.status === 'failed' || status.status === 'draft' || status.status === 'paused') {
        finalized = true; source.close(); void refreshAfterFinalStatus(status); return;
      }
      startTransition(() => {
        setAssignment(cur => cur && cur.id === selectedAssignmentId
          ? { ...cur, status: status.status, progress: status.progress } : cur);
      });
    }

    source.addEventListener('status', handleStatus as EventListener);
    source.onerror = () => {
      if (!cancelled && !finalized)
        setError('Analiz canlı bağlantısı koptu. Yenilemeyi veya analizi sıfırlamayı deneyin.');
      source.close();
    };
    return () => { cancelled = true; source.removeEventListener('status', handleStatus as EventListener); source.close(); };
  }, [assignment?.status, selectedAssignmentId, selectedCourseId]);

  const submissionsList = assignment?.submissions ?? [];
  const includedSubmissionsCount = submissionsList.filter(s => s.included_in_analysis).length;
  const excludedSubmissionsCount = submissionsList.length - includedSubmissionsCount;
  useEffect(() => {
    const el = selectAllRef.current;
    if (!el) return;
    if (!submissionBulkMode) {
      el.indeterminate = false;
      return;
    }
    el.indeterminate =
      selectedSubmissionIds.size > 0 && selectedSubmissionIds.size < submissionsList.length;
  }, [selectedSubmissionIds, submissionsList.length, submissionBulkMode]);

  useEffect(() => { (message || error) ? startToast() : undefined; }, [message, error]);
  function startToast() {
    clearTimeout(toastTimer.current);
    toastTimer.current = setTimeout(() => { setMessage(''); setError(''); }, 4500);
  }

  const selectedCourse = useMemo(() => courses.find(c => c.id === selectedCourseId), [courses, selectedCourseId]);
  const pairStats = getPairStats(pairs);
  const visiblePairs = pairs.filter(pair => filterPair(pair, pairFilter));
  const completedRuns = runs.filter(run => run.status === 'completed');
  const workflowSteps = useMemo(
    () => buildWorkflowSteps(selectedCourse, assignment, runs, pairs),
    [assignment, pairs, runs, selectedCourse]
  );
  const selectedCourseAssignmentCount = selectedCourse?.assignment_count ?? selectedCourse?.assignments?.length ?? 0;
  const workflowHasIncompleteSteps = workflowSteps.some(step => step.status !== 'done');
  const showWorkflowRail = workflowHasIncompleteSteps && (
    courses.length === 0 || Boolean(assignment) || Boolean(selectedCourse && selectedCourseAssignmentCount === 0)
  );
  /** Toplu seçim açık ve en az bir dosya seçiliyken sol menü ödev aksiyonları görünsün. */
  const showHomeworkRowActions =
    submissionsList.length > 0 && submissionBulkMode && selectedSubmissionIds.size > 0;

  /* ---- API helpers ---- */
  async function refreshCourses() {
    const data = await apiGet<Course[]>('/api/courses');
    setCourses(data);
    if (!selectedCourseId && data.length) {
      setScId(data[0].id);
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
    const nextRunId = (preferredRunId && data.some(r => r.id === preferredRunId))
      ? preferredRunId : data[0]?.id ?? '';
    setRuns(data);
    setSelectedRunId(nextRunId);
    await refreshPairs(aid, nextRunId);
    await refreshComparison(aid);
  }
  async function refreshComparison(aid: string) {
    try { setRunComparison(await apiGet<RunComparison>(`/api/assignments/${aid}/runs/compare`)); }
    catch { setRunComparison(null); }
  }

  async function handleGlobalRefresh() {
    setBusy(true);
    try {
      await refreshCourses();
      if (selectedAssignmentId) {
        await refreshAssignment(selectedAssignmentId);
        await refreshRuns(selectedAssignmentId);
      }
    } finally {
      setBusy(false);
    }
  }

  async function runAction(fn: () => Promise<void>) {
    setBusy(true); setError('');
    try { await fn(); } catch (e) { setError(e instanceof Error ? e.message : 'Beklenmeyen hata.'); }
    finally { setBusy(false); }
  }

  /* ---- actions ---- */
  async function createCourse(e: FormEvent) {
    e.preventDefault();
    await runAction(async () => {
      const c = await apiJson<Course>('/api/courses', 'POST', { name: courseName });
      setCourseName(''); setShowCIn(false); setScId(c.id);
      await refreshCourses(); setMessage('Ders oluşturuldu.');
    });
  }
  async function createAssignment(e: FormEvent) {
    e.preventDefault();
    if (!selectedCourseId) return;
    await runAction(async () => {
      const a = await apiJson<Assignment>(`/api/courses/${selectedCourseId}/assignments`, 'POST', { title: assignmentTitle });
      setAtitle(''); setShowAIn(false); setSaId(a.id);
      await refreshSelCourse(); setMessage('Ödev oluşturuldu.');
    });
  }
  async function deleteCourse(cid: string, ev: React.MouseEvent) {
    ev.stopPropagation();
    await runAction(async () => {
      await apiJson(`/api/courses/${cid}`, 'DELETE');
      if (selectedCourseId === cid) { setScId(''); setSaId(''); setAssignment(null); setPairs([]); setSelectedPair(null); }
      await refreshCourses(); setMessage('Ders silindi.');
    });
  }
  async function deleteAssignment(aid: string, ev: React.MouseEvent) {
    ev.stopPropagation();
    await runAction(async () => {
      await apiJson(`/api/assignments/${aid}`, 'DELETE');
      if (selectedAssignmentId === aid) { setSaId(''); setAssignment(null); setPairs([]); setRuns([]); setSelectedRunId(''); setRunComparison(null); setSelectedPair(null); }
      await refreshSelCourse(); setMessage('Ödev silindi.');
    });
  }
  async function toggleSubmissionInclusion(sid: string, included: boolean) {
    await runAction(async () => {
      await apiJson(`/api/submissions/${sid}`, 'PATCH', { included_in_analysis: included });
      if (submissionPreview?.id === sid) {
        setSubmissionPreview(prev => prev ? { ...prev, included_in_analysis: included } : prev);
      }
      if (selectedAssignmentId) {
        await refreshAssignment(selectedAssignmentId);
      }
      setMessage(included ? 'Dosya analize dahil edildi.' : 'Dosya analizden çıkarıldı.');
    });
  }
  async function deleteSubmission(sid: string) {
    if (!window.confirm('Bu dosyayı silmek istediğinize emin misiniz? Analiz sonuçları sıfırlanır.')) return;
    await runAction(async () => {
      await apiJson(`/api/submissions/${sid}`, 'DELETE');
      setSelectedSubmissionIds(prev => {
        const n = new Set(prev);
        n.delete(sid);
        return n;
      });
      if (submissionPreview?.id === sid) {
        setSubmissionPreviewOpen(false);
        setSubmissionPreview(null);
      }
      if (selectedAssignmentId) {
        await refreshAssignment(selectedAssignmentId);
        await refreshRuns(selectedAssignmentId);
        await refreshSelCourse();
      }
      setMessage('Dosya silindi.');
    });
  }
  async function deleteSelectedSubmissions() {
    const ids = [...selectedSubmissionIds];
    if (ids.length === 0) return;
    if (
      !window.confirm(
        `Seçilen ${ids.length} dosyayı silmek istediğinize emin misiniz? Analiz sonuçları sıfırlanır.`,
      )
    ) {
      return;
    }
    await runAction(async () => {
      for (const sid of ids) {
        await apiJson(`/api/submissions/${sid}`, 'DELETE');
      }
      setSelectedSubmissionIds(new Set());
      if (submissionPreview && ids.includes(submissionPreview.id)) {
        setSubmissionPreviewOpen(false);
        setSubmissionPreview(null);
      }
      if (selectedAssignmentId) {
        await refreshAssignment(selectedAssignmentId);
        await refreshRuns(selectedAssignmentId);
        await refreshSelCourse();
      }
      setMessage(`${ids.length} dosya silindi.`);
    });
  }
  function toggleSubmissionSelected(id: string) {
    setSelectedSubmissionIds(prev => {
      const n = new Set(prev);
      if (n.has(id)) n.delete(id);
      else n.add(id);
      return n;
    });
  }
  function toggleSelectAllSubmissions() {
    setSelectedSubmissionIds(prev => {
      if (prev.size === submissionsList.length) return new Set();
      return new Set(submissionsList.map(s => s.id));
    });
  }

  function exitSubmissionBulkMode() {
    setSubmissionBulkMode(false);
    setSelectedSubmissionIds(new Set());
  }

  async function openSubmissionPreview(submissionId: string) {
    setSubmissionPreviewOpen(true);
    setSubmissionPreview(null);
    setSubmissionPreviewLoading(true);
    setError('');
    try {
      const data = await apiGet<SubmissionDetail>(`/api/submissions/${submissionId}`);
      setSubmissionPreview(data);
    } catch (e) {
      setSubmissionPreviewOpen(false);
      setError(e instanceof Error ? e.message : 'Önizleme yüklenemedi.');
    } finally {
      setSubmissionPreviewLoading(false);
    }
  }
  async function renameCourse(cid: string) {
    if (!editCourseName.trim()) return;
    await runAction(async () => {
      await apiJson(`/api/courses/${cid}`, 'PATCH', { name: editCourseName });
      setEditCourseId(''); setEditCourseName(''); await refreshCourses(); setMessage('Ders adı güncellendi.');
    });
  }
  async function renameAssignment(aid: string) {
    if (!editAssignmentTitle.trim()) return;
    await runAction(async () => {
      await apiJson(`/api/assignments/${aid}`, 'PATCH', { title: editAssignmentTitle });
      setEditAssignmentId(''); setEditAssignmentTitle('');
      if (selectedAssignmentId === aid) await refreshAssignment(aid);
      await refreshSelCourse(); setMessage('Ödev adı güncellendi.');
    });
  }
  async function uploadFiles(e: FormEvent) {
    e.preventDefault();
    if (!selectedAssignmentId || !files?.length) return;
    await runAction(async () => {
      const fd = new FormData();
      Array.from(files).forEach(f => fd.append('files', f));
      await apiForm(`/api/assignments/${selectedAssignmentId}/submissions`, fd);
      setRuns([]); setSelectedRunId(''); setRunComparison(null); setPairs([]); setSelectedPair(null);
      setSelectedSubmissionIds(new Set());
      setSubmissionBulkMode(false);
      setSubmissionsPopupOpen(false);
      setFiles(null); await refreshAssignment(selectedAssignmentId); await refreshSelCourse();
      setMessage('Dosyalar yüklendi.');
    });
  }
  async function analyze() {
    if (!selectedAssignmentId) return;
    await runAction(async () => {
      const payload: { mode: string; skip_llm?: boolean } = { mode: analysisMode };
      if (analysisMode === 'hybrid' && hybridSkipLLM) payload.skip_llm = true;
      const response = await apiJson<AnalyzeResponse>(`/api/assignments/${selectedAssignmentId}/analyze`, 'POST', payload);
      setSelectedPair(null);
      setRunComparison(null);
      setAssignment(cur => cur ? { ...cur, status: 'analyzing', progress: 0 } : cur);
      await refreshRuns(selectedAssignmentId, response.runs[0]?.id ?? '');
      await refreshSelCourse();
      setMessage(
        analysisMode === 'both' ? 'Hibrit + Tam AI analizi başlatıldı.' :
        analysisMode === 'full_ai' ? 'Tam AI analizi başlatıldı.' :
        hybridSkipLLM ? 'Hibrit analiz başlatıldı (AI çağrısı yok).' :
        'Hibrit analiz başlatıldı (AI çağrıları eşik üstü çiftlerde).'
      );
    });
  }
  async function pauseAnalysis() {
    if (!selectedAssignmentId) return;
    await runAction(async () => {
      await apiJson(`/api/assignments/${selectedAssignmentId}/pause`, 'POST');
    });
  }
  async function stopAnalysis() {
    if (!selectedAssignmentId) return;
    const pairCount = assignment?.pair_count ?? 0;
    if (!window.confirm(
      `Analizi yarıda bırakmak istiyor musunuz?\n\nO ana kadar hesaplanan ${pairCount} çift kaydedilecek, analiz devam etmeyecek. Sonradan sıfırlayıp yeniden başlatabilirsiniz.`
    )) return;
    await runAction(async () => {
      await apiJson(`/api/assignments/${selectedAssignmentId}/stop`, 'POST');
    });
  }
  async function resumeAnalysis() {
    if (!selectedAssignmentId) return;
    await runAction(async () => {
      const result = await apiJson<{ status: string; run_id: string }>(`/api/assignments/${selectedAssignmentId}/resume`, 'POST');
      setAssignment(cur => cur ? { ...cur, status: 'analyzing' } : cur);
      await refreshRuns(selectedAssignmentId, result.run_id);
      setMessage('Analiz devam ediyor...');
    });
  }
  async function resetAnalysis() {
    if (!selectedAssignmentId) return;
    const ok = window.confirm('Analiz durumu, eşleşme sonuçları ve işaretlemeler sıfırlansın mı? Yüklenen dosyalar kalır.');
    if (!ok) return;
    await runAction(async () => {
      const reset = await apiJson<Assignment>(`/api/assignments/${selectedAssignmentId}/reset-analysis`, 'POST');
      setAssignment(reset); setPairs([]); setRuns([]); setSelectedRunId('');
      setRunComparison(null); setSelectedPair(null);
      await refreshSelCourse(); setMessage('Analiz sıfırlandı.');
    });
  }
  async function openPair(pid: string) {
    await runAction(async () => {
      setSelectedPair(await apiGet<PairDetail>(`/api/pairs/${pid}`));
      setExpandComparison(true);
    });
  }
  async function updatePair(pid: string, patch: Partial<Pair>) {
    await runAction(async () => {
      await apiJson(`/api/pairs/${pid}`, 'PATCH', patch);
      if (selectedAssignmentId) await refreshPairs(selectedAssignmentId, selectedRunId);
      if (selectedPair?.id === pid) setSelectedPair({ ...selectedPair, ...patch });
    });
  }
  async function selectRun(runId: string) {
    if (!selectedAssignmentId) return;
    if (runId === selectedRunId) return;
    setSelectedRunId(runId);
    setSelectedPair(null);
    await refreshPairs(selectedAssignmentId, runId);
  }

  const selectCourse = useCallback(async (cid: string) => {
    setScId(cid); setSaId(''); setRuns([]); setSelectedRunId(''); setRunComparison(null);
    const d = await apiGet<Course>(`/api/courses/${cid}`);
    setCourses(prev => prev.map(c => c.id === d.id ? d : c));
  }, []);

  /* ---- render ---- */
  return (
    <main className="relative min-h-screen bg-paper text-ink dark:bg-surface-dark dark:text-text-primary-dark">
      {/* NAVBAR */}
      <nav className="sticky top-0 z-20 border-b border-ink/15 bg-paper/90 px-4 py-2 backdrop-blur-sm lg:px-6 dark:border-text-primary-dark/15 dark:bg-surface-dark/90">
        <div className="flex items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <div className="flex h-8 w-8 items-center justify-center bg-ink text-paper dark:bg-text-primary-dark dark:text-surface-dark">
              <Search className="h-4 w-4" />
            </div>
            <div>
              <h1 className="text-base font-bold leading-tight tracking-[-0.03em] md:text-lg">CopyGuard</h1>
            </div>
          </div>

          <div className="hidden min-w-0 flex-1 items-center gap-1.5 text-sm md:flex">
            <span className={selectedCourse ? 'font-medium' : 'text-ink/40 dark:text-text-primary-dark/40'}>
              {selectedCourse?.name ?? 'Ders seçilmedi'}
            </span>
            {assignment && (
              <>
                <span className="text-ink/30 dark:text-text-primary-dark/30">·</span>
                <span className="truncate font-medium">{assignment.title}</span>
                <StatusBadge status={assignment.status} />
              </>
            )}
          </div>

          <div className="flex shrink-0 items-center gap-1.5">
            <IconBtn onClick={() => setDark(v => !v)} title="Tema değiştir">
              {dark ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </IconBtn>
            <IconBtn onClick={() => setSettingsShow(true)} title="Ayarlar">
              <Settings className="h-4 w-4" />
            </IconBtn>
            <IconBtn onClick={() => void handleGlobalRefresh()} title="Yenile">
              <RefreshCw className="h-4 w-4" />
            </IconBtn>
            <button
              className="rounded bg-ink px-3 py-1.5 text-[11px] font-medium text-paper transition hover:bg-ink/80 dark:bg-text-primary-dark dark:text-surface-dark dark:hover:opacity-80"
              onClick={async () => {
                try { const r = await apiGet<{ ok: boolean }>('/api/health'); setMessage(r.ok ? 'Sunucu: OK' : 'Sunucu: hata'); }
                catch { setError('Sunucu bağlantısı yok'); }
              }}>
              Durum
            </button>
          </div>
        </div>
      </nav>

      {/* MAIN LAYOUT */}
      <div className={`grid transition-[grid-template-columns] duration-300 ease-in-out ${sidebarCollapsed ? 'lg:grid-cols-[3.25rem_1fr]' : 'lg:grid-cols-[15rem_1fr]'}`}>
        {/* SIDEBAR */}
        <aside className="flex flex-col border-b border-ink/10 bg-parchment/30 lg:sticky lg:top-[53px] lg:h-[calc(100vh-53px)] lg:border-b-0 lg:border-r dark:border-text-primary-dark/10 dark:bg-panel-dark/30">
          {/* Sidebar toggle button (desktop) */}
          <button
            className="hidden lg:flex items-center gap-2 h-10 w-full border-b border-ink/10 px-2.5 text-ink/60 transition-all hover:bg-ink/8 hover:text-ink dark:border-text-primary-dark/10 dark:text-text-primary-dark/50 dark:hover:bg-text-primary-dark/8 dark:hover:text-text-primary-dark"
            onClick={() => setSidebarCollapsed(v => !v)}
            title={sidebarCollapsed ? 'Menüyü aç' : 'Menüyü küçült'}>
            {sidebarCollapsed ? (
              <ChevronRight className="h-4 w-4 mx-auto" />
            ) : (
              <>
                <ChevronLeft className="h-4 w-4 shrink-0" />
                <span className="text-[11px] font-medium">Menüyü küçült</span>
              </>
            )}
          </button>

          {/* Mobile toggle bar */}
          <button
            className="lg:hidden flex items-center gap-2 border-b border-ink/10 px-3 py-2.5 text-xs text-ink/60 transition hover:bg-ink/5 dark:border-text-primary-dark/10 dark:text-text-primary-dark/60 dark:hover:bg-text-primary-dark/5"
            onClick={() => setSidebarCollapsed(v => !v)}>
            {sidebarCollapsed ? <ChevronDown className="h-3.5 w-3.5" /> : <ChevronRight className="h-3.5 w-3.5 rotate-90" />}
            <span className="font-medium">{sidebarCollapsed ? 'Menüyü göster' : 'Menüyü gizle'}</span>
          </button>

          {/* Collapsed sidebar: mini course/assignment icons */}
          {sidebarCollapsed && (
            <div className="hidden lg:flex flex-col items-center gap-1.5 py-3 px-1.5 overflow-y-auto flex-1">
              {/* Collapsed: courses */}
              {courses.map(course => (
                <button
                  key={course.id}
                  className={`group relative flex h-8 w-8 items-center justify-center rounded-md text-[11px] font-bold transition ${selectedCourseId === course.id ? 'bg-ink text-paper dark:bg-text-primary-dark dark:text-surface-dark' : 'text-ink/50 hover:bg-ink/10 hover:text-ink dark:text-text-primary-dark/50 dark:hover:bg-text-primary-dark/10 dark:hover:text-text-primary-dark'}`}
                  onClick={() => { setSidebarCollapsed(false); void selectCourse(course.id); }}
                  title={course.name}>
                  {course.name.charAt(0).toUpperCase()}
                  {course.assignment_count > 0 && (
                    <span className="absolute -right-0.5 -top-0.5 flex h-3.5 w-3.5 items-center justify-center rounded-full bg-moss text-[8px] font-bold text-paper dark:bg-moss/80">{course.assignment_count}</span>
                  )}
                </button>
              ))}
              {/* Collapsed: selected course assignments */}
              {selectedCourse && (selectedCourse.assignments ?? []).length > 0 && (
                <>
                  <div className="my-1 h-px w-5 bg-ink/15 dark:bg-text-primary-dark/15" />
                  {(selectedCourse.assignments ?? []).map(item => (
                    <button
                      key={item.id}
                      className={`relative flex h-8 w-8 items-center justify-center rounded-md text-[11px] font-bold transition ${selectedAssignmentId === item.id ? 'bg-ember text-paper dark:bg-ember/80 dark:text-text-primary-dark' : 'text-ink/40 hover:bg-ink/10 hover:text-ink dark:text-text-primary-dark/40 dark:hover:bg-text-primary-dark/10 dark:hover:text-text-primary-dark'}`}
                      onClick={() => { setSidebarCollapsed(false); setSaId(item.id); }}
                      title={item.title}>
                      {item.title.charAt(0).toUpperCase()}
                    </button>
                  ))}
                </>
              )}
              {/* Collapsed: new course/assignment buttons */}
              <div className="mt-auto flex flex-col gap-1.5 pt-2">
                <button
                  className="flex h-7 w-7 items-center justify-center rounded-md border border-dashed border-ink/25 text-ink/40 transition hover:border-ink/50 hover:text-ink dark:border-text-primary-dark/25 dark:text-text-primary-dark/40 dark:hover:border-text-primary-dark/50 dark:hover:text-text-primary-dark"
                  onClick={() => setSidebarCollapsed(false)}
                  title="Yeni ders ekle">
                  <Plus className="h-3 w-3" />
                </button>
              </div>
            </div>
          )}

          {/* Expanded sidebar content */}
          <div className={`flex-1 overflow-y-auto p-3 ${sidebarCollapsed ? 'lg:hidden' : ''}`}>
            {/* courses */}
            <div className="mb-5">
              <div className="mb-2 flex items-center justify-between">
                <h2 className="text-[10px] font-bold uppercase tracking-[0.2em] text-moss dark:text-brass">Dersler</h2>
                <IconBtnSm onClick={() => setShowCIn(v => !v)} title="Yeni ders">
                  {showCourseInput ? <X className="h-3 w-3" /> : <Plus className="h-3 w-3" />}
                </IconBtnSm>
              </div>
              {showCourseInput && (
                <form className="mb-2 flex gap-1.5" onSubmit={e => void createCourse(e)}>
                  <input autoFocus className="min-w-0 flex-1 rounded border border-ink/20 bg-paper px-2 py-1.5 text-xs outline-none transition focus:border-ink/50 dark:border-text-primary-dark/20 dark:bg-surface-dark dark:text-text-primary-dark dark:focus:border-text-primary-dark/50" placeholder="Ders adı" value={courseName} onChange={e => setCourseName(e.target.value)} />
                  <button className="rounded bg-ink px-2.5 py-1.5 text-xs font-medium text-paper transition hover:opacity-80 disabled:opacity-40 dark:bg-text-primary-dark dark:text-surface-dark" disabled={busy || !courseName.trim()}>Ekle</button>
                </form>
              )}
              <div className="space-y-0.5">
                {courses.map(course => (
                  <div key={course.id} className={`group flex items-center rounded border transition ${selectedCourseId === course.id ? 'border-ink bg-paper dark:border-text-primary-dark dark:bg-surface-dark' : 'border-transparent hover:border-ink/20 dark:hover:border-text-primary-dark/20'}`}>
                    {editCourseId === course.id ? (
                      <form className="flex flex-1 items-center px-2 py-1" onSubmit={e => { e.preventDefault(); void renameCourse(course.id); }}>
                        <input autoFocus className="w-full bg-transparent text-xs outline-none" value={editCourseName} onChange={e => setEditCourseName(e.target.value)} onBlur={() => void renameCourse(course.id)} onKeyDown={e => { if (e.key === 'Escape') { setEditCourseId(''); setEditCourseName(''); } }} />
                      </form>
                    ) : (
                      <button className="flex flex-1 items-center justify-between px-2.5 py-2 text-left text-xs" onClick={() => void selectCourse(course.id)}>
                        <span className="truncate font-medium">{course.name}</span>
                        <span className="ml-1.5 shrink-0 rounded-full bg-ink/10 px-1.5 py-0.5 text-[10px] tabular-nums dark:bg-text-primary-dark/10">{course.assignment_count}</span>
                      </button>
                    )}
                    <button className="mr-0.5 flex shrink-0 rounded p-2 text-ink/35 transition hover:text-ember sm:hidden sm:p-1 sm:text-ink/30 sm:group-hover:flex dark:text-text-primary-dark/35 dark:hover:text-ember sm:dark:text-text-primary-dark/30" onClick={ev => { ev.stopPropagation(); setEditCourseId(course.id); setEditCourseName(course.name); }} title="Yeniden adlandır"><Pencil className="h-3.5 w-3.5 sm:h-3 sm:w-3" /></button>
                    <button className="mr-0.5 flex shrink-0 rounded p-2 text-ink/35 transition hover:text-ember sm:hidden sm:p-1 sm:text-ink/30 sm:group-hover:flex dark:text-text-primary-dark/35 dark:hover:text-ember sm:dark:text-text-primary-dark/30" onClick={ev => void deleteCourse(course.id, ev)} title="Sil"><Trash2 className="h-3.5 w-3.5 sm:h-3 sm:w-3" /></button>
                  </div>
                ))}
              </div>
            </div>

            {/* assignments */}
            <div>
              <div className="mb-2 flex items-center justify-between">
                <h2 className="text-[10px] font-bold uppercase tracking-[0.2em] text-moss dark:text-brass">Ödevler</h2>
                <IconBtnSm onClick={() => setShowAIn(v => !v)} disabled={!selectedCourseId} title="Yeni ödev">
                  {showAssignmentInput ? <X className="h-3 w-3" /> : <Plus className="h-3 w-3" />}
                </IconBtnSm>
              </div>
              {showAssignmentInput && (
                <form className="mb-2 flex gap-1.5" onSubmit={e => void createAssignment(e)}>
                  <input autoFocus className="min-w-0 flex-1 rounded border border-ink/20 bg-paper px-2 py-1.5 text-xs outline-none transition focus:border-ink/50 dark:border-text-primary-dark/20 dark:bg-surface-dark dark:text-text-primary-dark dark:focus:border-text-primary-dark/50" placeholder="Ödev başlığı" value={assignmentTitle} onChange={e => setAtitle(e.target.value)} />
                  <button className="rounded bg-ink px-2.5 py-1.5 text-xs font-medium text-paper transition hover:opacity-80 disabled:opacity-40 dark:bg-text-primary-dark dark:text-surface-dark" disabled={busy || !assignmentTitle.trim() || !selectedCourseId}>Ekle</button>
                </form>
              )}
              <div className="space-y-0.5">
                {(selectedCourse?.assignments ?? []).map(item => (
                  <div key={item.id} className={`group flex items-center rounded border transition ${selectedAssignmentId === item.id ? 'border-ember bg-paper dark:border-ember/70 dark:bg-surface-dark' : 'border-transparent hover:border-ink/20 dark:hover:border-text-primary-dark/20'}`}>
                    {editAssignmentId === item.id ? (
                      <form className="flex flex-1 items-center px-2 py-1" onSubmit={e => { e.preventDefault(); void renameAssignment(item.id); }}>
                        <input autoFocus className="w-full bg-transparent text-xs outline-none" value={editAssignmentTitle} onChange={e => setEditAssignmentTitle(e.target.value)} onBlur={() => void renameAssignment(item.id)} onKeyDown={e => { if (e.key === 'Escape') { setEditAssignmentId(''); setEditAssignmentTitle(''); } }} />
                      </form>
                    ) : (
                      <button className="flex flex-1 flex-col px-2.5 py-2 text-left text-xs" onClick={() => setSaId(item.id)}>
                        <span className="truncate font-medium">{item.title}</span>
                        <span className="mt-0.5 flex items-center gap-1.5 text-[10px] text-ink/50 dark:text-text-primary-dark/50">
                          {item.submission_count} dosya · {item.pair_count} çift
                        </span>
                      </button>
                    )}
                    <button
                      type="button"
                      className={`mr-0.5 shrink-0 rounded p-2 text-ink/35 transition hover:text-ember sm:p-1 sm:text-ink/30 dark:text-text-primary-dark/35 dark:hover:text-ember sm:dark:text-text-primary-dark/30 ${
                        showHomeworkRowActions ? 'block' : 'block sm:hidden sm:group-hover:block'
                      }`}
                      onClick={ev => {
                        ev.stopPropagation();
                        setEditAssignmentId(item.id);
                        setEditAssignmentTitle(item.title);
                      }}
                      title="Yeniden adlandır"
                    >
                      <Pencil className="h-3.5 w-3.5 sm:h-3 sm:w-3" />
                    </button>
                    <button
                      type="button"
                      className={`mr-0.5 shrink-0 rounded p-2 text-ink/35 transition hover:text-ember sm:p-1 sm:text-ink/30 dark:text-text-primary-dark/35 dark:hover:text-ember sm:dark:text-text-primary-dark/30 ${
                        showHomeworkRowActions ? 'block' : 'block sm:hidden sm:group-hover:block'
                      }`}
                      onClick={ev => void deleteAssignment(item.id, ev)}
                      title="Sil"
                    >
                      <Trash2 className="h-3.5 w-3.5 sm:h-3 sm:w-3" />
                    </button>
                  </div>
                ))}
              </div>
            </div>
          </div>

          <div className={`border-t border-ink/10 px-3 py-2 dark:border-text-primary-dark/10 ${sidebarCollapsed ? 'lg:hidden' : ''}`}>
            <p className="text-[10px] text-ink/40 dark:text-text-primary-dark/40">
              {courses.length} ders · {courses.reduce((s, c) => s + c.assignment_count, 0)} ödev
            </p>
          </div>
        </aside>

        {/* MAIN CONTENT */}
        <section className="min-w-0 p-4 lg:p-6">
          <div className="space-y-5">
            {showWorkflowRail && <WorkflowRail steps={workflowSteps} />}
            {assignment && (
              <AssignmentWorkspaceTabs
                active={assignmentTab}
                onChange={setAssignmentTab}
                fileCount={assignment.submission_count}
                pairCount={pairs.length}
                reportCount={runs.length}
              />
            )}
            <section className="space-y-5">
              {/* Upload & Analyze */}
              {(!assignment || assignmentTab !== 'review') && <Panel title={assignment ? assignmentPanelTitle(assignmentTab) : (selectedCourse ? selectedCourse.name : 'Hoş geldin')}>
                {!assignment ? (
                  selectedCourse ? (
                    <div className="space-y-4">
                      {selectedCourse.instructor_name && (
                        <p className="text-xs text-ink/50 dark:text-text-primary-dark/50">
                          {selectedCourse.instructor_name}
                        </p>
                      )}
                      <div className="grid gap-2 sm:grid-cols-3">
                        <Metric label="Ödev" value={String(selectedCourse.assignment_count)} />
                        <Metric label="Toplam dosya" value={String((selectedCourse.assignments ?? []).reduce((s, a) => s + a.submission_count, 0))} />
                        <Metric label="Toplam çift" value={String((selectedCourse.assignments ?? []).reduce((s, a) => s + a.pair_count, 0))} />
                      </div>
                      {(selectedCourse.assignments ?? []).length > 0 && (
                        <div className="space-y-1.5">
                          <h3 className="text-[10px] font-bold uppercase tracking-[0.15em] text-moss dark:text-brass">Ödevler</h3>
                          {(selectedCourse.assignments ?? []).map(item => (
                            <button
                              key={item.id}
                              className="flex w-full items-center justify-between rounded border border-ink/10 bg-parchment/30 px-3 py-2.5 text-left transition hover:border-ink/25 hover:bg-paper dark:border-text-primary-dark/10 dark:bg-panel-dark/30 dark:hover:border-text-primary-dark/25 dark:hover:bg-surface-dark"
                              onClick={() => setSaId(item.id)}>
                              <div className="min-w-0">
                                <strong className="text-sm">{item.title}</strong>
                                <p className="mt-0.5 flex items-center gap-2 text-[11px] text-ink/50 dark:text-text-primary-dark/50">
                                  {item.submission_count} dosya · {item.pair_count} çift
                                  <StatusBadge status={item.status} />
                                </p>
                              </div>
                              <ChevronRight className="ml-2 h-4 w-4 shrink-0 text-ink/30 dark:text-text-primary-dark/30" />
                            </button>
                          ))}
                        </div>
                      )}
                    </div>
                  ) : (
                    <EmptyState text="Devam etmek için sol menüden bir ders seç." />
                  )
                ) : (
                  <div className="space-y-4">
                    {assignmentTab === 'prepare' && <>
                    <div className="grid gap-2 sm:grid-cols-4">
                      <Metric label="Durum" value={assignment.status} />
                      <Metric label="İlerleme" value={`${Math.round(assignment.progress * 100)}%`} />
                      <Metric
                        label="Dosya"
                        value={excludedSubmissionsCount > 0
                          ? `${includedSubmissionsCount} / ${assignment.submission_count}`
                          : String(assignment.submission_count)}
                        hint={excludedSubmissionsCount > 0 ? `${excludedSubmissionsCount} dışlandı` : undefined}
                      />
                      <Metric label="Çift" value={String(assignment.pair_count)} />
                    </div>
                    {(assignment.status === 'analyzing' || assignment.status === 'paused') && (
                      <div className="space-y-1">
                        <div className="h-1.5 w-full overflow-hidden rounded-full border border-ink/10 bg-parchment/60 dark:border-text-primary-dark/10 dark:bg-panel-dark/60">
                          <div className={`h-full rounded-full transition-all duration-700 ease-out ${assignment.status === 'paused' ? 'bg-brass dark:bg-brass/80' : 'bg-ember dark:bg-ember/80'}`} style={{ width: `${Math.round(assignment.progress * 100)}%` }} />
                        </div>
                        {assignment.status === 'paused' && (
                          <p className="text-[11px] text-brass dark:text-brass/80">⏸ Analiz durduruldu — %{Math.round(assignment.progress * 100)} tamamlandı</p>
                        )}
                      </div>
                    )}
                    <form className="flex flex-col gap-2 sm:flex-row" onSubmit={e => void uploadFiles(e)}>
                      <input className="flex-1 rounded border border-dashed border-ink/25 bg-paper px-3 py-2.5 text-sm outline-none transition focus:border-ink/50 dark:border-text-primary-dark/25 dark:bg-surface-dark dark:text-text-primary-dark dark:focus:border-text-primary-dark/50" type="file" accept=".docx,.pdf,.pptx,.md,.txt" multiple onChange={(e: ChangeEvent<HTMLInputElement>) => setFiles(e.target.files)} />
                      <button className="rounded bg-moss px-4 py-2.5 text-sm font-medium text-paper transition hover:opacity-80 disabled:opacity-40 dark:bg-moss/70 dark:text-text-primary-dark" disabled={busy || !files?.length}>
                        <FileUp className="mr-1.5 inline h-4 w-4" />Yükle
                      </button>
                    </form>
                    <div className="rounded border border-ink/10 bg-parchment/30 p-2 dark:border-text-primary-dark/10 dark:bg-panel-dark/30">
                      <p className="mb-2 text-[10px] font-bold uppercase tracking-[0.18em] text-moss dark:text-brass">Analiz modu</p>
                      <div className="grid gap-2 sm:grid-cols-3">
                        {/* Hibrit tile — includes AI toggle */}
                        <div
                          className={`rounded border px-3 py-2 text-left transition cursor-pointer ${analysisMode === 'hybrid' ? 'border-ember bg-ember/10 dark:border-ember/70 dark:bg-ember/15' : 'border-ink/10 bg-paper hover:border-ink/25 dark:border-text-primary-dark/10 dark:bg-surface-dark dark:hover:border-text-primary-dark/25'}`}
                          onClick={() => setAnalysisMode('hybrid')}
                        >
                          <strong className="block text-xs">Hibrit hızlı</strong>
                          <span className="mt-1 block text-[11px] text-ink/50 dark:text-text-primary-dark/50">
                            MinHash + TF-IDF + embedding + bölüm analizi.
                          </span>
                          {analysisMode === 'hybrid' && (
                            <label
                              className="mt-2 flex cursor-pointer items-center gap-1.5"
                              onClick={e => e.stopPropagation()}
                            >
                              <button
                                type="button"
                                role="switch"
                                aria-checked={!hybridSkipLLM}
                                onClick={e => { e.stopPropagation(); setHybridSkipLLM(v => !v); }}
                                className={`inline-flex h-4 w-7 shrink-0 items-center rounded-full px-0.5 transition-colors ${!hybridSkipLLM ? 'bg-moss dark:bg-moss/80' : 'bg-ink/20 dark:bg-text-primary-dark/20'}`}
                              >
                                <span className={`h-3 w-3 shrink-0 rounded-full bg-white shadow transition-transform ${!hybridSkipLLM ? 'translate-x-3' : 'translate-x-0'}`} />
                              </button>
                              <span className="text-[11px] text-ink/70 dark:text-text-primary-dark/70">
                                {hybridSkipLLM ? 'AI çağrıları kapalı' : 'AI çağrıları açık'}
                              </span>
                            </label>
                          )}
                        </div>

                        {([
                          ['full_ai', 'Tam AI', 'Her dosya çiftini doğrudan seçili LLM modeline gönderir; daha yavaş ve maliyetlidir.'],
                          ['both', 'İkisini karşılaştır', 'Hibrit ve Tam AI analiz oturumlarını ayrı kaydeder; sonuç farklarını karşılaştır.'],
                        ] as [AnalysisMode, string, string][]).map(([mode, label, desc]) => (
                          <button key={mode} type="button"
                            className={`rounded border px-3 py-2 text-left transition ${analysisMode === mode ? 'border-ember bg-ember/10 dark:border-ember/70 dark:bg-ember/15' : 'border-ink/10 bg-paper hover:border-ink/25 dark:border-text-primary-dark/10 dark:bg-surface-dark dark:hover:border-text-primary-dark/25'}`}
                            onClick={() => setAnalysisMode(mode)}>
                            <strong className="block text-xs">{label}</strong>
                            <span className="mt-1 block text-[11px] text-ink/50 dark:text-text-primary-dark/50">{desc}</span>
                          </button>
                        ))}
                      </div>
                    </div>
                    <div className="grid gap-2 sm:grid-cols-2">
                      {assignment.status === 'analyzing' ? (<>
                        <button className="rounded bg-ember/80 py-3 text-sm font-bold text-paper transition hover:opacity-80 disabled:opacity-40 dark:bg-ember/60 dark:text-text-primary-dark" disabled={busy} onClick={() => void pauseAnalysis()}>
                          <Pause className="mr-1.5 inline h-4 w-4" />Durdur
                        </button>
                        <button className="rounded border border-ink/20 py-3 text-sm font-bold text-ink/70 transition hover:bg-ink/5 disabled:opacity-40 dark:border-text-primary-dark/20 dark:text-text-primary-dark/70 dark:hover:bg-white/5" disabled={busy} onClick={() => void stopAnalysis()}>
                          <StopCircle className="mr-1.5 inline h-4 w-4" />Yarıda bırak
                        </button>
                      </>) : assignment.status === 'paused' ? (<>
                        <button className="rounded bg-moss py-3 text-sm font-bold text-paper transition hover:opacity-80 disabled:opacity-40 dark:bg-moss/70 dark:text-text-primary-dark" disabled={busy} onClick={() => void resumeAnalysis()}>
                          <Play className="mr-1.5 inline h-4 w-4" />Devam et
                        </button>
                        <button className="rounded border border-ink/20 py-3 text-sm font-bold text-ink/70 transition hover:bg-ink/5 disabled:opacity-40 dark:border-text-primary-dark/20 dark:text-text-primary-dark/70 dark:hover:bg-white/5" disabled={busy} onClick={() => void stopAnalysis()}>
                          <StopCircle className="mr-1.5 inline h-4 w-4" />Yarıda bırak
                        </button>
                      </>) : (
                        <button className="rounded bg-ember py-3 text-sm font-bold text-paper transition hover:opacity-80 disabled:opacity-40 dark:bg-ember/80 dark:text-text-primary-dark" disabled={busy || includedSubmissionsCount < 2} onClick={() => void analyze()}>
                          <Search className="mr-1.5 inline h-4 w-4" />{analysisButtonText(assignment.status, analysisMode)}
                        </button>
                      )}
                      {assignment.status !== 'analyzing' && assignment.status !== 'paused' && (
                        <button className="rounded border border-ember/30 py-3 text-sm font-bold text-ember transition hover:bg-ember/10 disabled:opacity-40 dark:border-ember/60 dark:hover:bg-ember/15" disabled={busy || (assignment.status === 'draft' && pairs.length === 0)} onClick={() => void resetAnalysis()}>
                          <RefreshCw className="mr-1.5 inline h-4 w-4" />Analizi sıfırla
                        </button>
                      )}
                    </div>
                    </>}
                    {assignmentTab === 'reports' && (
                      completedRuns.length > 0 ? (
                      <ReportCenter
                        assignmentId={assignment.id}
                        runs={completedRuns}
                        selectedRunId={selectedRunId}
                        onSelectRun={runId => void selectRun(runId)}
                      />
                      ) : <EmptyState text="Raporlar analiz tamamlandıktan sonra hazır olur." />
                    )}
                    {assignmentTab === 'files' && (
                      (assignment.submissions ?? []).length > 0 ? (
                    <div className="rounded border border-ink/10 bg-parchment/25 dark:border-text-primary-dark/10 dark:bg-panel-dark/25">
                      {(assignment.submissions ?? []).length > 0 && (
                        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-ink/10 px-2 py-2 dark:border-text-primary-dark/10">
                          {!submissionBulkMode ? (
                            <button
                              type="button"
                              className="rounded border border-ink/20 bg-paper px-3 py-1.5 text-[11px] font-semibold text-ink/90 transition hover:border-ink/40 hover:bg-ink/5 dark:border-text-primary-dark/20 dark:bg-surface-dark dark:text-text-primary-dark dark:hover:border-text-primary-dark/40 dark:hover:bg-text-primary-dark/10"
                              disabled={busy}
                              onClick={() => setSubmissionBulkMode(true)}
                            >
                              Toplu seçim
                            </button>
                          ) : (
                            <>
                              <div className="flex min-w-0 flex-wrap items-center gap-2">
                                <label className="flex cursor-pointer items-center gap-2 px-1">
                                  <input
                                    ref={selectAllRef}
                                    type="checkbox"
                                    checked={
                                      submissionsList.length > 0 &&
                                      selectedSubmissionIds.size === submissionsList.length
                                    }
                                    onChange={() => toggleSelectAllSubmissions()}
                                    className="rounded border-ink/30 text-moss focus:ring-moss dark:border-text-primary-dark/30"
                                  />
                                  <span className="text-[11px] font-medium text-ink/70 dark:text-text-primary-dark/70">
                                    Tümünü seç
                                  </span>
                                </label>
                                {selectedSubmissionIds.size > 0 && (
                                  <button
                                    type="button"
                                    className="rounded bg-ember px-3 py-1.5 text-[11px] font-bold text-paper transition hover:opacity-90 disabled:opacity-40 dark:bg-ember/85 dark:text-text-primary-dark"
                                    disabled={busy}
                                    onClick={() => void deleteSelectedSubmissions()}
                                  >
                                    Seçilenleri sil ({selectedSubmissionIds.size})
                                  </button>
                                )}
                              </div>
                              <button
                                type="button"
                                className="shrink-0 rounded px-2.5 py-1.5 text-[11px] font-medium text-ink/60 transition hover:bg-ink/10 hover:text-ink dark:text-text-primary-dark/60 dark:hover:bg-text-primary-dark/10 dark:hover:text-text-primary-dark"
                                onClick={exitSubmissionBulkMode}
                              >
                                İptal
                              </button>
                            </>
                          )}
                        </div>
                      )}
                      <div className="grid gap-2 p-2 sm:grid-cols-2">
                        {(assignment.submissions ?? []).slice(0, 8).map(sub => (
                          <div
                            key={sub.id}
                            className={`group flex items-stretch rounded border bg-paper text-sm transition dark:bg-surface-dark ${
                              sub.included_in_analysis
                                ? 'border-ink/10 hover:border-ink/25 dark:border-text-primary-dark/10 dark:hover:border-text-primary-dark/25'
                                : 'border-dashed border-ink/15 opacity-60 dark:border-text-primary-dark/15'
                            } ${submissionBulkMode ? 'gap-1' : ''}`}
                          >
                            {submissionBulkMode && (
                              <label
                                className="flex shrink-0 cursor-pointer items-center px-2 py-2"
                                onClick={e => e.stopPropagation()}
                              >
                                <input
                                  type="checkbox"
                                  checked={selectedSubmissionIds.has(sub.id)}
                                  onChange={() => toggleSubmissionSelected(sub.id)}
                                  className="rounded border-ink/30 text-moss focus:ring-moss dark:border-text-primary-dark/30"
                                />
                              </label>
                            )}
                            <button
                              type="button"
                              className="min-w-0 flex-1 px-1 py-2 text-left outline-none transition hover:bg-ink/[0.03] dark:hover:bg-text-primary-dark/[0.06]"
                              onClick={() => void openSubmissionPreview(sub.id)}
                            >
                              <strong className="block text-xs sm:text-sm">{sub.student_name}</strong>
                              <span className="mt-0.5 flex items-center gap-1 truncate text-[11px] text-ink/50 dark:text-text-primary-dark/50">
                                <Eye className="h-3 w-3 shrink-0 opacity-60" />
                                {sub.filename}
                              </span>
                              {!sub.included_in_analysis && (
                                <span className="mt-1 inline-block rounded bg-ink/10 px-1.5 py-[1px] text-[10px] font-medium text-ink/60 dark:bg-text-primary-dark/15 dark:text-text-primary-dark/60">
                                  Analiz dışı
                                </span>
                              )}
                              {sub.topic_cluster !== null && (
                                <span className="mt-1 block truncate text-[10px] text-moss dark:text-brass">
                                  Konu {sub.topic_cluster + 1}
                                  {sub.topic_keywords.length
                                    ? `: ${sub.topic_keywords.slice(0, 4).join(', ')}`
                                    : ''}
                                </span>
                              )}
                            </button>
                            <button
                              type="button"
                              className={`shrink-0 rounded px-2 py-2 transition disabled:opacity-50 ${
                                sub.included_in_analysis
                                  ? 'text-moss hover:bg-moss/10 dark:text-brass dark:hover:bg-brass/10'
                                  : 'text-ink/35 hover:bg-ink/10 hover:text-ink dark:text-text-primary-dark/35 dark:hover:bg-text-primary-dark/10 dark:hover:text-text-primary-dark'
                              }`}
                              title={sub.included_in_analysis ? 'Analizden çıkar' : 'Analize dahil et'}
                              disabled={busy}
                              onClick={e => {
                                e.stopPropagation();
                                void toggleSubmissionInclusion(sub.id, !sub.included_in_analysis);
                              }}
                            >
                              {sub.included_in_analysis ? (
                                <CheckCircle2 className="h-3.5 w-3.5" />
                              ) : (
                                <Circle className="h-3.5 w-3.5" />
                              )}
                            </button>
                            <button
                              type="button"
                              className="shrink-0 rounded px-2 py-2 text-ink/35 transition hover:bg-ember/10 hover:text-ember dark:text-text-primary-dark/35 dark:hover:text-ember"
                              title="Dosyayı sil"
                              onClick={e => {
                                e.stopPropagation();
                                void deleteSubmission(sub.id);
                              }}
                            >
                              <Trash2 className="h-3.5 w-3.5" />
                            </button>
                          </div>
                        ))}
                      </div>
                      {(assignment.submissions ?? []).length > 8 && (
                        <button
                          type="button"
                          className="w-full border-t border-ink/10 py-2 text-center text-[11px] text-ink/50 transition hover:text-ink dark:border-text-primary-dark/10 dark:text-text-primary-dark/50 dark:hover:text-text-primary-dark"
                          onClick={() => setSubmissionsPopupOpen(true)}
                        >
                          <ChevronDown className="mr-1 inline h-3 w-3" />{(assignment.submissions ?? []).length - 8} dosya daha göster
                        </button>
                      )}
                    </div>
                      ) : <EmptyState text="Bu ödeve henüz dosya yüklenmedi." />
                    )}
                  </div>
                )}
              </Panel>}

              {/* Pairs — run accordion */}
              {(!assignment || assignmentTab === 'review') && <Panel title="Şüpheli çiftler">
                {!assignment && selectedCourse ? (
                  <CourseSuspicionOverview course={selectedCourse} onOpenAssignment={setSaId} />
                ) : runs.length === 0 && pairs.length === 0 ? (
                  <EmptyState text="Analiz tamamlanınca her oturum kendi bölümünde listelenir." />
                ) : (
                  <div className="space-y-3">
                    {pairStats && pairs.length > 0 && (
                      <ReviewTriageSummary
                        stats={pairStats}
                        activeFilter={pairFilter}
                        onFilterChange={setPairFilter}
                      />
                    )}
                    {runs.map(run => (
                      <RunAccordionItem
                        key={run.id}
                        run={run}
                        isExpanded={selectedRunId === run.id}
                        pairs={selectedRunId === run.id ? pairs : []}
                        pairFilter={selectedRunId === run.id ? pairFilter : 'all'}
                        pairStats={selectedRunId === run.id ? pairStats : null}
                        visiblePairs={selectedRunId === run.id ? visiblePairs : []}
                        onToggle={() => void selectRun(run.id)}
                        onFilterChange={setPairFilter}
                        onOpenPair={pid => void openPair(pid)}
                        onUpdatePair={(pid, patch) => void updatePair(pid, patch)}
                      />
                    ))}

                    {/* Run comparison (only when hibrit + full_ai both exist) */}
                    {runComparison?.left_run && runComparison.right_run && (
                      <RunComparisonSummary
                        comparison={runComparison}
                        onOpenPair={pid => void openPair(pid)}
                      />
                    )}
                  </div>
                )}
              </Panel>}
            </section>
          </div>
        </section>
      </div>

      {/* TOAST */}
      {(message || error) && (
        <div className={`pointer-events-none fixed bottom-5 right-5 z-50 max-w-xs animate-slide-up rounded border px-4 py-3 text-sm shadow-lg backdrop-blur-sm ${error ? 'border-ember bg-ember/10 text-ember dark:border-ember/60 dark:bg-ember/15' : 'border-moss/30 bg-moss/10 text-ink dark:border-moss/40 dark:bg-moss/10 dark:text-text-primary-dark'}`}>
          <div className="pointer-events-auto flex items-center gap-2">
            {error ? <AlertTriangle className="h-4 w-4 shrink-0" /> : <CheckCircle2 className="h-4 w-4 shrink-0" />}
            <span>{error || message}</span>
          </div>
        </div>
      )}

      {/* SUBMISSION PREVIEW MODAL */}
      {submissionPreviewOpen && (
        <SubmissionPreviewModal
          detail={submissionPreview}
          loading={submissionPreviewLoading}
          onClose={() => {
            setSubmissionPreviewOpen(false);
            setSubmissionPreview(null);
          }}
        />
      )}

      {/* COMPARISON MODAL */}
      {expandComparison && selectedPair && (
        <ComparisonModal
          pair={selectedPair}
          onClose={() => setExpandComparison(false)}
          onMarkReviewed={() => void updatePair(selectedPair.id, { reviewed: true })}
        />
      )}

      {/* SETTINGS MODAL */}
      {settingsShow && <SettingsModal onClose={() => setSettingsShow(false)} dark={dark} />}

      {/* SUBMISSIONS LIST POPUP */}
      {submissionsPopupOpen && assignment && (
        <SubmissionsListModal
          submissions={assignment.submissions ?? []}
          bulkMode={submissionBulkMode}
          selectedIds={selectedSubmissionIds}
          busy={busy}
          onToggleSelect={toggleSubmissionSelected}
          onOpenPreview={sid => void openSubmissionPreview(sid)}
          onDelete={sid => void deleteSubmission(sid)}
          onToggleInclusion={(sid, included) => void toggleSubmissionInclusion(sid, included)}
          onClose={() => setSubmissionsPopupOpen(false)}
        />
      )}
    </main>
  );
}

function CourseSuspicionOverview({
  course,
  onOpenAssignment,
}: {
  course: Course;
  onOpenAssignment: (assignmentId: string) => void;
}) {
  const assignments = course.assignments ?? [];
  const totalPairs = assignments.reduce((sum, item) => sum + item.pair_count, 0);
  const completed = assignments.filter(item => item.status === 'completed').length;
  const withPairs = [...assignments]
    .filter(item => item.pair_count > 0 || item.status === 'completed')
    .sort((left, right) => right.pair_count - left.pair_count || right.submission_count - left.submission_count);

  if (assignments.length === 0) {
    return <EmptyState text="Bu derste henüz ödev yok." />;
  }

  return (
    <div className="space-y-3">
      <div className="grid gap-2 sm:grid-cols-3">
        <Metric label="Analizli ödev" value={`${completed}/${assignments.length}`} />
        <Metric label="Toplam çift" value={String(totalPairs)} />
        <Metric label="Dosya" value={String(assignments.reduce((sum, item) => sum + item.submission_count, 0))} />
      </div>

      {withPairs.length === 0 ? (
        <EmptyState text="Bu derste kayıtlı analiz sonucu yok." />
      ) : (
        <div className="space-y-1.5">
          {withPairs.slice(0, 6).map(item => (
            <button
              key={item.id}
              type="button"
              className="flex w-full items-center justify-between gap-3 rounded border border-ink/10 bg-parchment/30 px-3 py-2.5 text-left transition hover:border-ink/25 hover:bg-paper dark:border-text-primary-dark/10 dark:bg-panel-dark/30 dark:hover:border-text-primary-dark/25 dark:hover:bg-surface-dark"
              onClick={() => onOpenAssignment(item.id)}
            >
              <div className="min-w-0">
                <strong className="block truncate text-sm">{item.title}</strong>
                <p className="mt-0.5 flex flex-wrap items-center gap-2 text-[11px] text-ink/50 dark:text-text-primary-dark/50">
                  <span>{item.submission_count} dosya</span>
                  <span>{item.pair_count} çift</span>
                  <StatusBadge status={item.status} />
                </p>
              </div>
              <ChevronRight className="h-4 w-4 shrink-0 text-ink/30 dark:text-text-primary-dark/30" />
            </button>
          ))}
        </div>
      )}
    </div>
  );
}

function ReviewTriageSummary({
  stats,
  activeFilter,
  onFilterChange,
}: {
  stats: Record<PairFilter, number>;
  activeFilter: PairFilter;
  onFilterChange: (filter: PairFilter) => void;
}) {
  const reviewed = Math.max(0, stats.all - stats.unreviewed);
  const reviewedPct = stats.all ? Math.round((reviewed / stats.all) * 100) : 0;
  const primaryFilters: { key: PairFilter; label: string; desc: string; tone: 'ember' | 'brass' | 'moss' | 'ink' }[] = [
    { key: 'definite_copy', label: 'Yüksek olasılık', desc: 'Önce bunlara bakın', tone: 'ember' },
    { key: 'copy_candidate', label: 'Kopya adayı', desc: 'İnceleme gerektirir', tone: 'brass' },
    { key: 'unreviewed', label: 'İncelenmemiş', desc: 'Kuyrukta bekliyor', tone: 'ink' },
    { key: 'flagged', label: 'İşaretli', desc: 'Elle seçilenler', tone: 'moss' },
  ];

  return (
    <section className="rounded-lg border border-ink/10 bg-parchment/35 p-3 dark:border-text-primary-dark/10 dark:bg-panel-dark/35" aria-label="İnceleme özeti">
      <div className="flex flex-col gap-3 lg:flex-row lg:items-end lg:justify-between">
        <div className="min-w-0">
          <p className="text-[10px] font-bold uppercase tracking-[0.16em] text-moss dark:text-brass">İnceleme kuyruğu</p>
          <h3 className="mt-1 text-base font-bold tracking-[-0.03em]">Önceliği yüksek çiftlerden başlayın</h3>
          <p className="mt-1 text-xs text-ink/55 dark:text-text-primary-dark/55">
            {stats.all} çiftin {reviewed} tanesi incelendi. Kalanları risk ve kanıt gücüne göre filtreleyin.
          </p>
        </div>
        <div className="min-w-[11rem] rounded border border-ink/10 bg-paper/70 p-2.5 dark:border-text-primary-dark/10 dark:bg-surface-dark/60">
          <div className="flex items-center justify-between text-[10px] font-bold uppercase tracking-[0.12em] text-ink/45 dark:text-text-primary-dark/45">
            <span>İlerleme</span>
            <span>%{reviewedPct}</span>
          </div>
          <div className="mt-2 h-1.5 overflow-hidden rounded-full bg-ink/10 dark:bg-text-primary-dark/10">
            <div className="h-full rounded-full bg-moss transition-all dark:bg-moss/80" style={{ width: `${reviewedPct}%` }} />
          </div>
        </div>
      </div>
      <div className="mt-3 grid gap-2 sm:grid-cols-2 xl:grid-cols-4">
        {primaryFilters.map(item => {
          const active = activeFilter === item.key;
          const toneClass = item.tone === 'ember'
            ? 'text-ember'
            : item.tone === 'brass'
              ? 'text-brass'
              : item.tone === 'moss'
                ? 'text-moss dark:text-brass'
                : 'text-ink/70 dark:text-text-primary-dark/70';
          return (
            <button
              key={item.key}
              type="button"
              className={`rounded border px-3 py-2.5 text-left transition ${active ? 'border-ink bg-paper dark:border-text-primary-dark dark:bg-surface-dark' : 'border-ink/10 bg-paper/45 hover:border-ink/25 hover:bg-paper dark:border-text-primary-dark/10 dark:bg-surface-dark/35 dark:hover:border-text-primary-dark/25 dark:hover:bg-surface-dark'}`}
              onClick={() => onFilterChange(item.key)}
            >
              <span className={`block text-lg font-bold tabular-nums ${toneClass}`}>{stats[item.key]}</span>
              <span className="mt-0.5 block text-xs font-bold">{item.label}</span>
              <span className="mt-0.5 block text-[10px] text-ink/45 dark:text-text-primary-dark/45">{item.desc}</span>
            </button>
          );
        })}
      </div>
    </section>
  );
}

function ReportCenter({
  assignmentId,
  runs,
  selectedRunId,
  onSelectRun,
}: {
  assignmentId: string;
  runs: AnalysisRun[];
  selectedRunId: string;
  onSelectRun: (runId: string) => void;
}) {
  const effectiveRunId = selectedRunId || runs[0]?.id || '';
  const selectedRun = runs.find(run => run.id === effectiveRunId) ?? runs[0] ?? null;
  const runQuery = effectiveRunId ? `?run_id=${effectiveRunId}` : '';
  const assignmentBase = `/api/assignments/${assignmentId}`;
  const visualBase = `${assignmentBase}/visuals`;
  return (
    <section className="rounded-lg border border-ink/10 bg-parchment/25 p-3 dark:border-text-primary-dark/10 dark:bg-panel-dark/25">
      <div className="mb-3 flex flex-wrap items-end justify-between gap-2">
        <div>
          <h3 className="text-xs font-bold tracking-[-0.01em]">Rapor merkezi</h3>
          <p className="mt-0.5 text-[11px] text-ink/50 dark:text-text-primary-dark/50">Dışa aktar, paylaş veya görsel çıktıları incele.</p>
        </div>
        <div className="flex min-w-[220px] items-center gap-2">
          {selectedRun && <StatusBadge status={selectedRun.status} />}
          <label className="sr-only" htmlFor="report-run-select">Rapor oturumu</label>
          <select
            id="report-run-select"
            className="min-h-9 w-full rounded border border-ink/15 bg-paper px-2.5 py-2 text-xs font-medium text-ink outline-none transition focus:border-ink/45 dark:border-text-primary-dark/15 dark:bg-surface-dark dark:text-text-primary-dark dark:focus:border-text-primary-dark/45"
            value={effectiveRunId}
            onChange={event => onSelectRun(event.target.value)}
          >
            {runs.map(run => (
              <option key={run.id} value={run.id}>
                {runOptionLabel(run)}
              </option>
            ))}
          </select>
        </div>
      </div>

      <div className="grid gap-2 sm:grid-cols-2">
        <ReportAction href={`${assignmentBase}/report.html${runQuery}`} label="HTML rapor" desc="Genel inceleme sayfası" external />
        <ReportAction href={`${assignmentBase}/report.csv${runQuery}`} label="Çift skorları CSV" desc="Tüm çift skorları" />
        <ReportAction href={`${assignmentBase}/high-risk-pairs.csv${runQuery}`} label="Yüksek risk CSV" desc="Yüksek riskli çiftler" />
        <ReportAction href={`${assignmentBase}/per-document-summary.csv${runQuery}`} label="Belge özeti CSV" desc="Konu ve komşular" />
      </div>

      <div className="mt-3 overflow-hidden rounded border border-ink/10 bg-paper/55 dark:border-text-primary-dark/10 dark:bg-surface-dark/45">
        <VisualExportRow title="Semantik ısı haritası" desc="Benzerlik matrisi" table={`${visualBase}/semantic-heatmap.table.html${runQuery}`} svg={`${visualBase}/semantic-heatmap.svg${runQuery}`} png={`${visualBase}/semantic-heatmap.png${runQuery}`} />
        <VisualExportRow title="Konu dağılımı" desc="Cluster başına belge" table={`${visualBase}/topic-distribution.table.html${runQuery}`} svg={`${visualBase}/topic-distribution.svg${runQuery}`} png={`${visualBase}/topic-distribution.png${runQuery}`} />
        <VisualExportRow title="Küme grafiği" desc="PCA yerleşimi" table={`${visualBase}/cluster-plot.table.html${runQuery}`} svg={`${visualBase}/cluster-plot.svg${runQuery}`} png={`${visualBase}/cluster-plot.png${runQuery}`} />
        <VisualExportRow title="Dendrogram" desc="Hiyerarşik ağaç" table={`${visualBase}/dendrogram.table.html${runQuery}`} svg={`${visualBase}/dendrogram.svg${runQuery}`} png={`${visualBase}/dendrogram.png${runQuery}`} />
      </div>
    </section>
  );
}

function ReportAction({ href, label, desc, external = false }: { href: string; label: string; desc: string; external?: boolean }) {
  return (
    <a
      className="group rounded border border-ink/12 bg-paper px-3 py-2.5 text-left transition hover:border-ink/30 hover:bg-paper/80 dark:border-text-primary-dark/12 dark:bg-surface-dark dark:hover:border-text-primary-dark/30"
      href={href}
      target={external ? '_blank' : undefined}
      rel={external ? 'noreferrer' : undefined}
    >
      <span className="block text-xs font-bold group-hover:text-ember">{label}</span>
      <span className="mt-0.5 block text-[10px] text-ink/45 dark:text-text-primary-dark/45">{desc}</span>
    </a>
  );
}

function VisualExportRow({ title, desc, table, svg, png }: { title: string; desc: string; table: string; svg: string; png: string }) {
  return (
    <div className="flex flex-col gap-2 border-b border-ink/10 px-3 py-2.5 last:border-0 dark:border-text-primary-dark/10 sm:flex-row sm:items-center sm:justify-between">
      <div className="min-w-0">
        <p className="text-xs font-bold">{title}</p>
        <p className="mt-0.5 text-[10px] text-ink/45 dark:text-text-primary-dark/45">{desc}</p>
      </div>
      <div className="grid w-full grid-cols-3 overflow-hidden rounded border border-ink/15 sm:w-52 dark:border-text-primary-dark/15">
        <a className="px-3 py-1.5 text-center text-[11px] font-bold transition hover:bg-ink hover:text-paper dark:hover:bg-text-primary-dark dark:hover:text-surface-dark" href={table} target="_blank" rel="noreferrer">TABLO</a>
        <a className="border-l border-ink/15 px-3 py-1.5 text-center text-[11px] font-bold transition hover:bg-ink hover:text-paper dark:border-text-primary-dark/15 dark:hover:bg-text-primary-dark dark:hover:text-surface-dark" href={svg} target="_blank" rel="noreferrer">SVG</a>
        <a className="border-l border-ink/15 px-3 py-1.5 text-center text-[11px] font-bold transition hover:bg-ink hover:text-paper dark:border-text-primary-dark/15 dark:hover:bg-text-primary-dark dark:hover:text-surface-dark" href={png} target="_blank" rel="noreferrer">PNG</a>
      </div>
    </div>
  );
}

/* ================================================================== */
/*  RunAccordionItem                                                   */
/* ================================================================== */

const PAIRS_INITIAL_COUNT = 15;

function RunAccordionItem({
  run, isExpanded, pairs, pairFilter, pairStats, visiblePairs,
  onToggle, onFilterChange, onOpenPair, onUpdatePair,
}: {
  run: AnalysisRun;
  isExpanded: boolean;
  pairs: Pair[];
  pairFilter: PairFilter;
  pairStats: Record<PairFilter, number> | null;
  visiblePairs: Pair[];
  onToggle: () => void;
  onFilterChange: (f: PairFilter) => void;
  onOpenPair: (pid: string) => void;
  onUpdatePair: (pid: string, patch: Partial<Pair>) => void;
}) {
  const [pairsExpanded, setPairsExpanded] = useState(false);
  const displayedPairs = pairsExpanded ? visiblePairs : visiblePairs.slice(0, PAIRS_INITIAL_COUNT);
  const hiddenPairCount = visiblePairs.length - PAIRS_INITIAL_COUNT;
  return (
    <div className={`overflow-hidden rounded-lg border transition ${isExpanded ? 'border-ember/40 dark:border-ember/30' : 'border-ink/10 dark:border-text-primary-dark/10'}`}>
      {/* Header */}
      <button
        className={`flex w-full items-center justify-between gap-3 px-3 py-2.5 text-left transition ${isExpanded ? 'bg-ember/8 dark:bg-ember/12' : 'bg-parchment/30 hover:bg-parchment/60 dark:bg-panel-dark/30 dark:hover:bg-panel-dark/50'}`}
        onClick={onToggle}
      >
        <div className="flex min-w-0 flex-1 items-center gap-2">
          {isExpanded
            ? <ChevronDown className="h-3.5 w-3.5 shrink-0 text-ember dark:text-ember/80" />
            : <ChevronRight className="h-3.5 w-3.5 shrink-0 text-ink/40 dark:text-text-primary-dark/40" />}
          <span className="font-medium text-xs">{analysisModeLabel(run.mode)}</span>
          <StatusBadge status={run.status} />
          {run.error_message && (
            <span className="truncate text-[11px] text-ember">{run.error_message}</span>
          )}
        </div>
        <div className="flex shrink-0 items-center gap-2 text-[11px] text-ink/50 dark:text-text-primary-dark/50">
          <span className="hidden rounded bg-ink/5 px-1.5 py-0.5 text-ink/55 sm:inline dark:bg-text-primary-dark/10 dark:text-text-primary-dark/55">
            {analysisRunAiLabel(run)}
          </span>
          <span className="hidden sm:inline">{run.model ?? 'model yok'}</span>
          <span className="tabular-nums">{run.pair_count} çift</span>
          <span className="hidden sm:inline">{formatDateTime(run.created_at)}</span>
        </div>
      </button>

      {/* Body */}
      {isExpanded && (
        <div className="border-t border-ember/20 p-3 dark:border-ember/15">
          {pairs.length === 0 ? (
            <div className="py-3 text-center text-xs text-ink/40 dark:text-text-primary-dark/40">
              {run.status === 'running' ? 'Analiz devam ediyor…' : 'Bu run için kayıtlı çift yok.'}
            </div>
          ) : (
            <div className="space-y-2">
              {/* Filter tabs */}
              {pairStats && (
                <div className="space-y-2 rounded border border-ink/10 bg-parchment/30 p-2 dark:border-text-primary-dark/10 dark:bg-panel-dark/30">
                  <div className="flex flex-wrap items-center gap-1.5">
                    {PAIR_FILTERS.map(f => (
                      <button key={f.key}
                        className={`rounded px-2 py-1 text-[11px] font-medium transition ${pairFilter === f.key ? 'bg-ink text-paper dark:bg-text-primary-dark dark:text-surface-dark' : 'bg-paper text-ink/60 hover:bg-ink/5 dark:bg-surface-dark dark:text-text-primary-dark/60 dark:hover:bg-text-primary-dark/10'}`}
                        onClick={() => onFilterChange(f.key)}>
                        {f.label} <span className="ml-1 tabular-nums opacity-70">{pairStats[f.key]}</span>
                      </button>
                    ))}
                  </div>
                  <div className="space-y-1 text-[11px] text-ink/45 dark:text-text-primary-dark/45">
                    <p><strong>Yüksek olasılık:</strong> Kelime kopyası veya çok güçlü skor; nihai karar için inceleme gerekir.</p>
                    <p><strong>Kopya adayı:</strong> İşaretli, MinHash ≥ %30, embedding ≥ %70 veya AI kopya/paraphrase.</p>
                  </div>
                </div>
              )}

              {/* Pair list */}
              {visiblePairs.length === 0 ? (
                <div className="py-3 text-center text-xs text-ink/40 dark:text-text-primary-dark/40">Bu filtrede gösterilecek çift yok.</div>
              ) : (
                <div className="space-y-1.5">
                  {displayedPairs.map(pair => (
                    <PairCard key={pair.id} pair={pair} onOpen={onOpenPair} onUpdate={onUpdatePair} />
                  ))}
                  {hiddenPairCount > 0 && !pairsExpanded && (
                    <button
                      type="button"
                      className="w-full rounded border border-ink/10 py-2 text-center text-[11px] text-ink/50 transition hover:border-ink/25 hover:text-ink dark:border-text-primary-dark/10 dark:text-text-primary-dark/50 dark:hover:text-text-primary-dark"
                      onClick={() => setPairsExpanded(true)}
                    >
                      <ChevronDown className="mr-1 inline h-3 w-3" />{hiddenPairCount} çift daha göster
                    </button>
                  )}
                  {pairsExpanded && visiblePairs.length > PAIRS_INITIAL_COUNT && (
                    <button
                      type="button"
                      className="w-full rounded border border-ink/10 py-2 text-center text-[11px] text-ink/50 transition hover:border-ink/25 hover:text-ink dark:border-text-primary-dark/10 dark:text-text-primary-dark/50 dark:hover:text-text-primary-dark"
                      onClick={() => setPairsExpanded(false)}
                    >
                      <ChevronDown className="mr-1 inline h-3 w-3 rotate-180" />Daralt
                    </button>
                  )}
                </div>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  );
}

/* ================================================================== */
/*  PairCard                                                           */
/* ================================================================== */

function PairCard({ pair, onOpen, onUpdate }: {
  pair: Pair;
  onOpen: (pid: string) => void;
  onUpdate: (pid: string, patch: Partial<Pair>) => void;
}) {
  const summary = summarizeSpans(pair.matched_spans);
  return (
    <div className="flex flex-col gap-2 rounded border border-ink/10 bg-paper p-3 transition sm:flex-row sm:items-center sm:justify-between dark:border-text-primary-dark/10 dark:bg-surface-dark">
      <div className="min-w-0">
        <strong className="text-xs sm:text-sm">{pair.submission_a_name} ↔ {pair.submission_b_name}</strong>
        <p className="mt-0.5 flex flex-wrap gap-x-2 text-[11px] text-ink/50 dark:text-text-primary-dark/50">
          <RiskBadge band={pair.risk_band} score={pair.hybrid_score} />
          <span>MH: {formatScore(pair.minhash_score)}</span>
          {pair.document_semantic_score !== null && <span>Doc: {formatScore(pair.document_semantic_score)}</span>}
          {pair.embedding_score !== null && <span>Emb: {formatScore(pair.embedding_score)}</span>}
          {pair.tfidf_score !== null && pair.tfidf_score >= 0.4 && <span>TF-IDF: {formatScore(pair.tfidf_score)}</span>}
          {pair.chunk_overlap_score !== null && pair.chunk_overlap_score > 0 && <span>Blok: {formatScore(pair.chunk_overlap_score)}</span>}
          {pair.max_section_ngram !== null && pair.max_section_ngram >= 0.2 && (
            <span title={pair.max_section_label ?? ''}>
              Bölüm: {formatScore(pair.max_section_ngram)}{pair.max_section_label ? ` (${sectionLabel(pair.max_section_label)})` : ''}
            </span>
          )}
          {pair.llm_category && (
            <span className="rounded bg-brass/15 px-1 text-brass dark:bg-brass/20">{llmCategoryLabel(pair.llm_category)}</span>
          )}
          <span>{summary.exact} birebir</span>
          {summary.semantic > 0 && <span>{summary.semantic} anlamsal</span>}
          {pair.reviewed && <span className="text-moss dark:text-brass">✓</span>}
        </p>
      </div>
      <div className="flex shrink-0 gap-1.5">
        <button className="rounded border border-ink/20 px-3 py-1.5 text-xs transition hover:bg-ink/5 dark:border-text-primary-dark/20 dark:hover:bg-text-primary-dark/10" onClick={() => onOpen(pair.id)}>
          İncele
        </button>
        <button
          className={`rounded px-3 py-1.5 text-xs font-medium transition ${pair.flagged ? 'bg-ember text-paper dark:bg-ember/80 dark:text-text-primary-dark' : 'bg-ink text-paper dark:bg-text-primary-dark dark:text-surface-dark'}`}
          onClick={() => onUpdate(pair.id, { flagged: !pair.flagged })}>
          <Flag className="mr-1 inline h-3 w-3" />{pair.flagged ? 'İşaretli' : 'İşaretle'}
        </button>
      </div>
    </div>
  );
}

/* ================================================================== */
/*  RunComparisonSummary                                               */
/* ================================================================== */

function RunComparisonSummary({ comparison, onOpenPair }: {
  comparison: RunComparison;
  onOpenPair: (pid: string) => void;
}) {
  const [open, setOpen] = useState(false);
  const disagreements = comparison.rows.filter(r => r.verdict === 'left_only' || r.verdict === 'right_only');
  const diffCount = (comparison.summary.left_only ?? 0) + (comparison.summary.right_only ?? 0);

  return (
    <div className="overflow-hidden rounded-lg border border-brass/30 dark:border-brass/20">
      <button
        className="flex w-full items-center justify-between gap-3 bg-brass/8 px-3 py-2.5 text-left transition hover:bg-brass/12 dark:bg-brass/10 dark:hover:bg-brass/15"
        onClick={() => setOpen(v => !v)}>
        <div className="flex items-center gap-2">
          {open ? <ChevronDown className="h-3.5 w-3.5 text-brass" /> : <ChevronRight className="h-3.5 w-3.5 text-brass" />}
          <span className="text-xs font-medium text-brass">Run karşılaştırması (Hibrit vs Tam AI)</span>
        </div>
        {diffCount > 0 && (
          <span className="rounded bg-brass/20 px-2 py-0.5 text-[11px] text-brass">Fark: {diffCount}</span>
        )}
      </button>
      {open && (
        <div className="border-t border-brass/20 p-3">
          <p className="mb-2 text-[11px] text-ink/55 dark:text-text-primary-dark/55">
            İkisi şüpheli: {comparison.summary.both_suspicious ?? 0} ·
            Sadece hibrit: {comparison.summary.left_only ?? 0} ·
            Sadece Tam AI: {comparison.summary.right_only ?? 0}
          </p>
          {disagreements.length > 0 && (
            <div className="space-y-1">
              {disagreements.slice(0, 8).map((row, i) => {
                const target = row.verdict === 'left_only' ? row.left : row.right;
                return (
                  <div key={i} className="flex flex-wrap items-center justify-between gap-2 rounded bg-parchment/40 px-2 py-1.5 text-[11px] dark:bg-panel-dark/40">
                    <span>{row.submission_a_name} ↔ {row.submission_b_name}</span>
                    <button
                      className="rounded border border-ink/15 px-2 py-1 hover:bg-ink/5 dark:border-text-primary-dark/15 dark:hover:bg-text-primary-dark/10"
                      disabled={!target?.pair_id}
                      onClick={() => target?.pair_id && onOpenPair(target.pair_id)}>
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

/* ================================================================== */
/*  CompareContent (reusable in panel & modal)                        */
/* ================================================================== */

function CompareContent({ pair, onMarkReviewed, onExpand, compact = false }: {
  pair: PairDetail;
  onMarkReviewed: () => void;
  onExpand?: () => void;
  compact?: boolean;
}) {
  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="min-w-0">
          <strong className="text-sm">{pair.submission_a_name} ↔ {pair.submission_b_name}</strong>
          <div className="mt-1 flex flex-wrap gap-x-3 gap-y-1 text-xs text-ink/50 dark:text-text-primary-dark/50">
            <RiskBadge band={pair.risk_band} score={pair.hybrid_score} />
            <span>MinHash: {formatScore(pair.minhash_score)}</span>
            {pair.document_semantic_score !== null && <span>Doküman: {formatScore(pair.document_semantic_score)}</span>}
            {pair.embedding_score !== null && <span>Embedding: {formatScore(pair.embedding_score)}</span>}
            {pair.tfidf_score !== null && pair.tfidf_score >= 0.3 && <span>TF-IDF: {formatScore(pair.tfidf_score)}</span>}
            {pair.chunk_overlap_score !== null && pair.chunk_overlap_score > 0 && <span>Blok örtüşme: {formatScore(pair.chunk_overlap_score)}</span>}
            {pair.max_section_ngram !== null && pair.max_section_ngram >= 0.15 && (
              <span>Bölüm n-gram: {formatScore(pair.max_section_ngram)}{pair.max_section_label ? ` (${sectionLabel(pair.max_section_label)})` : ''}</span>
            )}
          </div>
          {pair.llm_category && (
            <div className="mt-2 rounded border border-brass/30 bg-brass/5 px-3 py-2 text-xs dark:border-brass/20 dark:bg-brass/10">
              <strong>AI:</strong> {llmCategoryLabel(pair.llm_category)}
              {pair.llm_confidence !== null && <span className="ml-1">(%{Math.round(pair.llm_confidence * 100)})</span>}
              {pair.llm_explanation && <p className="mt-1 text-ink/60 dark:text-text-primary-dark/50">{pair.llm_explanation}</p>}
            </div>
          )}
          <HighlightLegend pair={pair} />
        </div>
        <div className="flex shrink-0 items-center gap-1.5">
          <button className="rounded border border-ink/20 px-2.5 py-1.5 text-xs transition hover:bg-ink/5 dark:border-text-primary-dark/20 dark:hover:bg-text-primary-dark/10" onClick={onMarkReviewed}>
            İncelendi
          </button>
          {onExpand && (
            <button
              className="rounded border border-ink/20 p-1.5 transition hover:bg-ink/5 dark:border-text-primary-dark/20 dark:hover:bg-text-primary-dark/10"
              onClick={onExpand}
              title="Büyüt">
              <Maximize2 className="h-3.5 w-3.5" />
            </button>
          )}
        </div>
      </div>
      <div className={`grid gap-3 ${compact ? '' : 'lg:grid-cols-2'}`}>
        <TextBox title={pair.submission_a_filename} tall={compact}>
          {renderHighlighted(pair.submission_a_text, pair.matched_spans, 'a')}
        </TextBox>
        <TextBox title={pair.submission_b_filename} tall={compact}>
          {renderHighlighted(pair.submission_b_text, pair.matched_spans, 'b')}
        </TextBox>
      </div>
    </div>
  );
}

/* ================================================================== */
/*  SubmissionPreviewModal                                           */
/* ================================================================== */

function SubmissionPreviewModal({
  detail,
  loading,
  onClose,
}: {
  detail: SubmissionDetail | null;
  loading: boolean;
  onClose: () => void;
}) {
  const overlay = useRef<HTMLDivElement>(null);
  const [tab, setTab] = useState<'text' | 'pdf'>('text');

  useEffect(() => {
    function onKey(e: KeyboardEvent) {
      if (e.key === 'Escape') onClose();
    }
    document.addEventListener('keydown', onKey);
    return () => document.removeEventListener('keydown', onKey);
  }, [onClose]);

  useEffect(() => {
    setTab('text');
  }, [detail?.id]);

  const showPdfTab = Boolean(detail?.filename.toLowerCase().endsWith('.pdf'));

  return (
    <div
      ref={overlay}
      className="fixed inset-0 z-[52] flex items-start justify-center overflow-y-auto bg-black/45 px-3 pb-4 pt-4 backdrop-blur-sm sm:px-4 sm:pb-10 sm:pt-[8vh]"
      onClick={e => {
        if (e.target === overlay.current) onClose();
      }}
    >
      <div className="flex max-h-[90vh] w-full max-w-4xl flex-col overflow-hidden rounded-xl border border-ink/15 bg-paper shadow-2xl dark:border-text-primary-dark/15 dark:bg-surface-dark">
        <div className="flex shrink-0 items-start justify-between gap-3 border-b border-ink/10 px-4 py-3 dark:border-text-primary-dark/10">
          <div className="min-w-0">
            <h2 className="text-sm font-bold">Dosya önizlemesi</h2>
            {detail && (
              <>
                <p className="mt-1 truncate text-xs font-medium text-ink/80 dark:text-text-primary-dark/80">
                  {detail.student_name}
                </p>
                <p className="truncate text-[11px] text-ink/50 dark:text-text-primary-dark/50">{detail.filename}</p>
              </>
            )}
          </div>
          <button
            type="button"
            className="flex h-9 w-9 items-center justify-center rounded text-ink/40 transition hover:bg-ink/5 hover:text-ink dark:text-text-primary-dark/40 dark:hover:bg-text-primary-dark/10 dark:hover:text-text-primary-dark"
            onClick={onClose}
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        {showPdfTab && detail && (
          <div className="flex shrink-0 gap-1 border-b border-ink/10 px-3 pb-0 pt-2 dark:border-text-primary-dark/10">
            <button
              type="button"
                  className={`min-h-9 rounded-t px-3 py-1.5 text-[11px] font-semibold transition ${
                tab === 'text'
                  ? 'bg-parchment text-ink dark:bg-panel-dark dark:text-text-primary-dark'
                  : 'text-ink/45 hover:bg-ink/5 dark:text-text-primary-dark/45 dark:hover:bg-text-primary-dark/10'
              }`}
              onClick={() => setTab('text')}
            >
              Çıkarılmış metin
            </button>
            <button
              type="button"
              className={`min-h-9 rounded-t px-3 py-1.5 text-[11px] font-semibold transition ${
                tab === 'pdf'
                  ? 'bg-parchment text-ink dark:bg-panel-dark dark:text-text-primary-dark'
                  : 'text-ink/45 hover:bg-ink/5 dark:text-text-primary-dark/45 dark:hover:bg-text-primary-dark/10'
              }`}
              onClick={() => setTab('pdf')}
            >
              PDF görünümü
            </button>
          </div>
        )}

        <div className="min-h-0 flex-1 overflow-y-auto p-4">
          {loading ? (
            <p className="py-8 text-center text-sm text-ink/50 dark:text-text-primary-dark/50">Yükleniyor…</p>
          ) : detail ? (
            tab === 'pdf' && showPdfTab ? (
              <iframe
                title={detail.filename}
                className="h-[min(72vh,760px)] w-full rounded border border-ink/10 dark:border-text-primary-dark/10"
                src={`/api/submissions/${detail.id}/download`}
              />
            ) : (
              <>
                <p className="mb-3 text-[11px] leading-snug text-ink/45 dark:text-text-primary-dark/45">
                  Gösterilen içerik analiz için çıkarılmış düz metindir; kaynak dosyanın biçimi burada
                  görünmez.
                </p>
                <pre className="max-h-[min(68vh,680px)] overflow-auto whitespace-pre-wrap rounded border border-ink/10 bg-parchment/45 p-3 font-mono text-[11px] leading-relaxed text-ink dark:border-text-primary-dark/10 dark:bg-panel-dark/35 dark:text-text-primary-dark">
                  {detail.extracted_text || '(Metin boş)'}
                </pre>
              </>
            )
          ) : (
            <p className="py-6 text-center text-sm text-ink/45 dark:text-text-primary-dark/45">
              İçerik bulunamadı.
            </p>
          )}
        </div>

        {detail && (
          <div className="shrink-0 border-t border-ink/10 px-4 py-3 dark:border-text-primary-dark/10">
            <div className="flex flex-wrap items-center gap-2">
              <a
                href={`/api/submissions/${detail.id}/download`}
                download={detail.filename}
                className="rounded border border-ink/15 px-3 py-2.5 text-[11px] font-semibold transition hover:bg-ink/5 dark:border-text-primary-dark/15 dark:hover:bg-text-primary-dark/10"
              >
                Ham dosyayı indir
              </a>
              <button
                type="button"
                className="rounded bg-ink px-4 py-2.5 text-[11px] font-semibold text-paper transition hover:opacity-90 dark:bg-text-primary-dark dark:text-surface-dark"
                onClick={onClose}
              >
                Kapat
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

/* ================================================================== */
/*  SubmissionsListModal                                               */
/* ================================================================== */

function SubmissionsListModal({
  submissions, bulkMode, selectedIds, busy,
  onToggleSelect, onOpenPreview, onDelete, onToggleInclusion, onClose,
}: {
  submissions: Submission[];
  bulkMode: boolean;
  selectedIds: Set<string>;
  busy: boolean;
  onToggleSelect: (id: string) => void;
  onOpenPreview: (id: string) => void;
  onDelete: (id: string) => void;
  onToggleInclusion: (id: string, included: boolean) => void;
  onClose: () => void;
}) {
  const [query, setQuery] = useState('');

  useEffect(() => {
    function onKey(e: KeyboardEvent) { if (e.key === 'Escape') onClose(); }
    document.addEventListener('keydown', onKey);
    return () => document.removeEventListener('keydown', onKey);
  }, [onClose]);

  const filtered = query.trim()
    ? submissions.filter(s =>
        s.student_name.toLowerCase().includes(query.toLowerCase()) ||
        s.filename.toLowerCase().includes(query.toLowerCase())
      )
    : submissions;

  return (
    <div
      className="fixed inset-0 z-[52] flex items-start justify-center overflow-y-auto bg-black/45 px-3 pb-4 pt-4 backdrop-blur-sm sm:px-4 sm:pb-10 sm:pt-[6vh]"
      onClick={e => { if (e.target === e.currentTarget) onClose(); }}
    >
      <div className="flex w-full max-w-xl flex-col overflow-hidden rounded-xl border border-ink/15 bg-paper shadow-2xl dark:border-text-primary-dark/15 dark:bg-surface-dark" style={{ maxHeight: '80vh' }}>
        {/* Header */}
        <div className="flex shrink-0 items-center justify-between gap-3 border-b border-ink/10 px-4 py-3 dark:border-text-primary-dark/10">
          <div>
            <h3 className="text-sm font-bold">Tüm dosyalar</h3>
            <p className="text-[11px] text-ink/50 dark:text-text-primary-dark/50">
              {submissions.length} dosya
              {submissions.some(s => !s.included_in_analysis) && (
                <>
                  {' · '}
                  <span className="text-moss dark:text-brass">{submissions.filter(s => s.included_in_analysis).length} analize dahil</span>
                </>
              )}
            </p>
          </div>
          <button
            type="button"
            className="flex h-9 w-9 items-center justify-center rounded text-ink/50 transition hover:bg-ink/8 hover:text-ink dark:text-text-primary-dark/50 dark:hover:bg-text-primary-dark/10 dark:hover:text-text-primary-dark"
            onClick={onClose}
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        {/* Search */}
        <div className="shrink-0 border-b border-ink/10 px-4 py-2.5 dark:border-text-primary-dark/10">
          <div className="relative">
            <Search className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-ink/35 dark:text-text-primary-dark/35" />
            <input
              autoFocus
              type="text"
              placeholder="Ad veya dosya adı ara…"
              value={query}
              onChange={e => setQuery(e.target.value)}
              className="w-full rounded border border-ink/15 bg-parchment/40 py-2.5 pl-8 pr-3 text-[12px] outline-none focus:border-ink/40 dark:border-text-primary-dark/15 dark:bg-panel-dark/40 dark:text-text-primary-dark dark:focus:border-text-primary-dark/40"
            />
          </div>
        </div>

        {/* List */}
        <div className="min-h-0 flex-1 overflow-y-auto">
          {filtered.length === 0 ? (
            <p className="py-8 text-center text-sm text-ink/40 dark:text-text-primary-dark/40">Sonuç bulunamadı.</p>
          ) : (
            <div className="divide-y divide-ink/8 dark:divide-text-primary-dark/8">
              {filtered.map(sub => (
                <div
                  key={sub.id}
                  className={`flex items-center gap-2 px-3 py-2.5 transition ${
                    sub.included_in_analysis
                      ? 'hover:bg-ink/[0.025] dark:hover:bg-text-primary-dark/[0.04]'
                      : 'opacity-60 hover:opacity-80'
                  }`}
                >
                  {bulkMode && (
                    <input
                      type="checkbox"
                      checked={selectedIds.has(sub.id)}
                      onChange={() => onToggleSelect(sub.id)}
                      className="shrink-0 rounded border-ink/30 text-moss focus:ring-moss dark:border-text-primary-dark/30"
                    />
                  )}
                  <button
                    type="button"
                    className="min-h-11 min-w-0 flex-1 text-left"
                    onClick={() => { onOpenPreview(sub.id); onClose(); }}
                  >
                    <p className="truncate text-[12px] font-medium">{sub.student_name}</p>
                    <p className="flex items-center gap-1 truncate text-[11px] text-ink/45 dark:text-text-primary-dark/45">
                      <Eye className="h-3 w-3 shrink-0 opacity-60" />{sub.filename}
                    </p>
                    {!sub.included_in_analysis && (
                      <span className="mt-0.5 inline-block rounded bg-ink/10 px-1.5 py-[1px] text-[10px] font-medium text-ink/60 dark:bg-text-primary-dark/15 dark:text-text-primary-dark/60">
                        Analiz dışı
                      </span>
                    )}
                    {sub.topic_cluster !== null && (
                      <p className="truncate text-[10px] text-moss dark:text-brass">
                        Konu {sub.topic_cluster + 1}{sub.topic_keywords.length ? `: ${sub.topic_keywords.slice(0, 4).join(', ')}` : ''}
                      </p>
                    )}
                  </button>
                  <button
                    type="button"
                    disabled={busy}
                    className={`shrink-0 rounded p-1.5 transition disabled:opacity-40 ${
                      sub.included_in_analysis
                        ? 'text-moss hover:bg-moss/10 dark:text-brass dark:hover:bg-brass/10'
                        : 'text-ink/35 hover:bg-ink/10 hover:text-ink dark:text-text-primary-dark/35 dark:hover:bg-text-primary-dark/10 dark:hover:text-text-primary-dark'
                    }`}
                    title={sub.included_in_analysis ? 'Analizden çıkar' : 'Analize dahil et'}
                    onClick={() => onToggleInclusion(sub.id, !sub.included_in_analysis)}
                  >
                    {sub.included_in_analysis ? <CheckCircle2 className="h-3.5 w-3.5" /> : <Circle className="h-3.5 w-3.5" />}
                  </button>
                  <button
                    type="button"
                    disabled={busy}
                    className="shrink-0 rounded p-1.5 text-ink/35 transition hover:bg-ember/10 hover:text-ember disabled:opacity-40 dark:text-text-primary-dark/35 dark:hover:text-ember"
                    title="Sil"
                    onClick={() => { onDelete(sub.id); onClose(); }}
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

/* ================================================================== */
/*  ComparisonModal                                                    */
/* ================================================================== */

function ComparisonModal({ pair, onClose, onMarkReviewed }: {
  pair: PairDetail;
  onClose: () => void;
  onMarkReviewed: () => void;
}) {
  const overlay = useRef<HTMLDivElement>(null);

  useEffect(() => {
    function onKey(e: KeyboardEvent) { if (e.key === 'Escape') onClose(); }
    document.addEventListener('keydown', onKey);
    return () => document.removeEventListener('keydown', onKey);
  }, [onClose]);

  return (
    <div
      ref={overlay}
      className="fixed inset-0 z-50 flex flex-col overflow-hidden bg-black/50 backdrop-blur-sm"
      onClick={e => { if (e.target === overlay.current) onClose(); }}>
      <div className="flex min-h-0 flex-1 flex-col bg-paper dark:bg-surface-dark sm:m-4 sm:rounded-xl sm:shadow-2xl">
        {/* Modal header */}
        <div className="flex shrink-0 items-center justify-between border-b border-ink/10 px-4 py-3 dark:border-text-primary-dark/10">
          <h2 className="text-sm font-bold">
            {pair.submission_a_name} ↔ {pair.submission_b_name}
          </h2>
          <button
            className="rounded p-1.5 text-ink/40 transition hover:bg-ink/5 hover:text-ink dark:text-text-primary-dark/40 dark:hover:bg-text-primary-dark/10 dark:hover:text-text-primary-dark"
            onClick={onClose}>
            <X className="h-4 w-4" />
          </button>
        </div>

        {/* Modal body — scrollable */}
        <div className="min-h-0 flex-1 overflow-y-auto p-4 sm:p-6">
          {/* Scores row */}
          <div className="mb-4 flex flex-wrap gap-x-4 gap-y-1.5 text-sm">
            <ScorePill label="MinHash" value={pair.minhash_score} />
            <ScorePill label="Risk" value={pair.hybrid_score} />
            <ScorePill label="Doküman" value={pair.document_semantic_score} />
            <ScorePill label="Embedding" value={pair.embedding_score} />
            <ScorePill label="Blok" value={pair.chunk_overlap_score} />
            {pair.tfidf_score !== null && pair.tfidf_score >= 0.3 && <ScorePill label="TF-IDF" value={pair.tfidf_score} />}
            {pair.max_section_ngram !== null && pair.max_section_ngram >= 0.15 && (
              <ScorePill label={`Bölüm (${sectionLabel(pair.max_section_label ?? '')})`} value={pair.max_section_ngram} />
            )}
          </div>

          {pair.llm_category && (
            <div className="mb-4 rounded border border-brass/30 bg-brass/5 px-4 py-3 text-sm dark:border-brass/20 dark:bg-brass/10">
              <strong>AI Yorumu:</strong> {llmCategoryLabel(pair.llm_category)}
              {pair.llm_confidence !== null && <span className="ml-1 text-ink/60">(%{Math.round(pair.llm_confidence * 100)} güven)</span>}
              {pair.llm_explanation && <p className="mt-1.5 text-ink/70 dark:text-text-primary-dark/60">{pair.llm_explanation}</p>}
            </div>
          )}

          <HighlightLegend pair={pair} />

          {/* Side-by-side texts */}
          <div className="mt-4 grid gap-4 sm:grid-cols-2">
            <TextBox title={pair.submission_a_filename} tall>
              {renderHighlighted(pair.submission_a_text, pair.matched_spans, 'a')}
            </TextBox>
            <TextBox title={pair.submission_b_filename} tall>
              {renderHighlighted(pair.submission_b_text, pair.matched_spans, 'b')}
            </TextBox>
          </div>

          {/* Section breakdown */}
          {pair.section_breakdown && pair.section_breakdown.length > 0 && (
            <div className="mt-4">
              <p className="mb-2 text-[10px] font-bold uppercase tracking-[0.15em] text-moss dark:text-brass">Bölüm Analizi</p>
              <div className="overflow-x-auto rounded border border-ink/10 dark:border-text-primary-dark/10">
                <table className="w-full text-xs">
                  <thead>
                    <tr className="border-b border-ink/10 bg-parchment/50 dark:border-text-primary-dark/10 dark:bg-panel-dark/50">
                      <th className="px-3 py-2 text-left font-medium text-ink/60 dark:text-text-primary-dark/60">Bölüm</th>
                      <th className="px-3 py-2 text-right font-medium text-ink/60 dark:text-text-primary-dark/60">Semantik</th>
                      <th className="px-3 py-2 text-right font-medium text-ink/60 dark:text-text-primary-dark/60">N-gram</th>
                    </tr>
                  </thead>
                  <tbody>
                    {pair.section_breakdown.map((s, i) => (
                      <tr key={i} className="border-b border-ink/5 last:border-0 dark:border-text-primary-dark/5">
                        <td className="px-3 py-2">{sectionLabel(s.section)}</td>
                        <td className="px-3 py-2 text-right tabular-nums">{formatScore(s.semantic)}</td>
                        <td className={`px-3 py-2 text-right tabular-nums ${s.ngram >= 0.3 ? 'font-bold text-ember' : ''}`}>{formatScore(s.ngram)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </div>

        {/* Modal footer */}
        <div className="shrink-0 border-t border-ink/10 px-4 py-3 dark:border-text-primary-dark/10">
          <div className="flex gap-2">
            <button className="flex-1 rounded bg-ink py-2.5 text-xs font-medium text-paper transition hover:opacity-80 dark:bg-text-primary-dark dark:text-surface-dark" onClick={() => { onMarkReviewed(); onClose(); }}>
              İncelendi olarak işaretle ve kapat
            </button>
            <button className="rounded border border-ink/15 px-5 py-2.5 text-xs transition hover:bg-ink/5 dark:border-text-primary-dark/15 dark:hover:bg-text-primary-dark/5" onClick={onClose}>
              Kapat
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}

/* ================================================================== */
/*  ScorePill                                                          */
/* ================================================================== */

function ScorePill({ label, value }: { label: string; value: number | null }) {
  const pct = value === null ? null : Math.round(value * 100);
  const color = pct === null ? '' : pct >= 70 ? 'text-ember' : pct >= 50 ? 'text-brass' : 'text-ink/60 dark:text-text-primary-dark/60';
  return (
    <div className="flex items-center gap-1.5">
      <span className="text-xs text-ink/50 dark:text-text-primary-dark/50">{label}:</span>
      <span className={`text-sm font-bold tabular-nums ${color}`}>{pct === null ? '—' : `%${pct}`}</span>
    </div>
  );
}

/* ================================================================== */
/*  SettingsModal                                                      */
/* ================================================================== */

function SettingsModal({ onClose, dark }: { onClose: () => void; dark: boolean }) {
  const [settings, setSettings] = useState<AppSettings | null>(null);
  const [draft, setDraft]       = useState<AppSettings | null>(null);
  const [busy, setBusy]         = useState(false);
  const [msg, setMsg]           = useState('');
  const [modelOptions, setModelOptions] = useState<LLMModelOption[]>([]);
  const [modelSearch, setModelSearch] = useState('');
  const [modelsBusy, setModelsBusy] = useState(false);
  const [modelsMsg, setModelsMsg] = useState('');
  const [activeSettingsTab, setActiveSettingsTab] = useState<SettingsTab>('llm');
  const overlay = useRef<HTMLDivElement>(null);

  useEffect(() => {
    (async () => {
      try { const d = await apiGet<AppSettings>('/api/settings'); setSettings(d); setDraft(structuredClone(d)); }
      catch { setMsg('Ayarlar yüklenemedi.'); }
    })();
  }, []);

  useEffect(() => {
    function onKey(e: KeyboardEvent) { if (e.key === 'Escape') onClose(); }
    document.addEventListener('keydown', onKey);
    return () => document.removeEventListener('keydown', onKey);
  }, [onClose]);

  useEffect(() => {
    setModelOptions([]);
    setModelSearch('');
    setModelsMsg('');
  }, [draft?.llm.api_base, draft?.llm.provider]);

  function update(section: string, key: string, value: unknown) {
    setDraft(prev => prev ? { ...prev, [section]: { ...(prev as Record<string, unknown>)[section] as Record<string, unknown>, [key]: value } } : prev);
  }
  function applyProviderPreset(preset: LLMProviderPreset) {
    setDraft(prev => {
      if (!prev) return prev;
      const llm = { ...prev.llm, provider: preset.id };
      if (preset.apiBase && prev.llm.api_base_source !== 'env') llm.api_base = preset.apiBase;
      return { ...prev, llm };
    });
  }
  async function loadModels() {
    if (!draft) return;
    setModelsBusy(true); setModelsMsg('');
    try {
      const params = new URLSearchParams();
      const apiBase = draft.llm.api_base?.trim();
      if (apiBase) params.set('api_base', apiBase);
      if (draft.llm.provider) params.set('provider', draft.llm.provider);
      const query = params.toString() ? `?${params.toString()}` : '';
      const data = await apiGet<LLMModelsResponse>(`/api/settings/models${query}`);
      setModelOptions(data.models);
      setModelSearch('');
      setModelsMsg(data.models.length ? `${data.models.length} model alındı.` : 'Bu API model listesi döndürmedi.');
    } catch (e) { setModelsMsg(e instanceof Error ? e.message : 'Model listesi alınamadı.'); }
    finally { setModelsBusy(false); }
  }
  async function save() {
    if (!draft) return; setBusy(true);
    try {
      const u = await apiJson<AppSettings>('/api/settings', 'PUT', draft);
      setSettings(u); setDraft(structuredClone(u)); setMsg('Kaydedildi.');
      setTimeout(onClose, 600);
    } catch (e) { setMsg(e instanceof Error ? e.message : 'Kaydedilemedi.'); }
    finally { setBusy(false); }
  }

  const inputCls = 'w-full rounded border bg-paper px-2.5 py-2 text-xs outline-none transition focus:border-ink/50 dark:border-text-primary-dark/15 dark:bg-surface-dark dark:text-text-primary-dark dark:focus:border-text-primary-dark/50';
  const labelCls = 'mb-1 block text-[10px] font-medium uppercase tracking-[0.12em] text-ink/40 dark:text-text-primary-dark/40';
  const sectionCls = 'text-[11px] font-bold uppercase tracking-[0.13em] text-moss dark:text-brass';
  const smallButtonCls = 'rounded border border-ink/15 px-2 py-1 text-[10px] font-semibold uppercase tracking-[0.08em] text-ink/60 transition hover:border-moss/40 hover:text-moss disabled:cursor-not-allowed disabled:opacity-50 dark:border-text-primary-dark/15 dark:text-text-primary-dark/60 dark:hover:border-brass/40 dark:hover:text-brass';
  const settingsTabCls = 'rounded border px-2.5 py-1.5 text-[10px] font-bold uppercase tracking-[0.08em] transition';
  const selectedProviderId = draft?.llm.provider ?? 'openrouter';
  const selectedProviderPreset = LLM_PROVIDER_PRESETS.find(provider => provider.id === selectedProviderId);
  const apiBaseLocked = draft?.llm.api_base_source === 'env';
  const filteredModelOptions = useMemo(() => {
    const query = modelSearch.trim().toLowerCase();
    if (!query) return modelOptions;
    return modelOptions.filter(model =>
      model.id.toLowerCase().includes(query) || (model.name ?? '').toLowerCase().includes(query)
    );
  }, [modelOptions, modelSearch]);
  const visibleModelOptions = filteredModelOptions.slice(0, 80);

  void dark;

  return (
    <div ref={overlay} className="fixed inset-0 z-50 flex items-start justify-center overflow-y-auto bg-black/40 px-3 pb-4 pt-4 backdrop-blur-sm sm:px-4 sm:pb-10 sm:pt-[8vh]" onClick={e => { if (e.target === overlay.current) onClose(); }}>
      <div className="w-full max-w-2xl animate-scale-in rounded-lg border border-ink/15 bg-paper shadow-2xl dark:border-text-primary-dark/15 dark:bg-surface-dark">
        <div className="flex items-center justify-between border-b border-ink/10 px-5 py-3.5 dark:border-text-primary-dark/10">
          <h2 className="flex items-center gap-2.5 text-sm font-bold">
            <Settings className="h-4 w-4 text-moss dark:text-brass" /> Ayarlar
          </h2>
          <button className="rounded p-1 text-ink/40 transition hover:text-ink dark:text-text-primary-dark/40 dark:hover:text-text-primary-dark" onClick={onClose}><X className="h-4 w-4" /></button>
        </div>

        <div className="max-h-[calc(100vh-10rem)] overflow-y-auto px-4 py-4 sm:max-h-[60vh] sm:px-5">
          {msg && <div className="mb-4 rounded border border-ink/10 bg-parchment/60 px-3 py-2 text-xs dark:border-text-primary-dark/10 dark:bg-panel-dark/60">{msg}</div>}

          <div className="sticky top-0 z-10 -mx-4 -mt-4 mb-4 px-4 pb-2 pt-4 backdrop-blur sm:-mx-5 sm:-mt-4 sm:px-5">
            <div className="flex gap-1.5 overflow-x-auto rounded border border-ink/10 bg-parchment/35 p-1 dark:border-text-primary-dark/10 dark:bg-panel-dark/35" role="tablist" aria-label="Ayar bölümleri">
            {SETTINGS_TABS.map(tab => {
              const active = activeSettingsTab === tab.id;
              return (
                <button key={tab.id} type="button" role="tab" aria-selected={active} className={`${settingsTabCls} ${active ? 'border-ink bg-paper text-ink dark:border-text-primary-dark dark:bg-surface-dark dark:text-text-primary-dark' : 'border-transparent text-ink/45 hover:bg-paper/70 hover:text-ink dark:text-text-primary-dark/45 dark:hover:bg-surface-dark/70 dark:hover:text-text-primary-dark'}`} onClick={() => setActiveSettingsTab(tab.id)}>
                  {tab.label}
                </button>
              );
            })}
          </div>

          </div>

          <div className="space-y-6">
          {activeSettingsTab === 'llm' && <fieldset>
            <legend className={sectionCls}>LLM Sağlayıcı</legend>
            <div className="mt-2 space-y-4">
              <div>
                <div className="mb-2 flex items-center justify-between gap-2">
                  <span className={`${labelCls} mb-0`}>Sağlayıcı seç</span>
                  {selectedProviderPreset && <span className="rounded-full border border-ink/10 px-2 py-0.5 text-[10px] text-ink/45 dark:border-text-primary-dark/10 dark:text-text-primary-dark/45">{selectedProviderPreset.protocol}</span>}
                </div>
                <div className="grid gap-2 sm:grid-cols-2">
                  {LLM_PROVIDER_PRESETS.slice(0, 4).map(provider => {
                    const active = selectedProviderId === provider.id;
                    return (
                      <button key={provider.id} type="button" aria-pressed={active} onClick={() => applyProviderPreset(provider)} className={`rounded border px-3 py-2.5 text-left transition ${active ? 'border-moss/45 bg-moss/10 text-moss dark:border-brass/45 dark:bg-brass/10 dark:text-brass' : 'border-ink/10 bg-parchment/35 text-ink/70 hover:border-moss/30 hover:bg-moss/5 dark:border-text-primary-dark/10 dark:bg-panel-dark/35 dark:text-text-primary-dark/70 dark:hover:border-brass/30 dark:hover:bg-brass/5'}`}>
                        <span className="flex items-center justify-between gap-2 text-xs font-bold">
                          {provider.label}
                          <span className="text-[10px] font-medium opacity-60">{provider.protocol}</span>
                        </span>
                        <span className="mt-1 block truncate text-[10px] opacity-70">{provider.apiBase}</span>
                      </button>
                    );
                  })}
                </div>
                <div className="mt-2 rounded border border-dashed border-ink/15 bg-paper/50 p-2 dark:border-text-primary-dark/15 dark:bg-surface-dark/50">
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-[10px] font-bold uppercase tracking-[0.12em] text-ink/40 dark:text-text-primary-dark/40">Özel</span>
                    <span className="text-[10px] text-ink/40 dark:text-text-primary-dark/40">URL&apos;yi aşağıda düzenleyin</span>
                  </div>
                  <div className="mt-2 grid gap-2 sm:grid-cols-2">
                    {LLM_PROVIDER_PRESETS.slice(4).map(provider => {
                      const active = selectedProviderId === provider.id;
                      return (
                        <button key={provider.id} type="button" aria-pressed={active} onClick={() => applyProviderPreset(provider)} className={`rounded border px-3 py-2 text-left transition ${active ? 'border-moss/45 bg-moss/10 text-moss dark:border-brass/45 dark:bg-brass/10 dark:text-brass' : 'border-ink/10 text-ink/65 hover:border-moss/30 hover:bg-moss/5 dark:border-text-primary-dark/10 dark:text-text-primary-dark/65 dark:hover:border-brass/30 dark:hover:bg-brass/5'}`}>
                          <span className="block text-xs font-bold">{provider.label}</span>
                          <span className="mt-0.5 block text-[10px] opacity-70">{provider.note}</span>
                        </button>
                      );
                    })}
                  </div>
                </div>
                {apiBaseLocked && <p className="mt-1 text-[10px] text-moss/90 dark:text-brass/80">API Base .env ile kilitli; sağlayıcı seçimi kayıtlı URL&apos;yi değiştirmez.</p>}
              </div>
              <label className="block">
                <span className={labelCls}>API Base {draft?.llm.api_base_source === 'env' && <span className="normal-case text-ink/35">(.env)</span>}</span>
                <input className={inputCls} readOnly={draft?.llm.api_base_source === 'env'} value={draft?.llm.api_base ?? ''} onChange={e => update('llm', 'api_base', e.target.value || null)} placeholder="https://openrouter.ai/api/v1 veya .../chat/completions" />
                <p className="mt-1 text-[10px] text-ink/45 dark:text-text-primary-dark/45">OpenAI uyumlu sağlayıcılarda base URL&apos;ye <code>/chat/completions</code> eklenir; Anthropic için <code>/messages</code> kullanılır. Tam endpoint girilirse aynen kullanılır.</p>
              </label>
              <label className="block">
                <span className={labelCls}>API Key</span>
                <div className={`rounded border px-3 py-2 text-xs ${settings?.llm.api_key_source === 'env' ? 'border-moss/30 bg-moss/10 text-moss dark:bg-moss/15' : 'border-ember/30 bg-ember/10 text-ember dark:bg-ember/15'}`}>
                  {settings?.llm.api_key_source === 'env' ? '.env / ortam değişkeninden okunuyor.' : 'Eksik: .env dosyasına KOPYA_TESPIT_LLM_API_KEY veya KOPYA_TESPIT_OPENROUTER_API_KEY ekleyin.'}
                </div>
              </label>
            </div>
          </fieldset>}

          {activeSettingsTab === 'model' && <fieldset>
            <legend className={sectionCls}>Model Seçimi</legend>
            <div className="mt-2 space-y-3">
              <div className="block">
                <div className="mb-1 flex items-center justify-between gap-2">
                  <span className={`${labelCls} mb-0`}>Model {draft?.llm.model_source === 'env' && <span className="normal-case text-ink/35">(.env)</span>}</span>
                  <button className={smallButtonCls} type="button" onClick={loadModels} disabled={!draft || modelsBusy}>
                    {modelsBusy ? 'Alınıyor' : 'Modelleri Getir'}
                  </button>
                </div>
                <input className={inputCls} readOnly={draft?.llm.model_source === 'env'} value={draft?.llm.model ?? ''} onChange={e => update('llm', 'model', e.target.value)} placeholder="anthropic/claude-3.5-haiku" />
                {modelOptions.length > 0 && (
                  <div className="mt-2 rounded border border-ink/10 bg-parchment/35 p-2.5 dark:border-text-primary-dark/10 dark:bg-panel-dark/35">
                    <label className="flex items-center gap-2 rounded border border-ink/10 bg-paper px-2.5 py-2 text-xs dark:border-text-primary-dark/10 dark:bg-surface-dark">
                      <Search className="h-3.5 w-3.5 text-ink/35 dark:text-text-primary-dark/35" />
                      <input className="min-w-0 flex-1 bg-transparent outline-none placeholder:text-ink/35 dark:placeholder:text-text-primary-dark/35" aria-label="Model ara" value={modelSearch} onChange={e => setModelSearch(e.target.value)} placeholder="Model ara..." />
                    </label>
                    <div className="mt-2 max-h-56 space-y-1 overflow-y-auto pr-1">
                      {visibleModelOptions.length > 0 ? visibleModelOptions.map(model => {
                        const selected = model.id === draft?.llm.model;
                        return (
                          <button key={model.id} type="button" disabled={draft?.llm.model_source === 'env'} onClick={() => update('llm', 'model', model.id)} className={`w-full rounded border px-3 py-2 text-left text-xs transition disabled:cursor-not-allowed disabled:opacity-60 ${selected ? 'border-moss/45 bg-moss/10 text-moss dark:border-brass/45 dark:bg-brass/10 dark:text-brass' : 'border-transparent text-ink/70 hover:border-ink/10 hover:bg-paper dark:text-text-primary-dark/70 dark:hover:border-text-primary-dark/10 dark:hover:bg-surface-dark'}`}>
                            <span className="block truncate font-semibold">{model.name && model.name !== model.id ? model.name : model.id}</span>
                            {model.name && model.name !== model.id && <span className="mt-0.5 block truncate text-[10px] opacity-70">{model.id}</span>}
                            {model.context_length && <span className="mt-0.5 block text-[10px] opacity-60">Bağlam: {model.context_length.toLocaleString('tr-TR')}</span>}
                          </button>
                        );
                      }) : <p className="px-2 py-4 text-center text-[11px] text-ink/45 dark:text-text-primary-dark/45">Arama ile eşleşen model yok.</p>}
                    </div>
                    {filteredModelOptions.length > visibleModelOptions.length && <p className="mt-2 text-[10px] text-ink/45 dark:text-text-primary-dark/45">İlk {visibleModelOptions.length} sonuç gösteriliyor. Daha dar arama yapın.</p>}
                  </div>
                )}
                {modelsMsg && <p className="mt-1 text-[10px] text-ink/45 dark:text-text-primary-dark/45">{modelsMsg}</p>}
                {draft?.llm.model_source === 'env' && <p className="mt-0.5 text-[10px] text-moss/90 dark:text-brass/80">KOPYA_TESPIT_LLM_MODEL ile; arayüzden değişmez.</p>}
              </div>
            </div>
          </fieldset>}

          {activeSettingsTab === 'local' && <fieldset>
            <legend className={sectionCls}>Embedding (Yerel)</legend>
            <div className="mt-2 space-y-3">
              <label className="block">
                <span className={labelCls}>Yerel Model {draft?.embedding.local_model_source === 'env' && <span className="normal-case text-ink/35">(.env)</span>}</span>
                <input className={inputCls} readOnly={draft?.embedding.local_model_source === 'env'} value={draft?.embedding.local_model ?? ''} onChange={e => update('embedding', 'local_model', e.target.value)} placeholder="intfloat/multilingual-e5-large" />
              </label>
              <p className="text-[11px] text-ink/50 dark:text-text-primary-dark/50">
                Embedding her zaman yerel olarak <code>sentence-transformers</code> ile üretilir. İlk çalıştırmada ~2 GB indirilir.
              </p>
            </div>
          </fieldset>}

          {activeSettingsTab === 'thresholds' && <fieldset>
            <legend className={sectionCls}>Eşik Değerleri</legend>
            <div className="mt-2 grid gap-2 sm:grid-cols-2">
              {([
                ['minhash_jaccard', 'MinHash Jaccard', 0, 1, 0.05],
                ['embedding_cosine', 'Embedding Cosine', 0, 1, 0.05],
                ['llm_trigger_minhash', 'LLM Tetik (MH)', 0, 1, 0.05],
                ['llm_trigger_embedding', 'LLM Tetik (Emb)', 0, 1, 0.05],
                ['section_ngram', 'Bölüm N-gram', 0, 1, 0.05],
                ['tfidf_cosine', 'TF-IDF Cosine', 0, 1, 0.05],
              ] as const).map(([k, lb, min, max, step]) => (
                <label key={k} className="block">
                  <span className={labelCls}>{lb}</span>
                  <input className={inputCls} type="number" step={step} min={min} max={max} value={(draft?.thresholds as Record<string, number>)?.[k] ?? 0} onChange={e => update('thresholds', k, Number(e.target.value))} />
                </label>
              ))}
            </div>
          </fieldset>}

          {activeSettingsTab === 'scoring' && <fieldset>
            <legend className={sectionCls}>Risk Skoru Ağırlıkları</legend>
            <div className="mt-2 grid gap-2 sm:grid-cols-2">
              {([
                ['semantic_weight', 'Doküman semantik', 0, 1, 0.05],
                ['tfidf_weight', 'TF-IDF', 0, 1, 0.05],
                ['chunk_weight', 'Blok örtüşme', 0, 1, 0.05],
                ['minhash_weight', 'MinHash', 0, 1, 0.05],
                ['section_weight', 'Bölüm', 0, 1, 0.05],
                ['low_threshold', 'Orta risk eşiği', 0, 1, 0.05],
                ['high_threshold', 'Yüksek risk eşiği', 0, 1, 0.05],
              ] as const).map(([k, lb, min, max, step]) => (
                <label key={k} className="block">
                  <span className={labelCls}>{lb}</span>
                  <input className={inputCls} type="number" step={step} min={min} max={max} value={(draft?.scoring as Record<string, number>)?.[k] ?? 0} onChange={e => update('scoring', k, Number(e.target.value))} />
                </label>
              ))}
            </div>
          </fieldset>}

          {activeSettingsTab === 'advanced' && <fieldset>
            <legend className={sectionCls}>Gelişmiş Ayarlar</legend>
            <div className="mt-2 space-y-4">
              <div className="grid gap-2 sm:grid-cols-2">
                <label className="block">
                  <span className={labelCls}>Maks. token {draft?.llm.max_tokens_source === 'env' && <span className="normal-case text-ink/35">(.env)</span>}</span>
                  <input className={inputCls} type="number" readOnly={draft?.llm.max_tokens_source === 'env'} value={draft?.llm.max_tokens ?? 1000} onChange={e => update('llm', 'max_tokens', Number(e.target.value))} />
                </label>
                <label className="block">
                  <span className={labelCls}>Sıcaklık {draft?.llm.temperature_source === 'env' && <span className="normal-case text-ink/35">(.env)</span>}</span>
                  <input className={inputCls} type="number" step="0.1" min="0" max="1" readOnly={draft?.llm.temperature_source === 'env'} value={draft?.llm.temperature ?? 0} onChange={e => update('llm', 'temperature', Number(e.target.value))} />
                </label>
                <label className="block sm:col-span-2">
                  <span className={labelCls}>Tam AI karakter limiti {draft?.llm.full_ai_max_chars_per_submission_source === 'env' && <span className="normal-case text-ink/35">(.env)</span>}</span>
                  <input className={inputCls} type="number" min="1000" step="1000" readOnly={draft?.llm.full_ai_max_chars_per_submission_source === 'env'} value={draft?.llm.full_ai_max_chars_per_submission ?? 12000} onChange={e => update('llm', 'full_ai_max_chars_per_submission', Number(e.target.value))} />
                </label>
              </div>
              <div>
                <p className="mb-2 text-[10px] font-bold uppercase tracking-[0.12em] text-ink/40 dark:text-text-primary-dark/40">Konu Kümeleme</p>
                <div className="grid gap-2 sm:grid-cols-2">
              <label className="block">
                <span className={labelCls}>Max K</span>
                <input className={inputCls} type="number" min="2" max="50" value={draft?.clustering.max_k ?? 10} onChange={e => update('clustering', 'max_k', Number(e.target.value))} />
              </label>
              <label className="block">
                <span className={labelCls}>Anahtar kelime</span>
                <input className={inputCls} type="number" min="1" max="20" value={draft?.clustering.top_terms ?? 8} onChange={e => update('clustering', 'top_terms', Number(e.target.value))} />
              </label>
                </div>
              </div>
            </div>
          </fieldset>}
          </div>
        </div>

        <div className="flex gap-2 border-t border-ink/10 px-5 py-3.5 dark:border-text-primary-dark/10">
          <button className="flex-1 rounded bg-ink py-2.5 text-xs font-medium text-paper transition hover:opacity-80 disabled:opacity-40 dark:bg-text-primary-dark dark:text-surface-dark" disabled={busy} onClick={() => void save()}>Kaydet</button>
          <button className="rounded border border-ink/15 px-5 py-2.5 text-xs transition hover:bg-ink/5 dark:border-text-primary-dark/15 dark:hover:bg-text-primary-dark/5" onClick={onClose}>Kapat</button>
        </div>
      </div>
    </div>
  );
}

/* ================================================================== */
/*  Shared components                                                  */
/* ================================================================== */

function WorkflowRail({ steps }: { steps: WorkflowStep[] }) {
  const visibleSteps = steps.filter(step => step.status !== 'done');
  if (visibleSteps.length === 0) return null;
  return (
    <section className="rounded-lg border border-ink/10 bg-parchment/35 px-3 py-3 shadow-sm dark:border-text-primary-dark/10 dark:bg-panel-dark/35" aria-label="İş akışı">
      <div className="mb-2 flex items-center justify-between gap-3">
        <h2 className="text-[10px] font-bold uppercase tracking-[0.16em] text-moss dark:text-brass">Sıradaki adımlar</h2>
        <span className="hidden text-[10px] text-ink/45 dark:text-text-primary-dark/45 sm:inline">Tamamlanan adımlar burada tekrar gösterilmez</span>
      </div>
      <div className="flex gap-2 overflow-x-auto pb-0.5">
        {visibleSteps.map((step, index) => {
          const active = step.status === 'active';
          return (
            <div key={step.label} className={`min-w-[9.25rem] flex-1 rounded border px-3 py-2 transition ${active ? 'border-ember/35 bg-ember/10 text-ember dark:border-ember/55 dark:bg-ember/15' : 'border-ink/10 bg-paper/55 text-ink/45 dark:border-text-primary-dark/10 dark:bg-surface-dark/55 dark:text-text-primary-dark/45'}`}>
              <div className="flex items-center gap-2">
                <span className={`flex h-5 w-5 shrink-0 items-center justify-center rounded-full text-[10px] font-bold ${active ? 'bg-ember text-paper dark:bg-ember/80' : 'bg-ink/10 text-ink/45 dark:bg-text-primary-dark/10 dark:text-text-primary-dark/45'}`}>
                  {index + 1}
                </span>
                <span className="text-xs font-bold">{step.label}</span>
              </div>
              <p className="mt-1 truncate text-[10px] opacity-70">{step.hint}</p>
            </div>
          );
        })}
      </div>
    </section>
  );
}

function AssignmentWorkspaceTabs({
  active,
  onChange,
  fileCount,
  pairCount,
  reportCount,
}: {
  active: AssignmentTab;
  onChange: (tab: AssignmentTab) => void;
  fileCount: number;
  pairCount: number;
  reportCount: number;
}) {
  const counts: Partial<Record<AssignmentTab, number>> = {
    files: fileCount,
    review: pairCount,
    reports: reportCount,
  };
  return (
    <nav className="flex gap-1.5 overflow-x-auto rounded-lg border border-ink/10 bg-parchment/35 p-1.5 dark:border-text-primary-dark/10 dark:bg-panel-dark/35" role="tablist" aria-label="Ödev bölümleri">
      {ASSIGNMENT_TABS.map(tab => {
        const activeTab = active === tab.id;
        const count = counts[tab.id];
        return (
          <button
            key={tab.id}
            type="button"
            role="tab"
            aria-selected={activeTab}
            className={`min-h-10 shrink-0 rounded border px-3 py-2 text-xs font-bold transition ${activeTab ? 'border-ink bg-paper text-ink dark:border-text-primary-dark dark:bg-surface-dark dark:text-text-primary-dark' : 'border-transparent text-ink/55 hover:bg-paper/70 hover:text-ink dark:text-text-primary-dark/55 dark:hover:bg-surface-dark/70 dark:hover:text-text-primary-dark'}`}
            onClick={() => onChange(tab.id)}
          >
            {tab.label}
            {typeof count === 'number' && count > 0 && <span className="ml-1.5 rounded-full bg-ink/10 px-1.5 py-0.5 text-[10px] tabular-nums dark:bg-text-primary-dark/10">{count}</span>}
          </button>
        );
      })}
    </nav>
  );
}

function Panel({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className="rounded-lg border border-ink/10 bg-paper/70 p-4 shadow-sm transition dark:border-text-primary-dark/10 dark:bg-surface-dark/70">
      <h2 className="mb-3 text-sm font-bold tracking-[-0.02em]">{title}</h2>
      {children}
    </section>
  );
}

function Metric({ label, value, hint }: { label: string; value: string; hint?: string }) {
  return (
    <div className="rounded border border-ink/10 bg-parchment/50 p-3 transition dark:border-text-primary-dark/10 dark:bg-panel-dark/50">
      <span className="text-[10px] font-medium uppercase tracking-[0.15em] text-moss dark:text-brass">{label}</span>
      <strong className="mt-0.5 block text-lg tabular-nums">{value}</strong>
      {hint && <span className="mt-0.5 block text-[10px] text-ink/55 dark:text-text-primary-dark/55">{hint}</span>}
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

function TextBox({ title, children, tall = false }: { title: string; children: React.ReactNode; tall?: boolean }) {
  return (
    <article className={`overflow-auto rounded border border-ink/10 bg-parchment/30 p-3 transition dark:border-text-primary-dark/10 dark:bg-panel-dark/30 ${tall ? 'max-h-[60vh]' : 'max-h-[26rem]'}`}>
      <h3 className="mb-2 text-xs font-bold uppercase tracking-[0.08em] text-ink/50 dark:text-text-primary-dark/50">{title}</h3>
      <div className="whitespace-pre-wrap text-xs leading-6">{children}</div>
    </article>
  );
}

function StatusBadge({ status }: { status: string }) {
  const map: Record<string, string> = {
    draft:     'bg-ink/10 text-ink dark:bg-text-primary-dark/15 dark:text-text-primary-dark/70',
    queued:    'bg-ink/10 text-ink dark:bg-text-primary-dark/15 dark:text-text-primary-dark/70',
    running:   'bg-ember/15 text-ember dark:bg-ember/20',
    analyzing: 'bg-ember/15 text-ember dark:bg-ember/20',
    completed: 'bg-moss/15 text-moss dark:bg-moss/20',
    failed:    'bg-ember/15 text-ember dark:bg-ember/20',
    paused:    'bg-brass/15 text-brass dark:bg-brass/20',
  };
  const labels: Record<string, string> = {
    draft: 'taslak', queued: 'sırada', running: 'çalışıyor', analyzing: 'analiz',
    completed: 'tamam', failed: 'hata', paused: 'duraklatıldı',
  };
  return <span className={`inline-block shrink-0 rounded-full px-1.5 py-0.5 text-[9px] font-medium uppercase tracking-[0.06em] ${map[status] ?? map.draft}`}>{labels[status] ?? status}</span>;
}

function RiskBadge({ band, score }: { band: Pair['risk_band']; score: number }) {
  const map: Record<Pair['risk_band'], string> = {
    low: 'bg-ink/10 text-ink/60 dark:bg-text-primary-dark/10 dark:text-text-primary-dark/60',
    medium: 'bg-brass/15 text-brass dark:bg-brass/20',
    high: 'bg-ember/15 text-ember dark:bg-ember/20',
  };
  const labels: Record<Pair['risk_band'], string> = {
    low: 'Düşük',
    medium: 'Orta',
    high: 'Yüksek',
  };
  return (
    <span className={`inline-block shrink-0 rounded-full px-1.5 py-0.5 text-[9px] font-bold uppercase tracking-[0.06em] ${map[band]}`}>
      {labels[band]} %{Math.round(score * 100)}
    </span>
  );
}

function IconBtn({ onClick, title, children, disabled }: { onClick: () => void; title?: string; children: React.ReactNode; disabled?: boolean }) {
  return (
    <button className="flex h-9 w-9 items-center justify-center rounded border border-ink/15 transition hover:bg-ink hover:text-paper disabled:opacity-30 sm:h-auto sm:w-auto sm:p-1.5 dark:border-text-primary-dark/15 dark:hover:bg-text-primary-dark dark:hover:text-surface-dark" onClick={onClick} title={title} disabled={disabled}>{children}</button>
  );
}

function IconBtnSm({ onClick, title, children, disabled }: { onClick: () => void; title?: string; children: React.ReactNode; disabled?: boolean }) {
  return (
    <button className="flex h-8 w-8 items-center justify-center rounded border border-ink/20 text-ink/60 transition hover:bg-ink hover:text-paper disabled:opacity-25 sm:h-5 sm:w-5 dark:border-text-primary-dark/20 dark:text-text-primary-dark/60 dark:hover:bg-text-primary-dark dark:hover:text-surface-dark" onClick={onClick} title={title} disabled={disabled}>{children}</button>
  );
}

/* ================================================================== */
/*  Helpers                                                            */
/* ================================================================== */

function formatScore(s: number | null) { return s === null ? '—' : `%${Math.round(s * 100)}`; }

function buildWorkflowSteps(
  course: Course | undefined,
  assignment: Assignment | null,
  runs: AnalysisRun[],
  pairs: Pair[]
): WorkflowStep[] {
  const enoughFiles = (assignment?.submission_count ?? 0) >= 2;
  const hasRun = runs.length > 0;
  const hasCompletedRun = runs.some(run => run.status === 'completed') || assignment?.status === 'completed';
  const hasReviewAction = pairs.some(pair => pair.reviewed || pair.flagged);
  const reviewComplete = hasCompletedRun && (pairs.length === 0 || hasReviewAction);
  const definitions = [
    { label: 'Ders seç', hint: course?.name ?? 'Sol menüden ders seçin', complete: Boolean(course) },
    { label: 'Ödev ekle', hint: assignment?.title ?? 'Bu ders için ilk ödevi oluşturun', complete: Boolean(assignment) },
    { label: 'Dosya yükle', hint: enoughFiles ? `${assignment?.submission_count ?? 0} dosya hazır` : 'En az 2 dosya gerekli', complete: enoughFiles },
    { label: 'Analiz başlat', hint: hasCompletedRun ? `${runs.length} analiz oturumu` : (hasRun ? 'Analiz sürüyor' : 'Analiz bekleniyor'), complete: hasCompletedRun },
    { label: 'Çiftleri incele', hint: hasReviewAction ? 'İnceleme başladı' : pairs.length ? `${pairs.length} çift incelenmeyi bekliyor` : 'Analiz sonrası açılır', complete: reviewComplete },
    { label: 'Rapor al', hint: hasCompletedRun ? 'Raporlar hazır' : 'Tamamlanan analiz gerekli', complete: reviewComplete },
  ];
  const firstIncomplete = definitions.findIndex(item => !item.complete);
  return definitions.map((item, index) => ({
    label: item.label,
    hint: item.hint,
    status: item.complete ? 'done' : index === firstIncomplete ? 'active' : 'waiting',
  }));
}

function sectionLabel(key: string) {
  const m: Record<string, string> = {
    problem: 'Giriş/Problem', literature: 'Literatür', results: 'Sonuçlar',
    limitations: 'Sınırlılıklar', future_work: 'Gelecek Çalışma',
  };
  return m[key] ?? key;
}

function analysisButtonText(status: string, mode: AnalysisMode) {
  if (status === 'analyzing') return 'Analiz sürüyor';
  if (mode === 'full_ai') return 'Tam AI analizini başlat';
  if (mode === 'both') return 'İkisini çalıştır ve karşılaştır';
  return 'Analizi başlat';
}

function assignmentPanelTitle(tab: AssignmentTab) {
  const labels: Record<AssignmentTab, string> = {
    prepare: 'Dosya yükle ve analiz et',
    files: 'Yüklenen dosyalar',
    review: 'Şüpheli çiftler',
    reports: 'Raporlar',
  };
  return labels[tab];
}

function analysisModeLabel(mode: string) {
  const labels: Record<string, string> = { full_ai: 'Tam AI', hybrid: 'Hibrit' };
  return labels[mode] ?? 'Hibrit';
}

function analysisRunAiLabel(run: AnalysisRun) {
  const count = run.llm_pair_count ?? 0;
  if (run.mode === 'full_ai') return `AI: ${count}/${run.pair_count}`;
  if (run.skip_llm) return 'AI kapalı';
  return count > 0 ? `AI: ${count} çift` : 'AI sonucu yok';
}

function runOptionLabel(run: AnalysisRun) {
  return `${analysisModeLabel(run.mode)} · ${formatDateTime(run.created_at)} · ${run.pair_count} çift`;
}

function comparisonVerdictLabel(verdict: string) {
  const labels: Record<string, string> = {
    both_suspicious: 'İkisi de şüpheli', left_only: 'Sadece hibrit',
    right_only: 'Sadece Tam AI', both_clean: 'İkisi de temiz',
  };
  return labels[verdict] ?? verdict;
}

function formatDateTime(value: string | null) {
  if (!value) return 'tarih yok';
  return new Intl.DateTimeFormat('tr-TR', { day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit' }).format(new Date(value));
}

function llmCategoryLabel(c: string) {
  const m: Record<string, string> = {
    kelime_kopya: 'Kelime kopyası', paraphrase: 'Paraphrase',
    ortak_kaynak: 'Ortak kaynak', rastlanti: 'Rastlantı',
  };
  return m[c] ?? c;
}

const PAIR_FILTERS: { key: PairFilter; label: string }[] = [
  { key: 'all', label: 'Tümü' },
  { key: 'definite_copy', label: 'Yüksek olasılık' },
  { key: 'copy_candidate', label: 'Kopya adayı' },
  { key: 'ai_copy', label: 'AI kopya' },
  { key: 'strong_exact', label: 'Birebir güçlü' },
  { key: 'strong_semantic', label: 'Anlamsal güçlü' },
  { key: 'flagged', label: 'İşaretli' },
  { key: 'unreviewed', label: 'İncelenmemiş' },
];

function filterPair(pair: Pair, filter: PairFilter) {
  switch (filter) {
    case 'definite_copy': return isDefiniteCopy(pair);
    case 'copy_candidate': return isCopyCandidate(pair);
    case 'ai_copy': return pair.llm_category === 'kelime_kopya' || pair.llm_category === 'paraphrase';
    case 'strong_exact': return (pair.minhash_score ?? 0) >= 0.3;
    case 'strong_semantic': return (pair.embedding_score ?? 0) >= 0.7;
    case 'flagged': return pair.flagged;
    case 'unreviewed': return !pair.reviewed;
    default: return true;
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
    || (pair.tfidf_score ?? 0) >= 0.75
    || (pair.max_section_ngram ?? 0) >= 0.5
  );
}

function isDefiniteCopy(pair: Pair) {
  const summary = summarizeSpans(pair.matched_spans);
  return (
    pair.llm_category === 'kelime_kopya'
    || (pair.minhash_score ?? 0) >= 0.5
    || ((pair.minhash_score ?? 0) >= 0.35 && summary.exact >= 3)
    || (pair.max_section_ngram ?? 0) >= 0.7
  );
}

function getPairStats(pairs: Pair[]) {
  return {
    all: pairs.length,
    definite_copy: pairs.filter(isDefiniteCopy).length,
    copy_candidate: pairs.filter(isCopyCandidate).length,
    ai_copy: pairs.filter(p => p.llm_category === 'kelime_kopya' || p.llm_category === 'paraphrase').length,
    strong_exact: pairs.filter(p => (p.minhash_score ?? 0) >= 0.3).length,
    strong_semantic: pairs.filter(p => (p.embedding_score ?? 0) >= 0.7).length,
    flagged: pairs.filter(p => p.flagged).length,
    unreviewed: pairs.filter(p => !p.reviewed).length,
  } satisfies Record<PairFilter, number>;
}

function HighlightLegend({ pair }: { pair: PairDetail }) {
  const rawSummary = summarizeSpans(pair.matched_spans);
  const leftSummary = summarizeHighlightRanges(buildHighlightRanges(pair.submission_a_text, pair.matched_spans, 'a'));
  const rightSummary = summarizeHighlightRanges(buildHighlightRanges(pair.submission_b_text, pair.matched_spans, 'b'));
  return (
    <div className="mt-2 space-y-1.5 text-[11px] text-ink/55 dark:text-text-primary-dark/55">
      <div className="flex flex-wrap items-center gap-2">
        <span className="inline-flex items-center gap-1">
          <span className="inline-block h-2.5 w-2.5 rounded-sm bg-ember/55 ring-1 ring-ember/40" />Birebir
        </span>
        <span className="inline-flex items-center gap-1">
          <span className="inline-block h-2.5 w-2.5 rounded-sm bg-moss/35 ring-1 ring-moss/40 dark:bg-moss/50" />Anlamsal
        </span>
        <span className="inline-flex items-center gap-1">
          <span className="inline-block h-2.5 w-2.5 rounded-sm bg-brass/45 ring-1 ring-brass/40" />Örtüşen
        </span>
        {rawSummary.maxSemanticScore !== null && <span>En yüksek anlamsal: {formatScore(rawSummary.maxSemanticScore)}</span>}
      </div>
      <div className="flex flex-wrap gap-x-3 gap-y-1 text-ink/45 dark:text-text-primary-dark/45">
        <span>Kanıt: {rawSummary.exact} birebir, {rawSummary.semantic} anlamsal</span>
        <span>A: {leftSummary.total} blok</span>
        <span>B: {rightSummary.total} blok</span>
      </div>
    </div>
  );
}

function renderHighlighted(text: string, spans: Span[], side: 'a' | 'b') {
  const ranges = buildHighlightRanges(text, spans, side);
  if (ranges.length === 0) return text;
  const parts: React.ReactNode[] = [];
  let cur = 0;
  ranges.forEach((range, i) => {
    if (range.start > cur) parts.push(<span key={`p-${i}`}>{text.slice(cur, range.start)}</span>);
    parts.push(
      <mark key={`m-${i}`} className={highlightClass(range.kind)} title={highlightTitle(range.kind, range.score ?? null)}>
        {text.slice(range.start, range.end)}
      </mark>
    );
    cur = range.end;
  });
  if (cur < text.length) parts.push(<span key="p-last">{text.slice(cur)}</span>);
  return parts;
}

function buildHighlightRanges(text: string, spans: Span[], side: 'a' | 'b'): HighlightRange[] {
  const ranges = spans.flatMap(span => {
    const start = Math.max(0, Math.min(text.length, side === 'a' ? span.a_start : span.b_start));
    const end   = Math.max(0, Math.min(text.length, side === 'a' ? span.a_end   : span.b_end));
    return end > start ? [{ start, end, kind: normalizeSpanKind(span.kind), score: span.score }] : [];
  }).sort((a, b) => a.start - b.start || b.end - a.end);

  const merged: HighlightRange[] = [];
  for (const range of ranges) {
    const last = merged[merged.length - 1];
    const shouldMerge = last && (range.start <= last.end || (range.start <= last.end + 1 && range.kind === last.kind));
    if (!last || !shouldMerge) { merged.push({ ...range }); continue; }
    last.end = Math.max(last.end, range.end);
    last.kind = combineSpanKind(last.kind, range.kind);
    if (typeof range.score === 'number') last.score = Math.max(last.score ?? 0, range.score);
  }
  return merged;
}

function summarizeHighlightRanges(ranges: HighlightRange[]) {
  let exact = 0, semantic = 0, mixed = 0;
  for (const r of ranges) { if (r.kind === 'mixed') mixed++; else if (r.kind === 'semantic') semantic++; else exact++; }
  return { exact, semantic, mixed, total: ranges.length };
}

function combineSpanKind(left: SpanKind, right: SpanKind): SpanKind {
  return left === right ? left : 'mixed';
}

function summarizeSpans(spans: Span[]) {
  let exact = 0, semantic = 0;
  let maxSemanticScore: number | null = null;
  for (const span of spans) {
    if (normalizeSpanKind(span.kind) === 'semantic') {
      semantic++;
      if (typeof span.score === 'number') maxSemanticScore = Math.max(maxSemanticScore ?? 0, span.score);
    } else exact++;
  }
  return { exact, semantic, maxSemanticScore };
}

function normalizeSpanKind(kind: string): Exclude<SpanKind, 'mixed'> {
  return kind === 'semantic' ? 'semantic' : 'exact';
}

function highlightClass(kind: SpanKind) {
  const classes: Record<SpanKind, string> = {
    exact:   'rounded-sm bg-ember/45 px-0.5 text-ink ring-1 ring-ember/30 dark:bg-ember/35 dark:text-text-primary-dark',
    semantic:'rounded-sm bg-moss/30 px-0.5 text-ink ring-1 ring-moss/25 dark:bg-moss/45 dark:text-text-primary-dark',
    mixed:   'rounded-sm bg-brass/45 px-0.5 text-ink ring-1 ring-brass/40 dark:bg-brass/35 dark:text-text-primary-dark',
  };
  return classes[kind];
}

function highlightTitle(kind: SpanKind, semanticScore: number | null) {
  if (kind === 'exact') return 'Birebir 5+ kelime eşleşmesi';
  const s = semanticScore !== null ? ` (${formatScore(semanticScore)})` : '';
  if (kind === 'semantic') return `Anlamsal benzerlik${s}`;
  return `Birebir + anlamsal örtüşme${s}`;
}
