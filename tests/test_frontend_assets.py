"""Regressionstests für die statischen Frontend-Assets des Panels.

Das Panel wird von ``panel_custom`` direkt als ES-Modul importiert. Ein nackter
Spezifizierer wie ``from "lit"`` lässt sich im Browser nicht auflösen, weil Home
Assistant keine Import-Map ausliefert. Lit muss deshalb als vendored Bundle
neben dem Panel liegen.

Zusätzlich sichern strukturelle Prüfungen die statischen Verträge des
Kamera-Capture-Controls im Bilder-Tab (Issue #321) und des Fortschritts-Feedbacks
beim Veröffentlichen (Publish-Fix: lange Uploads, ehrliche Timeout-Meldungen),
ohne dafür einen Browser-Harness einzuführen.
"""

from __future__ import annotations

import re
from pathlib import Path

FRONTEND_DIR = (
    Path(__file__).resolve().parents[1] / "custom_components" / "frickeldave_store" / "frontend"
)
PANEL_PATH = FRONTEND_DIR / "frickeldave-store-panel.js"
LIT_PATH = FRONTEND_DIR / "lit.js"
PUBLISH_PROGRESS_PATH = FRONTEND_DIR / "publish-progress.js"

_FROM_RE = re.compile(
    r"""^\s*(?:import|export)\b[^;\n]*?\bfrom\s*(?P<quote>["'])(?P<specifier>[^"']+)(?P=quote)""",
    re.MULTILINE,
)
_SIDE_EFFECT_RE = re.compile(
    r"""^\s*import\s*(?P<quote>["'])(?P<specifier>[^"']+)(?P=quote)""",
    re.MULTILINE,
)
_EXPORT_BLOCK_RE = re.compile(r"export\s*\{([^}]*)\}")


def _module_specifiers(source: str) -> list[str]:
    return [match.group("specifier") for match in _FROM_RE.finditer(source)] + [
        match.group("specifier") for match in _SIDE_EFFECT_RE.finditer(source)
    ]


def _exported_names(code: str) -> set[str]:
    names: set[str] = set()
    for block in _EXPORT_BLOCK_RE.findall(code):
        for entry in block.split(","):
            entry = entry.strip()
            if entry:
                names.add(entry.split()[-1])
    return names


def test_panel_uses_only_relative_or_absolute_imports() -> None:
    source = PANEL_PATH.read_text(encoding="utf-8")
    specifiers = _module_specifiers(source)

    assert specifiers, "Das Panel sollte mindestens ./lit.js importieren."
    bare = [item for item in specifiers if not item.startswith(("./", "../", "/"))]
    assert not bare, (
        "Nackte Modulspezifizierer lassen sich im Browser nicht auflösen "
        f"(Home Assistant liefert keine Import-Map): {bare}"
    )
    assert "./lit.js" in specifiers


def test_lit_bundle_exists_and_exports_lit_element() -> None:
    assert LIT_PATH.is_file(), (
        "frontend/lit.js fehlt. Bitte `npm ci && npm run build:frontend` ausführen."
    )
    code = LIT_PATH.read_text(encoding="utf-8")
    assert code.strip(), "frontend/lit.js ist leer."
    assert "@license" in code and "BSD-3-Clause" in code, "Lit-Lizenzbanner fehlt."
    exports = _exported_names(code)
    assert {"LitElement", "html", "css"} <= exports, f"Unerwartete Lit-Exports: {exports}"


def test_publish_buttons_are_generated_from_feature_targets() -> None:
    source = PANEL_PATH.read_text(encoding="utf-8")

    assert "const targets = publishTargets(publishFeature);" in source
    assert "targets.map(" in source
    assert "@click=${() => this._openPublish(target.branch)}" in source
    assert "aria-label=${`Nach ${target.label} veröffentlichen`}" in source
    assert '<span class="fd-bar-badge" aria-hidden="true">${target.badge}</span>' in source
    assert "this._publishTargetLabel(dialog.target)" in source
    assert "this._publishTargetLabel(result.target)" in source
    assert 'target: typeof payload.target === "string" ? payload.target : ""' in source
    assert "PUBLISH_TARGET_LABELS" not in source
    assert '_openPublish("dev")' not in source
    assert '_openPublish("prod")' not in source
    assert 'payload.target === "prod"' not in source


