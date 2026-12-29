/**
 * Hilfsfunktionen für das Fortschritts-Feedback des Veröffentlichungsdialogs.
 *
 * Bewusst frei von Lit- und DOM-Abhängigkeiten, damit Upload-Anzahl,
 * Zeitformatierung und Feedback-Texte ohne Browser testbar bleiben
 * (`node --test`).
 *
 * Ehrlichkeit des Feedbacks: Der Server meldet keinen Fortschritt, deshalb
 * gibt es bewusst keine Prozentanzeige. Angezeigt werden die vergangene Zeit
 * seit dem Klick und die Upload-Anzahl aus dem Dry-Run; letztere ist eine
 * Vorschau, kein Live-Stand.
 */

const safeCount = (value) => {
  const number = Number(value);
  return Number.isFinite(number) && number > 0 ? Math.floor(number) : 0;
};

const fileWord = (count) => (count === 1 ? "Datei" : "Dateien");

/**
 * Anzahl der Dateien, die ein echter Publish voraussichtlich hochlädt:
 * ausschließlich `added` + `changed` aus den Datei-Zählungen (`result.counts`).
 * Produkt- und Bildzahlen (`result.products` / `result.images`) werden bewusst
 * nicht addiert, weil sie dieselben Dateien zusätzlich zählen würden.
 */
export const publishUploadCount = (counts) => {
  const source = counts && typeof counts === "object" ? counts : {};
  return safeCount(source.added) + safeCount(source.changed);
};

/** Vergangene Zeit als mm:ss, ab einer Stunde als hh:mm:ss. */
export const formatElapsedTime = (ms) => {
  const totalSeconds = Math.max(0, Math.floor(Number(ms) / 1000) || 0);
  const hours = Math.floor(totalSeconds / 3600);
  const minutes = Math.floor((totalSeconds % 3600) / 60);
  const seconds = totalSeconds % 60;
  const two = (value) => String(value).padStart(2, "0");
  return hours > 0
    ? `${two(hours)}:${two(minutes)}:${two(seconds)}`
    : `${two(minutes)}:${two(seconds)}`;
};

/** Sichtbare Timer-Zeile; sie ist die vergangene Zeit, nicht der Serverfortschritt. */
export const publishElapsedText = (ms) => `Vergangene Zeit: ${formatElapsedTime(ms)}`;

/** Beschriftung des Publish-Buttons während des Laufs inklusive Laufzeit. */
export const publishBusyButtonLabel = (elapsedMs) =>
  `Veröffentlichen … ${formatElapsedTime(elapsedMs)}`;

/**
 * Hinweis im Dry-Run vor dem echten Klick: wie viele Dateien voraussichtlich
 * hochgeladen werden und dass das bei vielen Bildern mehrere Minuten dauern kann.
 */
export const publishDryRunUploadHint = (count) => {
  const total = safeCount(count);
  if (total === 0) {
    return "Es gibt keine neuen oder geänderten Dateien – es wird nichts hochgeladen.";
  }
  return (
    `Voraussichtlich werden ${total} ${fileWord(total)} hochgeladen. ` +
    "Bei vielen Bildern kann das mehrere Minuten dauern."
  );
};

/**
 * Statuszeile während des echten Publishs. Sie bleibt während des Laufs
 * unverändert, damit Screenreader genau einmal ansagen und nicht sekündlich.
 */
export const publishBusyStatusText = (count) => {
  const total = safeCount(count);
  if (total === 0) {
    return "Veröffentlichung läuft …";
  }
  return `${total} ${fileWord(total)} ${total === 1 ? "wird" : "werden"} hochgeladen …`;
};

/** Statischer Hinweis während des Laufs; wird genau einmal sichtbar. */
export const PUBLISH_BUSY_HINT_TEXT =
  "Bitte Fenster geöffnet lassen und nicht erneut klicken.";

/**
 * Ehrlicher Text bei einem Timeout während des echten Publishs (clientseitig
 * oder als Fallback, wenn der Server zu `publish_timeout` keine Meldung
 * mitschickt): Der Server kann noch arbeiten, ein Commit kann bereits erfolgt
 * sein. Bewusst KEIN generisches „Bitte erneut versuchen“.
 */
export const publishTimeoutText = () =>
  "Zeitüberschreitung: Die Verbindung wurde unterbrochen, der Server kann aber noch " +
  "arbeiten und ein Commit kann bereits erfolgt sein. Bitte vor einem erneuten Versuch " +
  "das Home-Assistant-Protokoll und GitHub main prüfen – nicht einfach erneut klicken.";
