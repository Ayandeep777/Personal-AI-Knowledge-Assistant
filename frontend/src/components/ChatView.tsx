import { useEffect, useRef, useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  FileText,
  Link2,
  Mail,
  Send,
  Sparkles,
  StickyNote,
} from "lucide-react";
import type { ChatTurn, Citation, SourceType } from "../types";

interface ChatViewProps {
  turns: ChatTurn[];
  loading: boolean;
  error: string | null;
  selectedCitation: Citation | null;
  suggestedQuestions: string[];
  onSend: (question: string, scope: SourceType[]) => void;
  onSelectCitation: (citation: Citation) => void;
}

const SOURCE_ICONS = {
  note: StickyNote,
  document: FileText,
  email: Mail,
};

const INSIGHT_ICONS = {
  conflict: { icon: AlertTriangle, color: "var(--conflict-color)" },
  timeline: { icon: Clock, color: "var(--email-color)" },
  connection: { icon: Link2, color: "var(--doc-color)" },
  action_item: { icon: CheckCircle2, color: "var(--note-color)" },
};

function renderFormattedText(
  text: string,
  citations: Citation[],
  selectedCitation: Citation | null,
  onSelectCitation: (c: Citation) => void
) {
  const parts = text.split(/(\[\d+\]|\*\*[^*]+\*\*)/g);
  return parts.map((part, idx) => {
    const citeMatch = part.match(/^\[(\d+)\]$/);
    if (citeMatch) {
      const num = Number(citeMatch[1]);
      const found = citations.find((c) => c.index === num);
      if (found) {
        return (
          <button
            key={idx}
            type="button"
            className={`cite-inline ${selectedCitation?.chunk_id === found.chunk_id ? "selected" : ""}`}
            onClick={() => onSelectCitation(found)}
            title={`${found.title} (${found.source_type})`}
          >
            {num}
          </button>
        );
      }
    }
    const boldMatch = part.match(/^\*\*([^*]+)\*\*$/);
    if (boldMatch) {
      return <strong key={idx}>{boldMatch[1]}</strong>;
    }
    return <span key={idx}>{part}</span>;
  });
}

function AnswerMarkdown({
  content,
  citations,
  selectedCitation,
  onSelectCitation,
}: {
  content: string;
  citations: Citation[];
  selectedCitation: Citation | null;
  onSelectCitation: (c: Citation) => void;
}) {
  const blocks = content.split(/\n{2,}/);
  return (
    <div className="answer-body">
      {blocks.map((block, bIdx) => {
        const lines = block.split("\n").filter((l) => l.trim().length > 0);
        const isList = lines.every((l) => l.trim().startsWith("- "));
        if (isList) {
          return (
            <ul key={bIdx}>
              {lines.map((line, lIdx) => (
                <li key={lIdx}>
                  {renderFormattedText(line.trim().slice(2), citations, selectedCitation, onSelectCitation)}
                </li>
              ))}
            </ul>
          );
        }
        return (
          <p key={bIdx}>
            {renderFormattedText(block.replace(/\n/g, " "), citations, selectedCitation, onSelectCitation)}
          </p>
        );
      })}
    </div>
  );
}