# ------------------------------------------------------------ Kamera-Aufnahme (Issue #321)


def _capture_input_element(source: str) -> str:
    """Vollständiges ``<input id="fd-image-capture" … />``-Element als Rohtext."""

    start = re.search(r"""<input\b[^>]*?\bid=["']fd-image-capture["']""", source)
    assert start, "Das Capture-Input #fd-image-capture fehlt im Bilder-Tab."

    # Attributwerte enthalten ``>`` (Lit-Ausdrücke) — Klammerung zählen statt am ``/>`` schneiden.
    depth = 0
    for index in range(start.start(), len(source)):
        char = source[index]
        if char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
        elif char == ">" and depth == 0:
            return source[start.start() : index + 1]
    raise AssertionError("Das Capture-Input ist nicht abgeschlossen.")


#: Mikrotexte aus der Spezifikation. ``${MAX_IMAGES}`` wird zur Laufzeit zu ``10``.
_CAPTURE_MICROTEXTS = [
    "Foto aufnehmen",
    "Bild auswählen",
    "Ein Foto pro Aufnahme, bis zu 10 Bilder je Produkt.",
    "Die maximale Anzahl ist erreicht. Bitte zuerst ein Bild löschen.",
    "Es wurde kein Foto aufgenommen.",
    "Kamera nicht verfügbar. Bitte die Kamera-Berechtigung der Home-Assistant-App in den "
    "Systemeinstellungen prüfen.",
    "Kamera-Zugriff wurde verweigert. Bitte die Kamera-Berechtigung der Home-Assistant-App in den "
    "Systemeinstellungen erlauben und erneut versuchen.",
    "Kamera nur über eine https-Verbindung. Über die lokale http-Adresse öffnet Android die "
    "Galerie — nutze die Home-Assistant-Cloud oder eine https-Adresse als interne URL.",
    "Dieser Browser bietet keine Kameravorschau (getUserMedia). Bitte die Home-Assistant-App "
    "aktualisieren oder das Foto über die Galerie auswählen.",
    "Dieses Bildformat wird nicht unterstützt. Bitte ein Foto aufnehmen oder als JPEG hochladen.",
]


def _balanced_span(source: str, open_index: int) -> int:
    """Index der schließenden Klammer zu ``source[open_index]`` (``{``, ``(`` oder ``[``)."""

    closer_of = {"{": "}", "(": ")", "[": "]"}
    opener = source[open_index]
    closer = closer_of.get(opener)
    assert closer, f"Kein Klammer-Auftakt an Position {open_index}."
    depth = 0
    for index in range(open_index, len(source)):
        char = source[index]
        if char == opener:
            depth += 1
        elif char == closer:
            depth -= 1
            if depth == 0:
                return index
    raise AssertionError("Unbalancierte Klammern im Panel-Quelltext.")


def _balanced_block(source: str, open_index: int) -> str:
    """Inhalt zwischen ``source[open_index]`` (``{``) und der zugehörigen ``}``."""

    return source[open_index + 1 : _balanced_span(source, open_index)]


def _method_body(source: str, name: str) -> str:
    """Rumpf der Methode ``name`` — Parameter dürfen Objekt-Destrukturierung enthalten."""

    match = re.search(rf"^[ \t]*(?:async\s+)?{name}\s*\(", source, re.MULTILINE)
    assert match, f"Methode {name} fehlt im Panel-Quelltext."
    body_start = source.find("{", _balanced_span(source, match.end() - 1))
    assert body_start != -1, f"Methode {name} hat keinen Rumpf."
    return _balanced_block(source, body_start)


def _strip_js_comments(code: str) -> str:
    without_block = re.sub(r"/\*.*?\*/", "", code, flags=re.DOTALL)
    return re.sub(r"//[^\n]*", "", without_block)


