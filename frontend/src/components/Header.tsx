import { BrainCircuit, MessageSquareText, Sparkles } from "lucide-react";
import type { HealthResponse, RagMode } from "../types";

interface HeaderProps {
  activeTab: "chat" | "insights";
  onTabChange: (tab: "chat" | "insights") => void;
  health: HealthResponse | null;
  mode: RagMode;
  onModeChange: (mode: RagMode) => void;
}

export function Header({ activeTab, onTabChange, health, mode, onModeChange }: HeaderProps) {
  return (
    <header className="top-header">
      <div className="brand">
        <div className="brand-icon">
          <BrainCircuit size={18} />
        </div>
        <div>
          <div className="brand-title">Personal AI Knowledge Assistant</div>
          <div className="brand-sub">Hybrid Vector + BM25 RAG · Notes, Docs &amp; Emails</div>
        </div>
      </div>

      <nav className="header-tabs" aria-label="Workspace views">
        <button
          className={`tab-btn ${activeTab === "chat" ? "active" : ""}`}
          onClick={() => onTabChange("chat")}
        >
          <MessageSquareText size={14} />
          Ask &amp; Cite
        </button>
        <button
          className={`tab-btn ${activeTab === "insights" ? "active" : ""}`}
          onClick={() => onTabChange("insights")}
        >
          <Sparkles size={14} />
          Cross-Source Insights
        </button>
      </nav>

      <div className="header-status">
        {health && (
          <>
            <span className="pill live" title="Active vector store backend">
              <span className="pill-dot" />
              {health.vector_backend} · {health.chunk_count} chunks
            </span>
            <select
              className="mode-select"
              value={mode}
              onChange={(e) => onModeChange(e.target.value as RagMode)}
              title="Select RAG synthesis mode"
            >
              <option value="local">Local (Offline)</option>
              {health.available_modes.includes("gemini") && <option value="gemini">Gemini API</option>}
              {health.available_modes.includes("openai") && <option value="openai">OpenAI API</option>}
            </select>
          </>
        )}
      </div>
    </header>
  );
}
