import { useState } from "react";
import { Upload, X } from "lucide-react";
import { ingestFile, ingestText } from "../api";
import type { SourceType } from "../types";

interface UploadModalProps {
  onClose: () => void;
  onSuccess: () => void;
}

export function UploadModal({ onClose, onSuccess }: UploadModalProps) {
  const [tab, setTab] = useState<"paste" | "file">("paste");
  const [sourceType, setSourceType] = useState<SourceType>("note");
  const [title, setTitle] = useState("");
  const [author, setAuthor] = useState("");
  const [content, setContent] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setBusy(true);
    try {
      if (tab === "paste") {
        if (!title.trim() || content.trim().length < 10) {
          throw new Error("Please enter a title and at least 10 characters of content.");
        }
        await ingestText({
          title: title.trim(),
          source_type: sourceType,
          content: content.trim(),
          author: author.trim() || undefined,
          date: new Date().toISOString().slice(0, 10),
        });
      } else {
        if (!file) {
          throw new Error("Choose a .md, .txt, .eml, or .pdf file to index.");
        }
        await ingestFile(file, sourceType);
      }
      onSuccess();
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to index source.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="modal-card" onClick={(e) => e.stopPropagation()}>
        <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between" }}>
          <div style={{ fontSize: 16, fontWeight: 700 }}>Add to Knowledge Base</div>
          <button className="btn-icon" onClick={onClose}>
            <X size={14} />
          </button>
        </div>

        <div className="header-tabs" style={{ alignSelf: "flex-start" }}>
          <button type="button" className={`tab-btn ${tab === "paste" ? "active" : ""}`} onClick={() => setTab("paste")}>
            Paste Note / Email
          </button>
          <button type="button" className={`tab-btn ${tab === "file" ? "active" : ""}`} onClick={() => setTab("file")}>
            Upload File (.md / .txt / .eml / .pdf)
          </button>
        </div>

        {error && <div className="error-banner">{error}</div>}

        <form onSubmit={handleSubmit} style={{ display: "flex", flexDirection: "column", gap: 12 }}>
          <div className="form-field">
            <label>Source Type</label>
            <select value={sourceType} onChange={(e) => setSourceType(e.target.value as SourceType)}>
              <option value="note">Personal Note</option>
              <option value="document">Document / Spec</option>
              <option value="email">Email Thread</option>
            </select>
          </div>

          {tab === "paste" ? (
            <>
              <div className="form-field">
                <label>Title</label>
                <input
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  placeholder="e.g., Q4 Architecture Sync Notes"
                />
              </div>
              <div className="form-field">
                <label>Author / Sender (optional)</label>
                <input
                  value={author}
                  onChange={(e) => setAuthor(e.target.value)}
                  placeholder="e.g., You or Maya Chen"
                />
              </div>
              <div className="form-field">
                <label>Content</label>
                <textarea
                  value={content}
                  onChange={(e) => setContent(e.target.value)}
                  placeholder="Paste your note, document excerpt, or email body here..."
                />
              </div>
            </>
          ) : (
            <label className="dropzone">
              <Upload size={22} style={{ marginBottom: 6, color: "var(--accent-text)" }} />
              <div>{file ? file.name : "Click to select .md, .txt, .eml, or .pdf"}</div>
              <input
                type="file"
                accept=".md,.txt,.eml,.pdf"
                style={{ display: "none" }}
                onChange={(e) => setFile(e.target.files?.[0] ?? null)}
              />
            </label>
          )}

          <div style={{ display: "flex", justifyContent: "flex-end", gap: 8, marginTop: 4 }}>
            <button type="button" className="btn-icon" onClick={onClose} style={{ padding: "8px 14px" }}>
              Cancel
            </button>
            <button type="submit" className="btn-primary" style={{ flex: "none", padding: "8px 18px" }} disabled={busy}>
              {busy ? "Indexing..." : "Chunk & Index"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