def test_capture_input_targets_camera_and_accepts_single_photo() -> None:
    element = _capture_input_element(PANEL_PATH.read_text(encoding="utf-8"))

    assert re.search(r"""\btype=["']file["']""", element)
    assert re.search(r"""\bcapture=["']environment["']""", element), (
        'Ohne capture="environment" öffnet das Input den Datei-/Galerie-Dialog statt der Kamera.'
    )
    assert re.search(r"""\baccept=["']image/jpeg,image/png,image/webp,image/gif["']""", element)
    assert not re.search(r"\bmultiple\b", element), (
        "Das Capture-Input darf kein `multiple` tragen: Die Kamera liefert genau ein Foto."
    )


def test_capture_control_is_hidden_unless_pointer_is_coarse() -> None:
    source = PANEL_PATH.read_text(encoding="utf-8")
    media = re.search(r"@media\s*\(\s*pointer\s*:\s*coarse\s*\)\s*\{", source)

    assert media, "Die Sichtbarkeitsregel @media (pointer: coarse) für .fd-capture fehlt."
    block = _balanced_block(source, media.end() - 1)
    assert re.search(r"\.fd-capture\s*\{[^}]*\bdisplay\s*:\s*flex\b", block), (
        "Innerhalb von @media (pointer: coarse) muss .fd-capture sichtbar werden."
    )

    default_scope = source[: media.start()] + source[media.end() + len(block) + 1 :]
    assert re.search(r"\.fd-capture\s*\{[^}]*\bdisplay\s*:\s*none\b", default_scope), (
        "Ohne primären Touch-Pointer muss .fd-capture per `display: none` unsichtbar bleiben."
    )


def test_capture_handler_resets_input_and_avoids_data_transfer() -> None:
    source = PANEL_PATH.read_text(encoding="utf-8")
    body = _method_body(source, "_onCaptureSelected")

    assert re.search(r"""input\.value\s*=\s*(""|'')""", body), (
        'Ohne `input.value = ""` feuert `change` für ein zweites Foto gleichen Namens nicht.'
    )
    assert not re.search(r"\bDataTransfer\b", _strip_js_comments(body)), (
        "Kein DataTransfer verwenden: ältere WKWebView-Versionen können daraus "
        "keine FileList bauen."
    )


def test_capture_microtexts_exist_verbatim() -> None:
    # Benachbarte String-Literale zusammenziehen, damit Zeilenumbrüche im Quelltext nicht stören.
    text = PANEL_PATH.read_text(encoding="utf-8").replace("${MAX_IMAGES}", "10")
    text = re.sub(r'"\s*\+\s*"', "", text)

    missing = [item for item in _CAPTURE_MICROTEXTS if item not in text]
    assert not missing, f"Mikrotexte fehlen oder weichen ab: {missing}"


def test_camera_capture_uses_get_user_media_with_rear_camera() -> None:
    body = _method_body(PANEL_PATH.read_text(encoding="utf-8"), "_startCamera")

    assert re.search(r"getUserMedia\s*\(", body), (
        "Die Aufnahme darf nicht allein am capture-Hinweis des Datei-Inputs hängen: "
        "Android-WebView-Hosts ignorieren ihn und öffnen die Galerie."
    )
    assert re.search(r"""facingMode\s*:\s*\{\s*ideal\s*:\s*["']environment["']""", body), (
        "getUserMedia muss die rückseitige Kamera bevorzugen."
    )
    assert re.search(r"\baudio\s*:\s*false\b", body), (
        "Für ein Foto darf kein Mikrofon geöffnet werden."
    )


def test_camera_stream_is_stopped_on_close_cancel_and_disconnect() -> None:
    source = PANEL_PATH.read_text(encoding="utf-8")
    stop = _method_body(source, "_stopCameraStream")

    assert re.search(r"getTracks\s*\(", stop), "Der Stream muss über seine Tracks beendet werden."
    assert re.search(r"stop\s*(?:\?\.)?\s*\(\s*\)", stop), "Jeder Track braucht ein stop()."

    assert "_stopCameraStream" in _method_body(source, "_closeCamera")
    assert "_closeCamera" in _method_body(source, "_takePhoto")
    assert "_stopCameraStream" in _method_body(source, "disconnectedCallback"), (
        "Beim Entfernen des Panels darf die Kamera nicht weiterlaufen."
    )
    assert re.search(r"_closeCamera\(\s*\{\s*cancelled\s*:\s*true", source), (
        "Abbrechen muss den Stream beenden und die Abbruch-Meldung zeigen."
    )


