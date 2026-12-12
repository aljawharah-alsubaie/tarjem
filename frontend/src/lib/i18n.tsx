"use client";

// Arabic / English interface.
//
// Every visible text lives in the dictionary below, under the same key in
// both languages. Components call t("key") instead of writing text directly,
// so switching language re-renders the whole app in the other language and
// flips the page direction (right-to-left for Arabic, left-to-right for English).

import { createContext, ReactNode, useCallback, useContext, useEffect, useState } from "react";

export type Locale = "ar" | "en";

const STORAGE_KEY = "tarjem_locale";

const dictionary = {
  ar: {
    brand: "ترجِم",
    switchLanguage: "English",
    myRecordings: "تسجيلاتي",
    logout: "تسجيل الخروج",
    login: "تسجيل الدخول",
    loading: "جاري التحميل...",

    loginTitle: "تسجيل الدخول",
    registerTitle: "حساب جديد",
    tagline: "ارفع تسجيلك، واحصل على نص وملخص، واسأل عن أي شي انقال فيه.",
    email: "البريد الإلكتروني",
    password: "كلمة المرور",
    passwordHint: "ثمانية أحرف على الأقل.",
    wait: "لحظة...",
    loginButton: "دخول",
    registerButton: "إنشاء الحساب",
    noAccount: "ما عندي حساب",
    haveAccount: "عندي حساب",
    wrongCredentials: "البريد أو كلمة المرور غير صحيحة",
    emailTaken: "هذا البريد مسجّل من قبل",

    uploadTitle: "رفع تسجيل جديد",
    dropHere: "اسحب الملف هنا أو اضغط للاختيار",
    dropHint: "صوت أو فيديو، حتى {mb} ميجا",
    fileTooLarge: "الملف أكبر من {mb} ميجا",
    titleLabel: "العنوان",
    languageLabel: "لغة التسجيل",
    languageAuto: "اكتشاف تلقائي",
    languageAr: "العربية",
    languageEn: "الإنجليزية",
    uploading: "جاري الرفع...",
    startTranscription: "ابدأ التفريغ",

    allRecordings: "كل التسجيلات",
    emptyList: "ما فيه تسجيلات للحين. ارفع أول تسجيل من فوق.",
    duration: "المدة {time}",
    modelName: "النموذج {name}",
    recordingLanguage: "اللغة: {language}",

    status_queued: "في الانتظار",
    status_processing: "جاري المعالجة",
    status_completed: "مكتمل",
    status_failed: "فشل",
    stage_waiting: "في الطابور",
    stage_transcribing: "تفريغ الصوت",
    stage_indexing: "تجهيز البحث",
    stage_summarizing: "كتابة الملخص",
    stage_done: "انتهى",

    failedPrefix: "فشلت المعالجة:",
    retry: "إعادة المحاولة",
    downloadText: "تنزيل النص",
    downloadSrt: "تنزيل ملف الترجمة",
    delete: "حذف",
    confirmDelete: "حذف التسجيل وكل ما يتعلق به؟",
    tabTranscript: "النص",
    tabSummary: "الملخص",
    tabAsk: "اسأل التسجيل",
    noSummary: "ما فيه ملخص.",
    keyPoints: "أهم النقاط",
    noSpeech: "ما فيه كلام في هذا التسجيل.",
    playFromHere: "شغّل من هنا",

    questionLabel: "سؤالك عن التسجيل",
    questionPlaceholder: "مثلاً: وش اتفقوا عليه بخصوص موعد التسليم؟",
    asking: "يدوّر على الإجابة...",
    ask: "اسأل",
    sourcesLabel: "من التسجيل نفسه:",
    playClip: "اسمع هذا الجزء",
    continueFromHere: "كمّل من هنا",
    readAloud: "اقرأ الجواب",
    stopReading: "إيقاف القراءة",
    ttsUnavailable: "المتصفح ما يدعم القراءة الصوتية",
    answeredBy: "المجيب: {name}",

    error_401: "انتهت الجلسة، سجّل الدخول من جديد",
    error_404: "غير موجود",
    error_409: "ما يمدي الحين، الحالة ما تسمح",
    error_413: "الملف كبير جداً",
    error_415: "نوع الملف غير مدعوم",
    error_422: "البيانات المدخلة غير صحيحة",
    error_429: "طلبات كثيرة، انتظر شوي وجرب",
    error_network: "تعذر الاتصال بالخادم",
    error_generic: "صار خطأ ({status})",
  },
  en: {
    brand: "Tarjem",
    switchLanguage: "العربية",
    myRecordings: "My recordings",
    logout: "Log out",
    login: "Log in",
    loading: "Loading...",

    loginTitle: "Log in",
    registerTitle: "Create account",
    tagline: "Upload a recording, get a transcript and a summary, and ask about anything said in it.",
    email: "Email",
    password: "Password",
    passwordHint: "At least eight characters.",
    wait: "One moment...",
    loginButton: "Log in",
    registerButton: "Create account",
    noAccount: "I don't have an account",
    haveAccount: "I have an account",
    wrongCredentials: "Wrong email or password",
    emailTaken: "This email is already registered",

    uploadTitle: "Upload a recording",
    dropHere: "Drop the file here or click to choose",
    dropHint: "Audio or video, up to {mb} MB",
    fileTooLarge: "The file is larger than {mb} MB",
    titleLabel: "Title",
    languageLabel: "Recording language",
    languageAuto: "Detect automatically",
    languageAr: "Arabic",
    languageEn: "English",
    uploading: "Uploading...",
    startTranscription: "Start transcription",

    allRecordings: "All recordings",
    emptyList: "No recordings yet. Upload your first one above.",
    duration: "Duration {time}",
    modelName: "Model {name}",
    recordingLanguage: "Language: {language}",

    status_queued: "Queued",
    status_processing: "Processing",
    status_completed: "Completed",
    status_failed: "Failed",
    stage_waiting: "Waiting in queue",
    stage_transcribing: "Transcribing",
    stage_indexing: "Preparing search",
    stage_summarizing: "Writing summary",
    stage_done: "Done",

    failedPrefix: "Processing failed:",
    retry: "Retry",
    downloadText: "Download text",
    downloadSrt: "Download subtitles",
    delete: "Delete",
    confirmDelete: "Delete this recording and everything related to it?",
    tabTranscript: "Transcript",
    tabSummary: "Summary",
    tabAsk: "Ask the recording",
    noSummary: "No summary.",
    keyPoints: "Key points",
    noSpeech: "No speech in this recording.",
    playFromHere: "Play from here",

    questionLabel: "Your question about the recording",
    questionPlaceholder: "For example: what did they agree about the deadline?",
    asking: "Looking for the answer...",
    ask: "Ask",
    sourcesLabel: "From the recording itself:",
    playClip: "Play this part",
    continueFromHere: "Continue from here",
    readAloud: "Read the answer",
    stopReading: "Stop reading",
    ttsUnavailable: "This browser cannot read text aloud",
    answeredBy: "Answered by: {name}",

    error_401: "Your session expired, please log in again",
    error_404: "Not found",
    error_409: "Not possible right now in the current state",
    error_413: "The file is too large",
    error_415: "This file type is not supported",
    error_422: "Some of the input is not valid",
    error_429: "Too many requests, please wait a moment",
    error_network: "Cannot reach the server",
    error_generic: "Something went wrong ({status})",
  },
} as const;

