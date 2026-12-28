/**
 * Feature-Zustand aus `GET /api/frickeldave_store/me` (Contract 2).
 *
 * Bewusst frei von Lit- und DOM-Abhängigkeiten, damit die Normalisierung ohne
 * Browser testbar bleibt (`node --test`).
 *
 * Contract 2 listet die reservierten Fähigkeiten `publish` und `import` auch
 * dann noch auf, wenn keine Erweiterung registriert ist: Sie kommen dann mit
 * `provider: ""`, `available: false` und `reason: FEATURE_NOT_INSTALLED_REASON`.
 * Nur ein gesetzter `provider` (die HA-Domain der Erweiterung) bedeutet, dass
 * die Fähigkeit installiert ist. Optionale `panel_data` bleiben unter
 * `panelData` erhalten.
 */

const emptyFeature = () => ({
  present: false,
  available: false,
  reason: "",
  provider: "",
  contractVersion: 0,
});

const normalizeEntry = (entry) => {
  if (!entry || typeof entry !== "object" || Array.isArray(entry)) {
    return null;
  }
  const provider = typeof entry.provider === "string" ? entry.provider.trim() : "";
  if (!provider) {
    return null;
  }
  const contractVersion = Number(entry.contract_version);
  const normalized = {
    available: Boolean(entry.available),
    reason: typeof entry.reason === "string" ? entry.reason.trim() : "",
    provider,
    contractVersion: Number.isFinite(contractVersion) ? contractVersion : 0,
  };
  if (entry.panel_data && typeof entry.panel_data === "object" && !Array.isArray(entry.panel_data)) {
    normalized.panelData = entry.panel_data;
  }
  return normalized;
};

export const normalizeFeatures = (raw) => {
  if (!raw || typeof raw !== "object" || Array.isArray(raw)) {
    return null;
  }
  const features = {};
  for (const [name, entry] of Object.entries(raw)) {
    const feature = normalizeEntry(entry);
    if (feature) {
      features[name] = feature;
    }
  }
  return features;
};

export const featureInfo = (features, name) => {
  if (!features || typeof features !== "object") {
    return emptyFeature();
  }
  const feature = features[name];
  if (!feature || typeof feature !== "object") {
    return emptyFeature();
  }
  return { present: true, ...feature };
};

export const publishTargets = (feature) => {
  const raw = feature && typeof feature === "object" ? feature.panelData?.targets : null;
  if (!Array.isArray(raw)) {
    return [];
  }
  const seen = new Set();
  const targets = [];
  for (const entry of raw) {
    if (!entry || typeof entry !== "object" || Array.isArray(entry)) {
      continue;
    }
    const branch = typeof entry.branch === "string" ? entry.branch.trim() : "";
    const label = typeof entry.label === "string" ? entry.label.trim().slice(0, 40) : "";
    if (!branch || !label || seen.has(branch)) {
      continue;
    }
    const rawBadge = typeof entry.badge === "string" ? entry.badge.trim() : "";
    seen.add(branch);
    targets.push({
      branch,
      label,
      badge: (rawBadge || label.slice(0, 3)).slice(0, 3),
    });
  }
  return targets;
};
