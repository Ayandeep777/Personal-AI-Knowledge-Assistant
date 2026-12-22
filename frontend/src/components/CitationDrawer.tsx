import { Calendar, FileText, Mail, StickyNote, User, X } from "lucide-react";
import type { Citation } from "../types";

interface CitationDrawerProps {
  citation: Citation;
  onClose: () => void;
}

const ICONS = {
  note: StickyNote,
  document: FileText,
  email: Mail,
};

export function CitationDrawer({ citation, onClose }: CitationDrawerProps) {
  const Icon = ICONS[citation.source_type];

  return (
    <aside className="drawer">
      <div className="drawer-header">
        <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
          <span className="cite-inline selected">[{citation.index}]</span>
          <span style={{ fontSize: 13, fontWeight: 600 }}>Source Inspector</span>
        </div>
        <button className="btn-icon" onClick={onClose} title="Close inspector">
          <X size={14} />
        </button>
      </div>

      <div className="drawer-body">
        <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
          <span className={`source-badge ${citation.source_type}`} style={{ alignSelf: "flex-start" }}>
            <Icon size={11} />
            {citation.source_type}
          </span>
          <div style={{ fontSize: 15, fontWeight: 700, lineHeight: 1.35 }}>{citation.title}</div>
          <div style={{ display: "flex", flexDirection: "column", gap: 4, fontSize: 12, color: "var(--text-muted)" }}>
            <span>File: <code>{citation.filename}</code> (chunk #{citation.chunk_index + 1})</span>
            {citation.author && (
              <span style={{ display: "inline-flex", alignItems: "center", gap: 5 }}>
                <User size={12} /> {citation.author}
              </span>
            )}
            {citation.date && (
              <span style={{ display: "inline-flex", alignItems: "center", gap: 5 }}>
                <Calendar size={12} /> {citation.date}
              </span>
            )}
          </div>
        </div>

        <div className="score-card">
          <div style={{ fontSize: 11.5, fontWeight: 600, color: "var(--text)" }}>
            Hybrid RRF Retrieval Breakdown
          </div>
          <div className="score-row">
            <div className="score-label">
              <span>Fused RRF Score</span>
              <span>{Math.round(citation.score * 100)}%</span>
            </div>
            <div className="score-bar">
              <div className="score-fill" style={{ width: `${Math.min(100, citation.score * 100)}%` }} />
            </div>
          </div>
          <div className="score-row">
            <div className="score-label">
              <span>Dense Vector Sim</span>
              <span>{citation.vector_score.toFixed(3)}</span>
            </div>
            <div className="score-bar">
              <div
                className="score-fill"
                style={{ width: `${Math.min(100, Math.max(4, citation.vector_score * 100))}%` }}
              />
            </div>
          </div>
          <div className="score-row">
            <div className="score-label">
              <span>BM25 Lexical Score</span>
              <span>{citation.lexical_score.toFixed(3)}</span>
            </div>
            <div className="score-bar">
              <div
                className="score-fill"
                style={{ width: `${Math.min(100, Math.max(4, citation.lexical_score * 100))}%` }}
              />
            </div>
          </div>
        </div>

        <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
          <div style={{ fontSize: 11.5, fontWeight: 600, color: "var(--text-muted)" }}>
            Retrieved Chunk Text
          </div>
          <div className="snippet-box">{citation.snippet}</div>
        </div>
      </div>
    </aside>
  );
}