export type MessageKey = keyof (typeof dictionary)["ar"];

// Compile-time check: English must have exactly the same keys as Arabic.
// If a key is missing in one language, `npm run typecheck` fails.
const _sameKeys: Record<MessageKey, string> = dictionary.en;
void _sameKeys;
type Vars = Record<string, string | number>;

interface I18nValue {
  locale: Locale;
  dir: "rtl" | "ltr";
  setLocale: (locale: Locale) => void;
  t: (key: MessageKey, vars?: Vars) => string;
  formatDate: (iso: string) => string;
}

const I18nContext = createContext<I18nValue | null>(null);

export function LanguageProvider({ children }: { children: ReactNode }) {
  const [locale, setLocaleState] = useState<Locale>("ar");

  // Read the saved choice once, in the browser.
  useEffect(() => {
    try {
      const saved = window.localStorage.getItem(STORAGE_KEY);
      if (saved === "ar" || saved === "en") setLocaleState(saved);
    } catch {
      // storage unavailable: keep Arabic
    }
  }, []);

  // Keep <html lang dir> in sync, so the browser lays out the page correctly.
  useEffect(() => {
    document.documentElement.lang = locale;
    document.documentElement.dir = locale === "ar" ? "rtl" : "ltr";
  }, [locale]);

  const setLocale = useCallback((next: Locale) => {
    setLocaleState(next);
    try {
      window.localStorage.setItem(STORAGE_KEY, next);
    } catch {
      // ignore
    }
  }, []);

  const t = useCallback(
    (key: MessageKey, vars?: Vars) => {
      let text: string = dictionary[locale][key];
      for (const [name, value] of Object.entries(vars ?? {})) {
        text = text.replace(`{${name}}`, String(value));
      }
      return text;
    },
    [locale],
  );

  const formatDate = useCallback(
    (iso: string) => new Date(iso).toLocaleString(locale === "ar" ? "ar-SA" : "en-GB"),
    [locale],
  );

  return (
    <I18nContext.Provider
      value={{ locale, dir: locale === "ar" ? "rtl" : "ltr", setLocale, t, formatDate }}
    >
      {children}
    </I18nContext.Provider>
  );
}

export function useI18n(): I18nValue {
  const value = useContext(I18nContext);
  if (!value) throw new Error("useI18n must be used inside <LanguageProvider>");
  return value;
}

/** Turn any error from the API client into a message in the current language. */
export function errorText(error: unknown, t: I18nValue["t"]): string {
  const status = (error as { status?: number })?.status;
  if (status === undefined) return t("error_network");
  const known = [401, 404, 409, 413, 415, 422, 429];
  return known.includes(status)
    ? t(`error_${status}` as MessageKey)
    : t("error_generic", { status });
}