export function ChatView({
  turns,
  loading,
  error,
  selectedCitation,
  suggestedQuestions,
  onSend,
  onSelectCitation,
}: ChatViewProps) {
  const [input, setInput] = useState("");
  const [scope, setScope] = useState<SourceType[]>(["note", "document", "email"]);
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [turns, loading]);

  function toggleScope(type: SourceType) {
    setScope((prev) => {
      if (prev.includes(type)) {
        return prev.length === 1 ? prev : prev.filter((t) => t !== type);
      }
      return [...prev, type];
    });
  }

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    const q = input.trim();
    if (!q || loading) return;
    setInput("");
    onSend(q, scope);
  }

  return (
    <section className="center-pane">
      <div className="chat-scroll">
        {turns.length === 0 ? (
          <div className="empty-hero">
            <span className="hero-badge">
              <Sparkles size={12} />
              Hybrid Vector + BM25 RRF Retrieval
            </span>
            <h1>Ask anything across your notes, documents, and emails.</h1>
            <p>
              Every answer is grounded in your indexed knowledge base with clickable inline citations,
              retrieval score breakdowns, and automatic cross-source conflict &amp; timeline detection.
            </p>
            <div className="prompt-grid">
              {suggestedQuestions.map((q) => (
                <button
                  key={q}
                  className="prompt-card"
                  onClick={() => onSend(q, scope)}
                >
                  <span>{q}</span>
                  <span className="prompt-card-meta">Ask with cross-source citations →</span>
                </button>
              ))}
            </div>
          </div>
        ) : (
          turns.map((turn) =>
            turn.role === "user" ? (
              <div key={turn.id} className="msg-user">
                {turn.content}
              </div>
            ) : (
              <div key={turn.id} className="msg-assistant">
                {turn.response && (
                  <div className="assistant-meta">
                    <span className="meta-tag">{turn.response.mode_used} mode</span>
                    <span className="meta-tag">{turn.response.vector_backend}</span>
                    <span className="meta-tag">{turn.response.latency_ms} ms</span>
                    <span className="meta-tag">
                      {turn.response.source_breakdown.note ?? 0} notes ·{" "}
                      {turn.response.source_breakdown.document ?? 0} docs ·{" "}
                      {turn.response.source_breakdown.email ?? 0} emails
                    </span>
                  </div>
                )}

                <AnswerMarkdown
                  content={turn.content}
                  citations={turn.response?.citations ?? []}
                  selectedCitation={selectedCitation}
                  onSelectCitation={onSelectCitation}
                />

                {turn.response && turn.response.insights.length > 0 && (
                  <div className="insight-strip">
                    {turn.response.insights.map((ins, i) => {
                      const meta = INSIGHT_ICONS[ins.kind];
                      const Icon = meta.icon;
                      return (
                        <div key={i} className={`insight-mini ${ins.kind}`}>
                          <div className="insight-mini-title" style={{ color: meta.color }}>
                            <Icon size={12} />
                            {ins.title}
                          </div>
                          <div className="insight-mini-detail">{ins.detail}</div>
                        </div>
                      );
                    })}
                  </div>
                )}

                {turn.response && turn.response.citations.length > 0 && (
                  <div className="citation-chips">
                    {turn.response.citations.map((c) => {
                      const Icon = SOURCE_ICONS[c.source_type];
                      return (
                        <button
                          key={c.chunk_id}
                          className={`cite-chip ${selectedCitation?.chunk_id === c.chunk_id ? "selected" : ""}`}
                          onClick={() => onSelectCitation(c)}
                        >
                          <strong style={{ color: "var(--accent-text)" }}>[{c.index}]</strong>
                          <Icon size={11} />
                          <span>{c.title}</span>
                          <span style={{ opacity: 0.65 }}>{Math.round(c.score * 100)}%</span>
                        </button>
                      );
                    })}
                  </div>
                )}

                {turn.response && turn.response.follow_up_questions.length > 0 && (
                  <div className="followup-row">
                    {turn.response.follow_up_questions.map((fq) => (
                      <button key={fq} className="followup-btn" onClick={() => onSend(fq, scope)}>
                        {fq}
                      </button>
                    ))}
                  </div>
                )}
              </div>
            )
          )
        )}

        {loading && (
          <div className="msg-assistant" style={{ color: "var(--text-muted)", fontSize: 13 }}>
            Searching vector store &amp; fusing BM25 rankings for cited insights...
          </div>
        )}
        {error && <div className="error-banner">{error}</div>}
        <div ref={bottomRef} />
      </div>

      <div className="composer-wrap">
        <form className="composer" onSubmit={handleSubmit}>
          <div className="composer-row">
            <input
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Ask a question across your personal notes, documents, and emails..."
            />
            <button
              type="submit"
              className="btn-primary"
              style={{ flex: "none", padding: "8px 14px" }}
              disabled={loading || !input.trim()}
            >
              <Send size={14} />
              Ask
            </button>
          </div>
          <div className="composer-controls">
            <div className="scope-pills">
              <span>Scope:</span>
              {(["note", "document", "email"] as SourceType[]).map((t) => (
                <button
                  key={t}
                  type="button"
                  className={`scope-pill ${scope.includes(t) ? "active" : ""}`}
                  onClick={() => toggleScope(t)}
                >
                  {t}s
                </button>
              ))}
            </div>
            <span>Click any [n] citation to inspect chunk &amp; RRF scores</span>
          </div>
        </form>
      </div>
    </section>
  );
}
