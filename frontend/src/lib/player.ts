// Small helpers for the audio player and for reading text aloud.

/** Text direction from content: Arabic letters -> rtl, otherwise ltr. */
export function textLanguage(text: string): "ar" | "en" {
  const arabic = (text.match(/[؀-ۿ]/g) ?? []).length;
  const latin = (text.match(/[A-Za-z]/g) ?? []).length;
  return arabic >= latin && arabic > 0 ? "ar" : "en";
}

export function canSpeak(): boolean {
  return typeof window !== "undefined" && "speechSynthesis" in window;
}

/**
 * Read text aloud with the browser's built-in speech synthesis (free, offline
 * on most systems). Citation markers like [1] are removed first.
 * Returns false when the browser has no speech support.
 */
export function speak(text: string, onEnd: () => void): boolean {
  if (!canSpeak()) return false;
  const synth = window.speechSynthesis;
  synth.cancel();

  const clean = text.replace(/\[\d+\]/g, "").trim();
  const language = textLanguage(clean);
  const utterance = new SpeechSynthesisUtterance(clean);
  utterance.lang = language === "ar" ? "ar-SA" : "en-US";

  // Prefer an installed voice for that language, if the system has one.
  const voice = synth.getVoices().find((v) => v.lang.toLowerCase().startsWith(language));
  if (voice) utterance.voice = voice;

  utterance.onend = onEnd;
  utterance.onerror = onEnd;
  synth.speak(utterance);
  return true;
}

export function stopSpeaking(): void {
  if (canSpeak()) window.speechSynthesis.cancel();
}