def test_camera_capture_keeps_the_capture_file_input_fallback() -> None:
    source = PANEL_PATH.read_text(encoding="utf-8")
    open_capture = _method_body(source, "_openCapture")
    fallback = _method_body(source, "_openCaptureInput")
    state = _method_body(source, "_captureState")

    assert "_captureState(" in open_capture and "_startCamera(" in open_capture
    assert re.search(r"getUserMedia", state), (
        "Die Zustandserkennung muss die Kamera-Fähigkeit an getUserMedia festmachen."
    )
    assert "_openCaptureInput(" in _method_body(source, "_startCamera"), (
        "Scheitert getUserMedia, muss der capture-Input als Rückfallweg dienen."
    )
    assert re.search(r"""querySelector\(\s*["']#fd-image-capture["']\s*\)""", fallback)
    assert re.search(r"\.\s*click\s*\(\s*\)", fallback)
    assert "CAMERA_UNAVAILABLE_TEXT" in fallback, (
        "Auch der Rückfallweg braucht die deutsche Meldung, wenn er nicht öffnet."
    )


def test_capture_distinguishes_insecure_unsupported_and_denied() -> None:
    source = PANEL_PATH.read_text(encoding="utf-8")
    state = _method_body(source, "_captureState")

    assert re.search(r"isSecureContext\s*===\s*false", state), (
        "Ein unsicherer Kontext muss an isSecureContext erkannt werden, "
        "nicht am fehlenden API-Objekt."
    )
    assert re.search(r"""return\s+["']insecure["']""", state)
    assert re.search(r"""["']camera["']""", state) and re.search(
        r"""["']unsupported["']""", state
    ), "Ein sicherer Kontext ohne getUserMedia ist ein anderer Zustand als ein unsicherer."

    open_capture = _method_body(source, "_openCapture")
    assert "_captureState()" in open_capture, (
        "Der Klickpfad muss dieselbe Zustandserkennung verwenden wie der sichtbare Hinweis."
    )

    # Verweigerte Berechtigung: eigener Text statt der generischen Nicht-verfügbar-Meldung.
    start = _method_body(source, "_startCamera")
    catch_block = re.search(r"catch\s*\([^)]*\)\s*\{", start)
    assert catch_block, "getUserMedia braucht einen catch-Zweig für die verweigerte Berechtigung."
    catch_body = _balanced_block(start, catch_block.end() - 1)
    assert re.search(r"NotAllowedError", catch_body), (
        "Eine abgelehnte Berechtigung (NotAllowedError) muss getrennt behandelt werden."
    )
    assert "CAMERA_PERMISSION_TEXT" in start and "CAMERA_UNAVAILABLE_TEXT" in start, (
        "Verweigerte Berechtigung und fehlende Kamera brauchen unterschiedliche Texte."
    )


def test_insecure_context_hint_is_shown_proactively_in_the_capture_block() -> None:
    source = PANEL_PATH.read_text(encoding="utf-8")
    render = _method_body(source, "_renderEditorImages")

    assert re.search(r"const\s+captureState\s*=\s*this\._captureState\(\)", render), (
        "Der Hinweis muss beim Rendern berechnet werden, nicht erst nach einem Tipp."
    )
    assert "CAPTURE_INSECURE_TEXT" in render and "CAPTURE_UNSUPPORTED_TEXT" in render

    # Der Hinweis steht im .fd-capture-Block und hängt nicht am Ergebnis eines Klicks
    # (editor.imagesCaptureNotice, das _openCaptureInput erst nach dem Tipp setzt).
    start = render.index('<div class="fd-capture">')
    block = render[start : render.index("editor.imagesCaptureNotice", start)]
    assert 'id="fd-capture-state-hint"' in block
    assert 'role="note"' in block
    assert "${captureHint}" in block, (
        "Der sichtbare Hinweis muss aus captureState kommen, nicht aus imagesCaptureNotice."
    )


