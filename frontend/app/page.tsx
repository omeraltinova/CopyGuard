'use client';

import { ChangeEvent, FormEvent, useEffect, useMemo, useState } from 'react';
import { AlertTriangle, CheckCircle2, FileUp, Flag, Moon, Pencil, Plus, RefreshCw, Search, Settings, Sun, Trash2, X } from 'lucide-react';
import { apiForm, apiGet, apiJson } from '@/lib/api';

type Course = {
  id: string;
  name: string;
  instructor_name: string | null;
  assignment_count: number;
  assignments?: Assignment[];
};

type Assignment = {
  id: string;
  course_id: string;
  title: string;
  description: string | null;
  status: string;
  progress: number;
  submission_count: number;
  pair_count: number;
  submissions?: Submission[];
};

type Submission = {
  id: string;
  student_name: string;
  filename: string;
  text_length: number;
};

type Span = {
  a_start: number;
  a_end: number;
  b_start: number;
  b_end: number;
  kind: string;
};

type Pair = {
  id: string;
  submission_a_name: string;
  submission_b_name: string;
  submission_a_filename: string;
  submission_b_filename: string;
  minhash_score: number | null;
  embedding_score: number | null;
  llm_category: string | null;
  llm_confidence: number | null;
  llm_explanation: string | null;
  matched_spans: Span[];
  reviewed: boolean;
  flagged: boolean;
};

type PairDetail = Pair & {
  submission_a_text: string;
  submission_b_text: string;
};

type AppSettings = {
  llm: {
    model: string;
    api_key: string | null;
    api_base: string | null;
    max_tokens: number;
    temperature: number;
  };
  embedding: {
    mode: string;
    local_model: string;
    api_model: string;
    api_key: string | null;
  };
  thresholds: {
    minhash_jaccard: number;
    embedding_cosine: number;
    llm_trigger_minhash: number;
    llm_trigger_embedding: number;
  };
};

