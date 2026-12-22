import { FileText, Mail, Plus, RotateCcw, StickyNote, Trash2 } from "lucide-react";
import type { SourceRecord, SourceType } from "../types";

interface SourceSidebarProps {
  sources: SourceRecord[];
  filter: SourceType | "all";
  onFilterChange: (filter: SourceType | "all") => void;
  onAddClick: () => void;
  onDelete: (sourceId: string) => void;
  onResetSample: () => void;
  loading: boolean;
}

const ICONS = {
  note: StickyNote,
  document: FileText,
  email: Mail,
};

export function SourceSidebar({
  sources,
  filter,
  onFilterChange,
  onAddClick,
  onDelete,
  onResetSample,
  loading,
}: SourceSidebarProps) {
  const counts = {
    all: sources.length,
    note: sources.filter((s) => s.source_type === "note").length,
    document: sources.filter((s) => s.source_type === "document").length,
    email: sources.filter((s) => s.source_type === "email").length,
  };

  const visible = filter === "all" ? sources : sources.filter((s) => s.source_type === filter);

  return (
    <aside className="sidebar">
      <div className="sidebar-top">
        <div className="sidebar-actions">
          <button className="btn-primary" onClick={onAddClick}>
            <Plus size={15} />
            Add Source
          </button>
          <button
            className="btn-icon"
            onClick={onResetSample}
            title="Reset to sample notes, docs, and emails"
            disabled={loading}
          >
            <RotateCcw size={14} />
          </button>
        </div>
        <div className="filter-row">
          {(["all", "note", "document", "email"] as const).map((key) => (
            <button
              key={key}
              className={`filter-chip ${filter === key ? "active" : ""}`}
              onClick={() => onFilterChange(key)}
            >
              {key === "all" ? "All" : `${key[0].toUpperCase()}${key.slice(1)}s`} ({counts[key]})
            </button>
          ))}
        </div>
      </div>

      <div className="source-list">
        {visible.length === 0 ? (
          <div style={{ padding: 16, textAlign: "center", fontSize: 12, color: "var(--text-dim)" }}>
            No {filter === "all" ? "sources" : `${filter}s`} indexed yet.
          </div>
        ) : (
          visible.map((src) => {
            const Icon = ICONS[src.source_type];
            return (
              <div key={src.source_id} className="source-card">
                <div className="source-card-head">
                  <span className={`source-badge ${src.source_type}`}>
                    <Icon size={11} />
                    {src.source_type}
                  </span>
                  <button
                    className="delete-btn"
                    onClick={() => onDelete(src.source_id)}
                    title={`Remove ${src.title}`}
                  >
                    <Trash2 size={12} />
                  </button>
                </div>
                <div className="source-title">{src.title}</div>
                <div className="source-preview">{src.preview}</div>
                <div className="source-meta">
                  <span>{src.date ?? src.filename}</span>
                  <span>{src.chunk_count} chunk{src.chunk_count === 1 ? "" : "s"}</span>
                </div>
              </div>
            );
          })
        )}
      </div>
    </aside>
  );
}
