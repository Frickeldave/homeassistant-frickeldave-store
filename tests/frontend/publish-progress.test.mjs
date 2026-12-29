import assert from "node:assert/strict";
import test from "node:test";

import {
  PUBLISH_BUSY_HINT_TEXT,
  formatElapsedTime,
  publishBusyButtonLabel,
  publishBusyStatusText,
  publishDryRunUploadHint,
  publishElapsedText,
  publishTimeoutText,
  publishUploadCount,
} from "../../custom_components/frickeldave_store/frontend/publish-progress.js";

test("publishUploadCount adds only added + changed from the file counts", () => {
  assert.equal(publishUploadCount({ added: 5, changed: 201, removed: 3, unchanged: 40 }), 206);
  assert.equal(publishUploadCount({ added: 0, changed: 0, removed: 10, unchanged: 10 }), 0);
  // Produkt- und Bildzahlen dürfen nicht einfließen: sie zählen Dateien doppelt.
  assert.equal(
    publishUploadCount({
      added: 2,
      changed: 3,
      products: { added: 50, changed: 50 },
      images: { added: 100, changed: 100 },
    }),
    5,
  );
});

test("publishUploadCount tolerates missing or invalid input", () => {
  assert.equal(publishUploadCount(null), 0);
  assert.equal(publishUploadCount(undefined), 0);
  assert.equal(publishUploadCount("kaputt"), 0);
  assert.equal(publishUploadCount({ added: "3", changed: 2.9, removed: -4 }), 5);
  assert.equal(publishUploadCount({ added: Number.NaN, changed: Number.POSITIVE_INFINITY }), 0);
});

test("formatElapsedTime formats mm:ss and switches to hh:mm:ss after one hour", () => {
  assert.equal(formatElapsedTime(0), "00:00");
  assert.equal(formatElapsedTime(999), "00:00");
  assert.equal(formatElapsedTime(59000), "00:59");
  assert.equal(formatElapsedTime(60000), "01:00");
  assert.equal(formatElapsedTime(65000), "01:05");
  assert.equal(formatElapsedTime(599000), "09:59");
  assert.equal(formatElapsedTime(600000), "10:00");
  assert.equal(formatElapsedTime(3599000), "59:59");
  assert.equal(formatElapsedTime(3600000), "01:00:00");
  assert.equal(formatElapsedTime(3661000), "01:01:01");
  assert.equal(formatElapsedTime(36000000), "10:00:00");
});

test("formatElapsedTime clamps negative and invalid input to zero", () => {
  assert.equal(formatElapsedTime(-5000), "00:00");
  assert.equal(formatElapsedTime(Number.NaN), "00:00");
  assert.equal(formatElapsedTime(undefined), "00:00");
  assert.equal(formatElapsedTime("abc"), "00:00");
});

test("publishElapsedText labels the visible timer as elapsed time", () => {
  assert.equal(publishElapsedText(65000), "Vergangene Zeit: 01:05");
  assert.equal(publishElapsedText(3661000), "Vergangene Zeit: 01:01:01");
});

test("publishBusyButtonLabel shows the runtime next to the busy label", () => {
  assert.equal(publishBusyButtonLabel(0), "Veröffentlichen … 00:00");
  assert.equal(publishBusyButtonLabel(205000), "Veröffentlichen … 03:25");
  assert.match(publishBusyButtonLabel(3661000), /01:01:01$/);
});

test("publishDryRunUploadHint announces the expected upload count and duration", () => {
  const hint = publishDryRunUploadHint(206);
  assert.match(hint, /206 Dateien/);
  assert.match(hint, /mehrere Minuten/);

  assert.match(publishDryRunUploadHint(1), /1 Datei hochgeladen/);
  assert.doesNotMatch(publishDryRunUploadHint(1), /1 Dateien/);

  const empty = publishDryRunUploadHint(0);
  assert.match(empty, /nichts hochgeladen/);
  assert.doesNotMatch(empty, /mehrere Minuten/);

  assert.equal(publishDryRunUploadHint(null), publishDryRunUploadHint(0));
});

test("publishBusyStatusText stays static during the run (no per-second changes)", () => {
  assert.equal(publishBusyStatusText(206), "206 Dateien werden hochgeladen …");
  assert.equal(publishBusyStatusText(1), "1 Datei wird hochgeladen …");
  assert.equal(publishBusyStatusText(0), "Veröffentlichung läuft …");
  assert.equal(publishBusyStatusText(null), "Veröffentlichung läuft …");
});

test("PUBLISH_BUSY_HINT_TEXT tells the user to keep the window open", () => {
  assert.equal(PUBLISH_BUSY_HINT_TEXT, "Bitte Fenster geöffnet lassen und nicht erneut klicken.");
});

test("publishTimeoutText is honest about a possible commit and forbids blind retries", () => {
  const text = publishTimeoutText();
  assert.match(text, /Server kann aber noch/);
  assert.match(text, /Commit kann bereits erfolgt sein/);
  assert.match(text, /Home-Assistant-Protokoll/);
  assert.match(text, /GitHub main/);
  assert.match(text, /vor einem erneuten Versuch/);
  // Kein generisches „Bitte erneut versuchen“ wie bei anderen Fehlern.
  assert.doesNotMatch(text, /Bitte erneut versuchen/);
});
