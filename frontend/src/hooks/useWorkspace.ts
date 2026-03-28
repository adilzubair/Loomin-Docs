import { useEffect, useMemo, useState } from 'react';

import { api } from '../api';
import type { AssetRecord, DocumentRecord, DocumentVersion, ModelProfile } from '../types';

const ACTIVE_DOCUMENT_KEY = 'loomin-docs.active-document';

function readUrlDocumentId() {
  const value = new URL(window.location.href).searchParams.get('doc');
  if (!value) {
    return null;
  }
  const parsed = Number(value);
  return Number.isInteger(parsed) && parsed > 0 ? parsed : null;
}

function setActiveDocument(documentId: number) {
  window.localStorage.setItem(ACTIVE_DOCUMENT_KEY, String(documentId));
  const url = new URL(window.location.href);
  url.searchParams.set('doc', String(documentId));
  window.history.replaceState({}, '', url);
}

export function useWorkspace() {
  const [documentRecord, setDocumentRecord] = useState<DocumentRecord | null>(null);
  const [versions, setVersions] = useState<DocumentVersion[]>([]);
  const [assets, setAssets] = useState<AssetRecord[]>([]);
  const [models, setModels] = useState<ModelProfile[]>([]);
  const [modelKey, setModelKey] = useState('llama3');
  const [loading, setLoading] = useState(true);
  const activeModel = useMemo(
    () => models.find((profile) => profile.key === modelKey) ?? models[0] ?? null,
    [modelKey, models],
  );

  useEffect(() => {
    void initialize();
  }, []);

  async function initialize() {
    setLoading(true);
    try {
      const sharedDocumentId = readUrlDocumentId();
      const storedId = window.localStorage.getItem(ACTIVE_DOCUMENT_KEY);
      const [modelProfiles, assetRows] = await Promise.all([api.getModels(), api.getAssets()]);
      setModels(modelProfiles);
      setAssets(assetRows);
      let doc: DocumentRecord;
      const candidateId = sharedDocumentId ?? (storedId ? Number(storedId) : null);
      if (candidateId) {
        try {
          doc = await api.getDocument(candidateId);
        } catch {
          doc = await api.createDocument('Untitled collaboration brief');
          setActiveDocument(doc.id);
        }
      } else {
        doc = await api.createDocument('Untitled collaboration brief');
        setActiveDocument(doc.id);
      }
      setActiveDocument(doc.id);
      setDocumentRecord(doc);
      const versionRows = await api.getVersions(doc.id);
      setVersions(versionRows);
      if (modelProfiles.some((profile) => profile.key === 'llama3')) {
        setModelKey('llama3');
      } else if (modelProfiles[0]) {
        setModelKey(modelProfiles[0].key);
      }
    } finally {
      setLoading(false);
    }
  }

  async function refreshAssets() {
    const next = await api.getAssets();
    setAssets(next);
  }

  async function refreshVersions(documentId: number) {
    const next = await api.getVersions(documentId);
    setVersions(next);
  }

  return {
    loading,
    documentRecord,
    setDocumentRecord,
    versions,
    setVersions,
    assets,
    setAssets,
    refreshAssets,
    refreshVersions,
    models,
    modelKey,
    setModelKey,
    activeModel,
  };
}
