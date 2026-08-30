import { useEffect, useRef, useState } from "react";
import Card from "../components/Card.jsx";
import { PageHeader } from "../components/Page.jsx";
import { api } from "../services/api.js";

export default function KnowledgeBase() {
  const [docs, setDocs] = useState([]);
  const [selected, setSelected] = useState(null);
  const [selectedDoc, setSelectedDoc] = useState(null);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState(null);
  const fileRef = useRef(null);

  function load() {
    api.knowledge().then(setDocs).catch(() => {});
  }
  useEffect(load, []);

  useEffect(() => {
    if (selected) api.knowledgeDoc(selected).then(setSelectedDoc).catch(() => setSelectedDoc(null));
    else setSelectedDoc(null);
  }, [selected]);

  async function onUpload(e) {
    const file = e.target.files?.[0];
    if (!file) return;
    setUploading(true);
    setError(null);
    try {
      await api.uploadKnowledge(file);
      load();
    } catch (err) {
      setError(err.message);
    } finally {
      setUploading(false);
      if (fileRef.current) fileRef.current.value = "";
    }
  }

  async function onDelete(id) {
    if (!confirm("Delete this document from the knowledge base?")) return;
    await api.deleteKnowledge(id);
    if (selected === id) setSelected(null);
    load();
  }

  return (
    <div>
      <PageHeader
        eyebrow="Grounding Source"
        title="Knowledge Base"
        subtitle="Trusted documents used by the Performance risk checker to verify AI responses aren't hallucinating. Upload .txt or .pdf files."
        action={
          <label className="cursor-pointer px-4 py-2 rounded-lg bg-gradient-to-r from-brand-500 to-brand-600 text-white text-sm font-semibold shadow-glow">
            {uploading ? "Uploading…" : "Upload document"}
            <input ref={fileRef} type="file" accept=".txt,.pdf" className="hidden" onChange={onUpload} disabled={uploading} />
          </label>
        }
      />

      <div className="p-8 grid grid-cols-1 lg:grid-cols-5 gap-6">
        <div className="lg:col-span-2">
          <Card padded={false}>
            {error && <p className="text-risk-critical text-xs p-4">{error}</p>}
            {docs.length === 0 ? (
              <p className="text-sm text-ink-500 p-6">No documents yet.</p>
            ) : (
              <div className="divide-y divide-base-700">
                {docs.map((d) => (
                  <div key={d.id} className={`px-5 py-4 hover:bg-base-800 transition-colors flex items-center justify-between ${selected === d.id ? "bg-base-800" : ""}`}>
                    <button className="text-left flex-1" onClick={() => setSelected(d.id)}>
                      <p className="text-sm text-ink-100">{d.filename}</p>
                      <p className="text-xs text-ink-500 mt-0.5">{d.size_chars.toLocaleString()} characters</p>
                    </button>
                    <button onClick={() => onDelete(d.id)} className="text-risk-critical text-xs px-2 py-1 hover:bg-risk-critical/10 rounded">
                      Delete
                    </button>
                  </div>
                ))}
              </div>
            )}
          </Card>
        </div>
        <div className="lg:col-span-3">
          <Card>
            {selectedDoc ? (
              <>
                <div className="text-xs text-brand-400 uppercase tracking-widest font-semibold mb-2">{selectedDoc.filename}</div>
                <pre className="text-xs text-ink-300 whitespace-pre-wrap font-body leading-relaxed max-h-[60vh] overflow-y-auto">
                  {selectedDoc.content}
                </pre>
              </>
            ) : (
              <p className="text-sm text-ink-500">Select a document to view its contents.</p>
            )}
          </Card>
        </div>
      </div>
    </div>
  );
}