def test_capture_button_is_relabelled_when_the_camera_is_unavailable() -> None:
    source = PANEL_PATH.read_text(encoding="utf-8")
    render = _method_body(source, "_renderEditorImages")
    start = render.index('<div class="fd-capture">')
    block = render[start : render.index("editor.imagesCaptureNotice", start)]

    assert re.search(r'cameraReady \? "Foto aufnehmen" : "Bild auswählen"', block), (
        "Über http öffnet die Schaltfläche den Host-Picker; die Beschriftung darf keine "
        "Kamera versprechen."
    )
    assert not re.search(r"\?disabled=\$\{[^}]*cameraReady", block), (
        "Die Schaltfläche bleibt nutzbar: der Host-Picker ist über http der einzige Weg."
    )


def test_camera_overlay_previews_and_uploads_jpeg_through_the_existing_path() -> None:
    source = PANEL_PATH.read_text(encoding="utf-8")
    overlay = _method_body(source, "_renderCameraOverlay")

    assert "_renderCameraOverlay" in _method_body(source, "_renderEditorDialog"), (
        "Das Overlay muss im Produktdialog liegen, sonst verdeckt der modale Dialog es."
    )
    assert "<video" in overlay and "fd-camera-preview" in overlay
    assert re.search(r"\bautoplay\b", overlay) and re.search(r"\bplaysinline\b", overlay)
    assert "Auslösen" in overlay and "Abbrechen" in overlay

    take_photo = _method_body(source, "_takePhoto")
    assert re.search(r"toBlob\s*\(", take_photo), (
        "Das Videobild wird über ein Canvas als JPEG erzeugt."
    )
    assert re.search(r"""["']image/jpeg["']""", take_photo)

    captured = _method_body(source, "_onPhotoCaptured")
    assert "new File(" in captured
    assert "_onImagesSelected" in captured, (
        "Das Foto muss durch den bestehenden Uploadweg (Limit, Busy-Lock, POST) laufen."
    )


# ------------------------------------------- Publish-Fortschritt (Publish-Fix)


def test_publish_uses_own_timeout_and_keeps_import_timeout() -> None:
    source = PANEL_PATH.read_text(encoding="utf-8")

    assert "const PUBLISH_TIMEOUT_MS = 600000;" in source, (
        "Der echte Publish braucht ein eigenes Client-Limit über dem serverseitigen "
        "Timeout (540 s), damit die ehrliche publish_timeout-Meldung ankommt."
    )
    assert "const IMPORT_TIMEOUT_MS = 180000;" in source, (
        "Der Katalogimport behält sein bisheriges Limit."
    )
    request = _method_body(source, "_requestPublish")
    assert "timeoutMs: dryRun ? IMPORT_TIMEOUT_MS : PUBLISH_TIMEOUT_MS" in request, (
        "Nur der echte Publish bekommt das lange Limit; der Dry-Run bleibt beim "
        "bisherigen Verhalten."
    )


def test_publish_progress_module_exists_and_is_imported() -> None:
    assert PUBLISH_PROGRESS_PATH.is_file(), "frontend/publish-progress.js fehlt."
    source = PANEL_PATH.read_text(encoding="utf-8")

    assert 'from "./publish-progress.js"' in source
    for name in (
        "publishUploadCount",
        "publishDryRunUploadHint",
        "publishBusyStatusText",
        "publishElapsedText",
        "publishBusyButtonLabel",
        "publishTimeoutText",
        "PUBLISH_BUSY_HINT_TEXT",
    ):
        assert name in source, f"{name} wird im Panel nicht verwendet."


def test_dry_run_announces_expected_upload_count_from_file_counts() -> None:
    render = _method_body(PANEL_PATH.read_text(encoding="utf-8"), "_renderPublishDialog")

    assert "publishDryRunUploadHint(publishUploadCount(result.counts))" in render, (
        "Vor dem echten Klick muss die voraussichtliche Upload-Anzahl aus "
        "result.counts (added + changed) sichtbar sein."
    )
    # Produkt-/Bildzahlen dürfen nicht addiert werden (Doppelzählung).
    assert "publishUploadCount(result.products" not in render
    assert "publishUploadCount(result.images" not in render