export default function Home() {
  const [courses, setCourses] = useState<Course[]>([]);
  const [selectedCourseId, setSelectedCourseId] = useState('');
  const [selectedAssignmentId, setSelectedAssignmentId] = useState('');
  const [courseName, setCourseName] = useState('');
  const [assignmentTitle, setAssignmentTitle] = useState('');
  const [showCourseInput, setShowCourseInput] = useState(false);
  const [showAssignmentInput, setShowAssignmentInput] = useState(false);
  const [assignment, setAssignment] = useState<Assignment | null>(null);
  const [pairs, setPairs] = useState<Pair[]>([]);
  const [selectedPair, setSelectedPair] = useState<PairDetail | null>(null);
  const [files, setFiles] = useState<FileList | null>(null);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState('Sistem hazır.');
  const [error, setError] = useState('');
  const [dark, setDark] = useState(false);
  const [editCourseId, setEditCourseId] = useState('');
  const [editCourseName, setEditCourseName] = useState('');
  const [editAssignmentId, setEditAssignmentId] = useState('');
  const [editAssignmentTitle, setEditAssignmentTitle] = useState('');
  const [settings, setSettings] = useState<AppSettings | null>(null);
  const [showSettings, setShowSettings] = useState(false);
  const [settingsDraft, setSettingsDraft] = useState<AppSettings | null>(null);
  const [showApiKey, setShowApiKey] = useState(false);

  useEffect(() => {
    const stored = localStorage.getItem('theme');
    const prefersDark = window.matchMedia('(prefers-color-scheme: dark)').matches;
    const isDark = stored === 'dark' || (!stored && prefersDark);
    setDark(isDark);
  }, []);

  useEffect(() => {
    document.documentElement.classList.toggle('dark', dark);
    localStorage.setItem('theme', dark ? 'dark' : 'light');
  }, [dark]);

  useEffect(() => {
    void refreshCourses();
  }, []);

  useEffect(() => {
    if (!selectedAssignmentId) {
      setAssignment(null);
      setPairs([]);
      setSelectedPair(null);
      return;
    }
    void refreshAssignment(selectedAssignmentId);
    void refreshPairs(selectedAssignmentId);
  }, [selectedAssignmentId]);

  const selectedCourse = useMemo(
    () => courses.find((course) => course.id === selectedCourseId),
    [courses, selectedCourseId],
  );

  async function refreshCourses() {
    const data = await apiGet<Course[]>('/api/courses');
    setCourses(data);
    if (!selectedCourseId && data.length > 0) {
      setSelectedCourseId(data[0].id);
      const detailed = await apiGet<Course>(`/api/courses/${data[0].id}`);
      setCourses((previous) => previous.map((course) => (course.id === detailed.id ? detailed : course)));
    }
  }

  async function refreshSelectedCourse() {
    if (!selectedCourseId) return;
    const detailed = await apiGet<Course>(`/api/courses/${selectedCourseId}`);
    setCourses((previous) => previous.map((course) => (course.id === detailed.id ? detailed : course)));
  }

  async function refreshAssignment(assignmentId: string) {
    const data = await apiGet<Assignment>(`/api/assignments/${assignmentId}`);
    setAssignment(data);
  }

  async function refreshPairs(assignmentId: string) {
    const data = await apiGet<Pair[]>(`/api/assignments/${assignmentId}/pairs`);
    setPairs(data);
  }

  async function runAction(action: () => Promise<void>) {
    setBusy(true);
    setError('');
    try {
      await action();
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : 'Beklenmeyen hata oluştu.');
    } finally {
      setBusy(false);
    }
  }

  async function createCourse(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    await runAction(async () => {
      const course = await apiJson<Course>('/api/courses', 'POST', { name: courseName });
      setCourseName('');
      setShowCourseInput(false);
      setSelectedCourseId(course.id);
      await refreshCourses();
      setMessage('Ders oluşturuldu.');
    });
  }

  async function createAssignment(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selectedCourseId) return;
    await runAction(async () => {
      const created = await apiJson<Assignment>(`/api/courses/${selectedCourseId}/assignments`, 'POST', {
        title: assignmentTitle,
      });
      setAssignmentTitle('');
      setShowAssignmentInput(false);
      setSelectedAssignmentId(created.id);
      await refreshSelectedCourse();
      setMessage('Ödev oluşturuldu.');
    });
  }

  async function deleteCourse(courseId: string, event: React.MouseEvent) {
    event.stopPropagation();
    await runAction(async () => {
      await apiJson(`/api/courses/${courseId}`, 'DELETE');
      if (selectedCourseId === courseId) {
        setSelectedCourseId('');
        setSelectedAssignmentId('');
        setAssignment(null);
        setPairs([]);
        setSelectedPair(null);
      }
      await refreshCourses();
      setMessage('Ders silindi.');
    });
  }

  async function deleteAssignment(assignmentId: string, event: React.MouseEvent) {
    event.stopPropagation();
    await runAction(async () => {
      await apiJson(`/api/assignments/${assignmentId}`, 'DELETE');
      if (selectedAssignmentId === assignmentId) {
        setSelectedAssignmentId('');
        setAssignment(null);
        setPairs([]);
        setSelectedPair(null);
      }
      await refreshSelectedCourse();
      setMessage('Ödev silindi.');
    });
  }

  async function deleteSubmission(submissionId: string) {
    await runAction(async () => {
      await apiJson(`/api/submissions/${submissionId}`, 'DELETE');
      if (selectedAssignmentId) {
        await refreshAssignment(selectedAssignmentId);
        await refreshSelectedCourse();
      }
      setMessage('Dosya silindi.');
    });
  }

  async function renameCourse(courseId: string) {
    if (!editCourseName.trim()) return;
    await runAction(async () => {
      await apiJson<Course>(`/api/courses/${courseId}`, 'PATCH', { name: editCourseName });
      setEditCourseId('');
      setEditCourseName('');
      await refreshCourses();
      setMessage('Ders adı güncellendi.');
    });
  }

  async function renameAssignment(assignmentId: string) {
    if (!editAssignmentTitle.trim()) return;
    await runAction(async () => {
      await apiJson<Assignment>(`/api/assignments/${assignmentId}`, 'PATCH', { title: editAssignmentTitle });
      setEditAssignmentId('');
      setEditAssignmentTitle('');
      if (selectedAssignmentId === assignmentId) await refreshAssignment(assignmentId);
      await refreshSelectedCourse();
      setMessage('Ödev adı güncellendi.');
    });
  }

  async function uploadFiles(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selectedAssignmentId || !files || files.length === 0) return;
    await runAction(async () => {
      const form = new FormData();
      Array.from(files).forEach((file) => form.append('files', file));
      await apiForm(`/api/assignments/${selectedAssignmentId}/submissions`, form);
      setFiles(null);
      await refreshAssignment(selectedAssignmentId);
      await refreshSelectedCourse();
      setMessage('Dosyalar yüklendi ve MinHash imzaları hazırlandı.');
    });
  }

  async function analyze() {
    if (!selectedAssignmentId) return;
    await runAction(async () => {
      await apiJson(`/api/assignments/${selectedAssignmentId}/analyze`, 'POST');
      setMessage('Analiz başlatıldı.');
      await pollStatus(selectedAssignmentId);
      await refreshAssignment(selectedAssignmentId);
      await refreshPairs(selectedAssignmentId);
      await refreshSelectedCourse();
      setMessage('Analiz tamamlandı.');
    });
  }

  async function pollStatus(assignmentId: string) {
    for (let index = 0; index < 30; index += 1) {
      const status = await apiGet<{ status: string; progress: number }>(`/api/assignments/${assignmentId}/status`);
      setAssignment((current) => (current ? { ...current, status: status.status, progress: status.progress } : current));
      if (status.status === 'completed' || status.status === 'failed') return;
      await new Promise((resolve) => setTimeout(resolve, 800));
    }
  }

  async function openPair(pairId: string) {
    await runAction(async () => {
      const detail = await apiGet<PairDetail>(`/api/pairs/${pairId}`);
      setSelectedPair(detail);
      setMessage('Eşleşme detayı açıldı.');
    });
  }

  async function updatePair(pairId: string, patch: Partial<Pair>) {
    await runAction(async () => {
      await apiJson<Pair>(`/api/pairs/${pairId}`, 'PATCH', patch);
      if (selectedAssignmentId) await refreshPairs(selectedAssignmentId);
      if (selectedPair?.id === pairId) {
        setSelectedPair({ ...selectedPair, ...patch });
      }
    });
  }

  async function loadSettings() {
    await runAction(async () => {
      const data = await apiGet<AppSettings>('/api/settings');
      setSettings(data);
      setSettingsDraft(structuredClone(data));
      setShowSettings(true);
    });
  }

  async function saveSettings() {
    if (!settingsDraft) return;
    await runAction(async () => {
      const updated = await apiJson<AppSettings>('/api/settings', 'PUT', settingsDraft);
      setSettings(updated);
      setSettingsDraft(structuredClone(updated));
      setMessage('Ayarlar kaydedildi.');
    });
  }

  function updateSettingsDraft(section: string, key: string, value: unknown) {
    setSettingsDraft((prev) => {
      if (!prev) return prev;
      return { ...prev, [section]: { ...(prev as Record<string, unknown>)[section] as Record<string, unknown>, [key]: value } };
    });
  }

  return (
    <main className="min-h-screen bg-paper text-ink dark:bg-surface-dark dark:text-text-primary-dark">
      <nav className="sticky top-0 z-20 border-b border-ink/15 bg-paper/95 px-5 py-2.5 backdrop-blur lg:px-8 dark:border-text-primary-dark/15 dark:bg-surface-dark/95">
        <div className="mx-auto flex max-w-[1800px] items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <div className="flex h-8 w-8 items-center justify-center bg-ink text-paper dark:bg-text-primary-dark dark:text-surface-dark">
              <Search className="h-4 w-4" />
            </div>
            <div>
              <h1 className="text-lg font-bold leading-tight tracking-[-0.04em]">Kopya Tespit</h1>
              <p className="text-[10px] uppercase tracking-[0.2em] text-moss dark:text-brass">Local-first</p>
            </div>
          </div>
          <div className="hidden min-w-0 flex-1 text-sm text-ink/60 md:block dark:text-text-primary-dark/50">
            {selectedCourse?.name ?? 'Ders seçilmedi'} {assignment ? `· ${assignment.title}` : ''}
          </div>
          <div className="flex shrink-0 items-center gap-2">
            <button
              className="border border-ink/20 px-2 py-1.5 hover:bg-ink hover:text-paper dark:border-text-primary-dark/20 dark:hover:bg-text-primary-dark dark:hover:text-surface-dark"
              onClick={() => setDark((v) => !v)}
              title="Tema değiştir"
            >
              {dark ? <Sun className="h-3.5 w-3.5" /> : <Moon className="h-3.5 w-3.5" />}
            </button>
            <button
              className="border border-ink/20 px-3 py-1.5 text-xs hover:bg-ink hover:text-paper dark:border-text-primary-dark/20 dark:hover:bg-text-primary-dark dark:hover:text-surface-dark"
              onClick={() => void refreshCourses()}
            >
              <RefreshCw className="mr-1 inline h-3 w-3" />
              Yenile
            </button>
            <a className="bg-ink px-3 py-1.5 text-xs text-paper dark:bg-text-primary-dark dark:text-surface-dark" href="/api/health">
              Health
            </a>
          </div>
        </div>
      </nav>

      <div className="mx-auto grid max-w-[1800px] gap-0 lg:grid-cols-[16rem_1fr]">
        <aside className="border-b border-ink/15 bg-parchment/40 p-3 lg:sticky lg:top-[57px] lg:h-[calc(100vh-57px)] lg:overflow-y-auto lg:border-b-0 lg:border-r dark:border-text-primary-dark/15 dark:bg-panel-dark/40">
          <section className="space-y-4">
            <div>
              <div className="mb-1.5 flex items-center justify-between">
                <h2 className="text-[10px] font-bold uppercase tracking-[0.2em] text-moss dark:text-brass">Dersler</h2>
                <button
                  className="flex h-5 w-5 items-center justify-center border border-ink/20 text-ink/70 hover:bg-ink hover:text-paper dark:border-text-primary-dark/20 dark:text-text-primary-dark/70 dark:hover:bg-text-primary-dark dark:hover:text-surface-dark"
                  onClick={() => setShowCourseInput((v) => !v)}
                  title="Yeni ders"
                >
                  {showCourseInput ? <X className="h-3 w-3" /> : <Plus className="h-3 w-3" />}
                </button>
              </div>
              {showCourseInput && (
                <form className="mb-2 flex gap-1.5" onSubmit={(event) => void createCourse(event)}>
                  <input
                    className="min-w-0 flex-1 border border-ink/20 bg-paper px-2 py-1 text-xs dark:border-text-primary-dark/20 dark:bg-surface-dark dark:text-text-primary-dark"
                    placeholder="Ders adı"
                    value={courseName}
                    onChange={(event) => setCourseName(event.target.value)}
                  />
                  <button
                    className="bg-ink px-2 py-1 text-xs text-paper disabled:opacity-50 dark:bg-text-primary-dark dark:text-surface-dark"
                    disabled={busy || !courseName.trim()}
                  >
                    Ekle
                  </button>
                </form>
              )}
              <div className="space-y-1">
                {courses.map((course) => (
                  <div
                    key={course.id}
                    className={`group flex items-center border text-left text-xs transition ${
                      selectedCourseId === course.id
                        ? 'border-ink bg-paper dark:border-text-primary-dark dark:bg-surface-dark'
                        : 'border-ink/10 bg-paper/50 hover:border-ink/30 dark:border-text-primary-dark/10 dark:bg-surface-dark/50 dark:hover:border-text-primary-dark/30'
                    }`}
                  >
                    {editCourseId === course.id ? (
                      <form
                        className="flex flex-1 gap-1 px-1 py-1"
                        onSubmit={(event) => {
                          event.preventDefault();
                          void renameCourse(course.id);
                        }}
                      >
                        <input
                          autoFocus
                          className="min-w-0 flex-1 border border-ink/20 bg-paper px-1 py-0.5 text-xs dark:border-text-primary-dark/20 dark:bg-surface-dark dark:text-text-primary-dark"
                          value={editCourseName}
                          onChange={(event) => setEditCourseName(event.target.value)}
                          onBlur={() => void renameCourse(course.id)}
                          onKeyDown={(event) => {
                            if (event.key === 'Escape') {
                              setEditCourseId('');
                              setEditCourseName('');
                            }
                          }}
                        />
                      </form>
                    ) : (
                      <button
                        className="flex flex-1 items-center justify-between px-2 py-1.5"
                        onClick={async () => {
                          setSelectedCourseId(course.id);
                          setSelectedAssignmentId('');
                          const detailed = await apiGet<Course>(`/api/courses/${course.id}`);
                          setCourses((previous) => previous.map((item) => (item.id === detailed.id ? detailed : item)));
                        }}
                      >
                        <span className="block truncate font-medium">{course.name}</span>
                        <span className="ml-1 shrink-0 text-[10px] text-ink/50 dark:text-text-primary-dark/50">{course.assignment_count}</span>
                      </button>
                    )}
                    <button
                      className="mr-1 hidden shrink-0 p-0.5 text-ink/30 hover:text-ember group-hover:block dark:text-text-primary-dark/30 dark:hover:text-ember"
                      onClick={(event) => {
                        event.stopPropagation();
                        setEditCourseId(course.id);
                        setEditCourseName(course.name);
                      }}
                      title="Dersi yeniden adlandır"
                    >
                      <Pencil className="h-3 w-3" />
                    </button>
                    <button
                      className="mr-1 hidden shrink-0 p-0.5 text-ink/30 hover:text-ember group-hover:block dark:text-text-primary-dark/30 dark:hover:text-ember"
                      onClick={(event) => void deleteCourse(course.id, event)}
                      title="Dersi sil"
                    >
                      <Trash2 className="h-3 w-3" />
                    </button>
                  </div>
                ))}
              </div>
            </div>

            <div>
              <div className="mb-1.5 flex items-center justify-between">
                <h2 className="text-[10px] font-bold uppercase tracking-[0.2em] text-moss dark:text-brass">Ödevler</h2>
                <button
                  className="flex h-5 w-5 items-center justify-center border border-ink/20 text-ink/70 hover:bg-ink hover:text-paper disabled:opacity-30 dark:border-text-primary-dark/20 dark:text-text-primary-dark/70 dark:hover:bg-text-primary-dark dark:hover:text-surface-dark"
                  disabled={!selectedCourseId}
                  onClick={() => setShowAssignmentInput((v) => !v)}
                  title="Yeni ödev"
                >
                  {showAssignmentInput ? <X className="h-3 w-3" /> : <Plus className="h-3 w-3" />}
                </button>
              </div>
              {showAssignmentInput && (
                <form className="mb-2 flex gap-1.5" onSubmit={(event) => void createAssignment(event)}>
                  <input
                    className="min-w-0 flex-1 border border-ink/20 bg-paper px-2 py-1 text-xs dark:border-text-primary-dark/20 dark:bg-surface-dark dark:text-text-primary-dark"
                    placeholder="Ödev başlığı"
                    value={assignmentTitle}
                    onChange={(event) => setAssignmentTitle(event.target.value)}
                  />
                  <button
                    className="bg-ink px-2 py-1 text-xs text-paper disabled:opacity-50 dark:bg-text-primary-dark dark:text-surface-dark"
                    disabled={busy || !assignmentTitle.trim() || !selectedCourseId}
                  >
                    Ekle
                  </button>
                </form>
              )}
              <div className="space-y-1">
                {(selectedCourse?.assignments ?? []).map((item) => (
                  <div
                    key={item.id}
                    className={`group flex items-center border text-left text-xs transition ${
                      selectedAssignmentId === item.id
                        ? 'border-ember bg-paper dark:border-ember/70 dark:bg-surface-dark'
                        : 'border-ink/10 bg-paper/50 hover:border-ink/30 dark:border-text-primary-dark/10 dark:bg-surface-dark/50 dark:hover:border-text-primary-dark/30'
                    }`}
                  >
                    {editAssignmentId === item.id ? (
                      <form
                        className="flex flex-1 gap-1 px-1 py-1"
                        onSubmit={(event) => {
                          event.preventDefault();
                          void renameAssignment(item.id);
                        }}
                      >
                        <input
                          autoFocus
                          className="min-w-0 flex-1 border border-ink/20 bg-paper px-1 py-0.5 text-xs dark:border-text-primary-dark/20 dark:bg-surface-dark dark:text-text-primary-dark"
                          value={editAssignmentTitle}
                          onChange={(event) => setEditAssignmentTitle(event.target.value)}
                          onBlur={() => void renameAssignment(item.id)}
                          onKeyDown={(event) => {
                            if (event.key === 'Escape') {
                              setEditAssignmentId('');
                              setEditAssignmentTitle('');
                            }
                          }}
                        />
                      </form>
                    ) : (
                      <button
                        className="flex flex-1 flex-col px-2 py-1.5"
                        onClick={() => setSelectedAssignmentId(item.id)}
                      >
                        <span className="block truncate font-medium">{item.title}</span>
                        <span className="text-[10px] text-ink/50 dark:text-text-primary-dark/50">
                          {item.submission_count} dosya · {item.pair_count} çift · {item.status}
                        </span>
                      </button>
                    )}
                    <button
                      className="mr-1 hidden shrink-0 p-0.5 text-ink/30 hover:text-ember group-hover:block dark:text-text-primary-dark/30 dark:hover:text-ember"
                      onClick={(event) => {
                        event.stopPropagation();
                        setEditAssignmentId(item.id);
                        setEditAssignmentTitle(item.title);
                      }}
                      title="Ödevi yeniden adlandır"
                    >
                      <Pencil className="h-3 w-3" />
                    </button>
                    <button
                      className="mr-1 hidden shrink-0 p-0.5 text-ink/30 hover:text-ember group-hover:block dark:text-text-primary-dark/30 dark:hover:text-ember"
                      onClick={(event) => void deleteAssignment(item.id, event)}
                      title="Ödevi sil"
                    >
                      <Trash2 className="h-3 w-3" />
                    </button>
                  </div>
                ))}
              </div>
            </div>
          </section>
        </aside>

        <section className="min-w-0 p-4 lg:p-6">
          {(error || message) && (
            <div
              className={`mb-4 border px-3 py-2 text-sm ${
                error
                  ? 'border-ember bg-ember/10 dark:border-ember/60 dark:bg-ember/15'
                  : 'border-moss/30 bg-moss/10 dark:border-moss/50 dark:bg-moss/15'
              }`}
            >
              {error ? <AlertTriangle className="mr-2 inline h-4 w-4" /> : <CheckCircle2 className="mr-2 inline h-4 w-4" />}
              {error || message}
            </div>
          )}

          <div className="grid gap-4 xl:grid-cols-[minmax(0,1fr)_minmax(24rem,0.9fr)]">
            <section className="space-y-4">
              <Panel title="Dosya yükle ve analiz et">
                {!assignment ? (
                  <EmptyState text="Devam etmek için sol menüden bir ders ve ödev seç." />
                ) : (
                  <div className="space-y-4">
                    <div className="grid gap-2 md:grid-cols-4">
                      <Metric label="Durum" value={assignment.status} />
                      <Metric label="İlerleme" value={`${Math.round(assignment.progress * 100)}%`} />
                      <Metric label="Dosya" value={String(assignment.submission_count)} />
                      <Metric label="Çift" value={String(assignment.pair_count)} />
                    </div>
                    {assignment.status === 'analyzing' && (
                      <div className="h-1.5 w-full overflow-hidden border border-ink/10 bg-parchment/60 dark:border-text-primary-dark/10 dark:bg-panel-dark/60">
                        <div
                          className="h-full bg-ember transition-all duration-500 dark:bg-ember/80"
                          style={{ width: `${Math.round(assignment.progress * 100)}%` }}
                        />
                      </div>
                    )}
                    <form className="grid gap-2 md:grid-cols-[1fr_auto]" onSubmit={(event) => void uploadFiles(event)}>
                      <input
                        className="border border-dashed border-ink/30 bg-paper px-3 py-3 text-sm dark:border-text-primary-dark/30 dark:bg-surface-dark dark:text-text-primary-dark"
                        type="file"
                        accept=".docx,.pdf"
                        multiple
                        onChange={(event: ChangeEvent<HTMLInputElement>) => setFiles(event.target.files)}
                      />
                      <button
                        className="bg-moss px-4 py-3 text-sm text-paper disabled:opacity-50 dark:bg-moss/70 dark:text-text-primary-dark"
                        disabled={busy || !files?.length}
                      >
                        <FileUp className="mr-2 inline h-4 w-4" />
                        Yükle
                      </button>
                    </form>
                    <button
                      className="w-full bg-ember px-4 py-3 text-base font-bold text-paper disabled:opacity-50 dark:bg-ember/80 dark:text-text-primary-dark"
                      disabled={busy || assignment.submission_count < 2}
                      onClick={() => void analyze()}
                    >
                      <Search className="mr-2 inline h-4 w-4" />
                      Analizi başlat
                    </button>
                    <div className="grid gap-2 md:grid-cols-2">
                      {(assignment.submissions ?? []).map((submission) => (
                        <div
                          key={submission.id}
                          className="group flex items-center justify-between border border-ink/10 bg-paper px-3 py-2 text-sm dark:border-text-primary-dark/10 dark:bg-surface-dark"
                        >
                          <div className="min-w-0">
                            <strong className="text-sm">{submission.student_name}</strong>
                            <span className="block truncate text-xs text-ink/60 dark:text-text-primary-dark/50">{submission.filename}</span>
                          </div>
                          <button
                            className="hidden shrink-0 p-1 text-ink/30 hover:text-ember group-hover:block dark:text-text-primary-dark/30 dark:hover:text-ember"
                            onClick={() => void deleteSubmission(submission.id)}
                            title="Dosyayı sil"
                          >
                            <Trash2 className="h-3.5 w-3.5" />
                          </button>
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </Panel>

              <Panel title="Şüpheli çiftler">
                {pairs.length === 0 ? (
                  <EmptyState text="Analiz tamamlanınca şüpheli çiftler burada listelenir." />
                ) : (
                  <div className="space-y-2">
                    {pairs.map((pair) => (
                      <div
                        key={pair.id}
                        className="grid gap-2 border border-ink/10 bg-paper p-3 md:grid-cols-[1fr_auto] dark:border-text-primary-dark/10 dark:bg-surface-dark"
                      >
                        <div>
                          <strong className="text-sm">
                            {pair.submission_a_name} ↔ {pair.submission_b_name}
                          </strong>
                          <p className="mt-0.5 text-xs text-ink/60 dark:text-text-primary-dark/50">
                            MinHash: {formatScore(pair.minhash_score)}
                            {pair.embedding_score !== null ? ` · Embed: ${formatScore(pair.embedding_score)}` : ''}
                            {pair.llm_category ? ` · ${pair.llm_category}` : ''}
                            {' · '}Pasaj: {pair.matched_spans.length}
                          </p>
                        </div>
                        <div className="flex gap-2">
                          <button
                            className="border border-ink/20 px-2.5 py-1.5 text-xs hover:bg-ink/5 dark:border-text-primary-dark/20 dark:hover:bg-text-primary-dark/10"
                            onClick={() => void openPair(pair.id)}
                          >
                            İncele
                          </button>
                          <button
                            className="bg-ink px-2.5 py-1.5 text-xs text-paper dark:bg-text-primary-dark dark:text-surface-dark"
                            onClick={() => void updatePair(pair.id, { flagged: !pair.flagged })}
                          >
                            <Flag className="inline h-3 w-3" /> {pair.flagged ? 'Flagli' : 'Flag'}
                          </button>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </Panel>
            </section>

            <section className="space-y-4">
              <Panel title="Karşılaştırma">
                {!selectedPair ? (
                  <EmptyState text="Bir eşleşmeyi incele butonuyla aç." />
                ) : (
                  <div className="space-y-3">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div>
                        <strong className="text-sm">
                          {selectedPair.submission_a_name} ↔ {selectedPair.submission_b_name}
                        </strong>
                        <p className="text-xs text-ink/60 dark:text-text-primary-dark/50">
                          MinHash: {formatScore(selectedPair.minhash_score)}
                          {selectedPair.embedding_score !== null ? ` · Embed: ${formatScore(selectedPair.embedding_score)}` : ''}
                        </p>
                        {selectedPair.llm_category && (
                          <div className="mt-2 border border-brass/30 bg-brass/10 px-2 py-1.5 text-xs dark:border-brass/20 dark:bg-brass/15">
                            <strong>AI Değerlendirmesi:</strong>{' '}
                            <span className="font-medium">{llmCategoryLabel(selectedPair.llm_category)}</span>
                            {selectedPair.llm_confidence !== null && (
                              <span className="ml-2">(%{Math.round(selectedPair.llm_confidence * 100)} güven)</span>
                            )}
                            {selectedPair.llm_explanation && (
                              <p className="mt-1 text-ink/70 dark:text-text-primary-dark/60">{selectedPair.llm_explanation}</p>
                            )}
                          </div>
                        )}
                      </div>
                      <button
                        className="border border-ink/20 px-2.5 py-1.5 text-xs hover:bg-ink/5 dark:border-text-primary-dark/20 dark:hover:bg-text-primary-dark/10"
                        onClick={() => void updatePair(selectedPair.id, { reviewed: true })}
                      >
                        İncelendi
                      </button>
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

              <Panel title="Ayarlar">
                {!showSettings ? (
                  <button
                    className="flex w-full items-center gap-3 border border-dashed border-ink/20 bg-parchment/40 p-4 text-sm text-ink/60 hover:border-ink/30 dark:border-text-primary-dark/20 dark:bg-panel-dark/40 dark:text-text-primary-dark/50 dark:hover:border-text-primary-dark/40"
                    onClick={() => void loadSettings()}
                  >
                    <Settings className="h-4 w-4" />
                    AI sağlayıcı ve embedding ayarlarını düzenlemek için tıklayın.
                  </button>
                ) : (
                  <div className="space-y-4">
                    <div className="space-y-3">
                      <h3 className="text-xs font-bold uppercase tracking-[0.15em] text-moss dark:text-brass">LLM Sağlayıcı</h3>
                      <label className="block">
                        <span className="text-[10px] uppercase tracking-[0.12em] text-ink/50 dark:text-text-primary-dark/50">Model</span>
                        <input
                          className="mt-0.5 w-full border border-ink/20 bg-paper px-2 py-1.5 text-xs dark:border-text-primary-dark/20 dark:bg-surface-dark dark:text-text-primary-dark"
                          value={settingsDraft?.llm.model ?? ''}
                          onChange={(event) => updateSettingsDraft('llm', 'model', event.target.value)}
                        />
                      </label>
                      <label className="block">
                        <span className="text-[10px] uppercase tracking-[0.12em] text-ink/50 dark:text-text-primary-dark/50">API Key</span>
                        <div className="mt-0.5 flex gap-1.5">
                          <input
                            className="min-w-0 flex-1 border border-ink/20 bg-paper px-2 py-1.5 text-xs dark:border-text-primary-dark/20 dark:bg-surface-dark dark:text-text-primary-dark"
                            type={showApiKey ? 'text' : 'password'}
                            value={
                              settingsDraft?.llm.api_key
                                ? (settings?.llm.api_key?.startsWith('****') || settings?.llm.api_key?.endsWith('...')
                                  ? ''
                                  : settingsDraft.llm.api_key)
                                : ''
                            }
                            placeholder="sk-..."
                            onChange={(event) => updateSettingsDraft('llm', 'api_key', event.target.value || null)}
                          />
                          <button
                            className="border border-ink/20 px-2 py-1.5 text-[10px] dark:border-text-primary-dark/20"
                            onClick={() => setShowApiKey((v) => !v)}
                          >
                            {showApiKey ? 'Gizle' : 'Göster'}
                          </button>
                        </div>
                      </label>
                      <label className="block">
                        <span className="text-[10px] uppercase tracking-[0.12em] text-ink/50 dark:text-text-primary-dark/50">
                          Max Token · Temperature
                        </span>
                        <div className="mt-0.5 flex gap-1.5">
                          <input
                            className="w-24 border border-ink/20 bg-paper px-2 py-1.5 text-xs dark:border-text-primary-dark/20 dark:bg-surface-dark dark:text-text-primary-dark"
                            type="number"
                            value={settingsDraft?.llm.max_tokens ?? 1000}
                            onChange={(event) => updateSettingsDraft('llm', 'max_tokens', Number(event.target.value))}
                          />
                          <input
                            className="w-20 border border-ink/20 bg-paper px-2 py-1.5 text-xs dark:border-text-primary-dark/20 dark:bg-surface-dark dark:text-text-primary-dark"
                            type="number"
                            step="0.1"
                            min="0"
                            max="1"
                            value={settingsDraft?.llm.temperature ?? 0}
                            onChange={(event) => updateSettingsDraft('llm', 'temperature', Number(event.target.value))}
                          />
                        </div>
                      </label>
                    </div>

                    <div className="space-y-3">
                      <h3 className="text-xs font-bold uppercase tracking-[0.15em] text-moss dark:text-brass">Embedding</h3>
                      <label className="block">
                        <span className="text-[10px] uppercase tracking-[0.12em] text-ink/50 dark:text-text-primary-dark/50">Mod</span>
                        <select
                          className="mt-0.5 w-full border border-ink/20 bg-paper px-2 py-1.5 text-xs dark:border-text-primary-dark/20 dark:bg-surface-dark dark:text-text-primary-dark"
                          value={settingsDraft?.embedding.mode ?? 'local'}
                          onChange={(event) => updateSettingsDraft('embedding', 'mode', event.target.value)}
                        >
                          <option value="local">Yerel (sentence-transformers)</option>
                          <option value="api">API (LiteLLM)</option>
                        </select>
                      </label>
                      <label className="block">
                        <span className="text-[10px] uppercase tracking-[0.12em] text-ink/50 dark:text-text-primary-dark/50">Yerel Model</span>
                        <input
                          className="mt-0.5 w-full border border-ink/20 bg-paper px-2 py-1.5 text-xs dark:border-text-primary-dark/20 dark:bg-surface-dark dark:text-text-primary-dark"
                          value={settingsDraft?.embedding.local_model ?? ''}
                          onChange={(event) => updateSettingsDraft('embedding', 'local_model', event.target.value)}
                        />
                      </label>
                      <label className="block">
                        <span className="text-[10px] uppercase tracking-[0.12em] text-ink/50 dark:text-text-primary-dark/50">API Model</span>
                        <input
                          className="mt-0.5 w-full border border-ink/20 bg-paper px-2 py-1.5 text-xs dark:border-text-primary-dark/20 dark:bg-surface-dark dark:text-text-primary-dark"
                          value={settingsDraft?.embedding.api_model ?? ''}
                          onChange={(event) => updateSettingsDraft('embedding', 'api_model', event.target.value)}
                        />
                      </label>
                    </div>

                    <div className="space-y-3">
                      <h3 className="text-xs font-bold uppercase tracking-[0.15em] text-moss dark:text-brass">Eşik Değerleri</h3>
                      <div className="grid gap-2 md:grid-cols-2">
                        {([
                          ['minhash_jaccard', 'MinHash Jaccard', 0, 1, 0.05],
                          ['embedding_cosine', 'Embedding Cosine', 0, 1, 0.05],
                          ['llm_trigger_minhash', 'LLM Tetik (MinHash)', 0, 1, 0.05],
                          ['llm_trigger_embedding', 'LLM Tetik (Embed)', 0, 1, 0.05],
                        ] as const).map(([key, label, min, max, step]) => (
                          <label key={key} className="block">
                            <span className="text-[10px] uppercase tracking-[0.12em] text-ink/50 dark:text-text-primary-dark/50">{label}</span>
                            <input
                              className="mt-0.5 w-full border border-ink/20 bg-paper px-2 py-1.5 text-xs dark:border-text-primary-dark/20 dark:bg-surface-dark dark:text-text-primary-dark"
                              type="number"
                              step={step}
                              min={min}
                              max={max}
                              value={settingsDraft?.thresholds?.[key] ?? 0}
                              onChange={(event) => updateSettingsDraft('thresholds', key, Number(event.target.value))}
                            />
                          </label>
                        ))}
                      </div>
                    </div>

                    <div className="flex gap-2">
                      <button
                        className="flex-1 bg-ink px-3 py-2 text-xs text-paper disabled:opacity-50 dark:bg-text-primary-dark dark:text-surface-dark"
                        disabled={busy}
                        onClick={() => void saveSettings()}
                      >
                        Kaydet
                      </button>
                      <button
                        className="border border-ink/20 px-3 py-2 text-xs hover:bg-ink/5 dark:border-text-primary-dark/20 dark:hover:bg-text-primary-dark/10"
                        onClick={() => {
                          setShowSettings(false);
                          setSettings(null);
                          setSettingsDraft(null);
                        }}
                      >
                        Kapat
                      </button>
                    </div>
                  </div>
                )}
              </Panel>
            </section>
          </div>
        </section>
      </div>
    </main>
  );
}

function Panel({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className="border border-ink/15 bg-paper/80 p-4 shadow-sm dark:border-text-primary-dark/15 dark:bg-surface-dark/80">
      <h2 className="mb-3 text-base font-bold tracking-[-0.02em]">{title}</h2>
      {children}
    </section>
  );
}

function Metric({ label, value }: { label: string; value: string }) {
  return (
    <div className="border border-ink/10 bg-parchment/60 p-3 dark:border-text-primary-dark/10 dark:bg-panel-dark/60">
      <span className="text-[10px] uppercase tracking-[0.18em] text-moss dark:text-brass">{label}</span>
      <strong className="mt-1 block text-xl">{value}</strong>
    </div>
  );
}

function EmptyState({ text }: { text: string }) {
  return (
    <div className="border border-dashed border-ink/20 bg-parchment/40 p-5 text-sm text-ink/60 dark:border-text-primary-dark/20 dark:bg-panel-dark/40 dark:text-text-primary-dark/50">
      {text}
    </div>
  );
}

function TextBox({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <article className="max-h-[28rem] overflow-auto border border-ink/10 bg-parchment/40 p-3 dark:border-text-primary-dark/10 dark:bg-panel-dark/40">
      <h3 className="mb-2 text-sm font-bold">{title}</h3>
      <div className="whitespace-pre-wrap text-xs leading-6">{children}</div>
    </article>
  );
}

function formatScore(score: number | null) {
  return score === null ? '-' : `${Math.round(score * 100)}%`;
}

function llmCategoryLabel(category: string) {
  const labels: Record<string, string> = {
    kelime_kopya: 'Kelime kopyası',
    paraphrase: 'Paraphrase',
    ortak_kaynak: 'Ortak kaynak',
    rastlanti: 'Rastlantı',
  };
  return labels[category] ?? category;
}

function renderHighlighted(text: string, spans: Span[], side: 'a' | 'b') {
  const ranges = spans
    .map((span) => ({
      start: side === 'a' ? span.a_start : span.b_start,
      end: side === 'a' ? span.a_end : span.b_end,
    }))
    .filter((range) => range.start >= 0 && range.end > range.start)
    .sort((left, right) => left.start - right.start);

  const merged: Array<{ start: number; end: number }> = [];
  for (const range of ranges) {
    const last = merged[merged.length - 1];
    if (!last || range.start > last.end) {
      merged.push({ ...range });
    } else {
      last.end = Math.max(last.end, range.end);
    }
  }

  const parts: React.ReactNode[] = [];
  let cursor = 0;
  merged.forEach((range, index) => {
    if (range.start > cursor) {
      parts.push(<span key={`plain-${index}`}>{text.slice(cursor, range.start)}</span>);
    }
    parts.push(
      <mark key={`mark-${index}`} className="bg-brass/50 px-1 text-ink dark:bg-brass/30 dark:text-text-primary-dark">
        {text.slice(range.start, range.end)}
      </mark>,
    );
    cursor = range.end;
  });
  if (cursor < text.length) {
    parts.push(<span key="plain-last">{text.slice(cursor)}</span>);
  }
  return parts;
}