def test_busy_feedback_shows_spinner_elapsed_time_and_hint_without_percent() -> None:
    render = _method_body(PANEL_PATH.read_text(encoding="utf-8"), "_renderPublishDialog")

    start = render.index('class="fd-state fd-state--inline fd-publish-progress"')
    block = render[start : render.index(': ""}', start)]

    assert 'class="fd-spinner" aria-hidden="true"' in block, (
        "Während des echten Publishs braucht es einen indeterminierten Spinner."
    )
    assert "publishBusyStatusText(dialog.uploadCount)" in block
    assert "publishElapsedText(dialog.elapsedMs)" in block
    assert "PUBLISH_BUSY_HINT_TEXT" in block, (
        "Der Hinweis „Bitte Fenster geöffnet lassen und nicht erneut klicken“ fehlt."
    )
    # Der sichtbare Timer darf aria-hidden sein, damit es keine sekündlichen
    # Screenreader-Ansagen gibt.
    timer_line = re.search(r"<p[^>]*aria-hidden=\"true\"[^>]*>\s*\$\{publishElapsedText", block)
    assert timer_line, "Die vergangene Zeit muss aria-hidden gerendert werden."
    # Ehrlichkeit: keine erfundene Prozentanzeige, die Zahl ist die vergangene Zeit.
    assert "%" not in block and "Prozent" not in block
    assert 'role="status"' not in block, (
        "Der Fortschrittsblock darf keine Live-Region sein: die Ansage läuft über "
        "den vorhandenen sr-only-Statustext."
    )


def test_primary_button_shows_runtime_while_busy() -> None:
    render = _method_body(PANEL_PATH.read_text(encoding="utf-8"), "_renderPublishDialog")

    assert render.count("publishBusyButtonLabel(dialog.elapsedMs)") >= 2, (
        "Beide Publish-Buttons (primary und danger) sollen im Busy-Zustand die "
        "Laufzeit mitanzeigen."
    )


def test_publish_timer_stops_on_every_exit_path() -> None:
    source = PANEL_PATH.read_text(encoding="utf-8")

    start = _method_body(source, "_startPublishTimer")
    assert "setInterval" in start
    assert "this.isConnected" in start and "dialog.uploading" in start, (
        "Der Timer muss sich selbst stoppen, wenn das Panel getrennt oder der "
        "Dialog geschlossen/zurückgesetzt wurde (keine späten State-Updates)."
    )
    stop = _method_body(source, "_stopPublishTimer")
    assert "clearInterval" in stop

    assert "_stopPublishTimer" in _method_body(source, "disconnectedCallback")
    assert "_stopPublishTimer" in _method_body(source, "_resetForUser")
    assert "_stopPublishTimer" in _method_body(source, "_closePublish")

    request = _method_body(source, "_requestPublish")
    assert "_startPublishTimer" in request
    assert request.count("_stopPublishTimer") >= 2, (
        "Erfolg und Fehler des echten Publishs müssen den Timer stoppen."
    )


def test_publish_close_protection_during_busy_is_kept() -> None:
    close = _method_body(PANEL_PATH.read_text(encoding="utf-8"), "_closePublish")

    assert re.search(r"if\s*\(\s*this\._publishDialog\?\.busy\s*\)", close), (
        "Der Dialog darf während des Busy-Zustands nicht schließbar sein."
    )


def test_client_timeout_during_real_publish_has_honest_text() -> None:
    source = PANEL_PATH.read_text(encoding="utf-8")
    request = _method_body(source, "_requestPublish")

    assert 'code === "timeout"' in request and "publishTimeoutText()" in request, (
        "Ein clientseitiger Timeout während des echten Publishs darf nicht die "
        "generische Meldung „Bitte erneut versuchen“ zeigen."
    )
    assert "clientTimeout" in request

    error_text = _method_body(source, "_publishErrorText")
    assert '"publish_timeout"' in error_text, (
        "Der Backend-Fehler publish_timeout braucht einen eigenen Zweig."
    )
    assert "error.message || publishTimeoutText()" in error_text, (
        "Die Server-Meldung zu publish_timeout muss unverändert angezeigt werden; "
        "nur wenn sie fehlt, greift der ehrliche Fallback-Text."
    )
