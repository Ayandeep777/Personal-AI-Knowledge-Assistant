import { AlertTriangle, ArrowRight, CheckCircle2, Clock, Link2, Sparkles } from "lucide-react";
import type { InsightsDashboardResponse } from "../types";

interface InsightsViewProps {
  data: InsightsDashboardResponse | null;
  onAskQuestion: (q: string) => void;
}

const INSIGHT_META = {
  conflict: { label: "Conflict / Risk", icon: AlertTriangle, color: "var(--conflict-color)" },
  timeline: { label: "Timeline Shift", icon: Clock, color: "var(--email-color)" },
  connection: { label: "Cross-Source Match", icon: Link2, color: "var(--doc-color)" },
  action_item: { label: "Action Item", icon: CheckCircle2, color: "var(--note-color)" },
};

export function InsightsView({ data, onAskQuestion }: InsightsViewProps) {
  if (!data) {
    return (
      <div className="insights-view">
        <div style={{ color: "var(--text-muted)", fontSize: 13 }}>Analyzing cross-source knowledge graph...</div>
      </div>
    );
  }

  return (
    <div className="insights-view">
      <div>
        <h2 style={{ margin: 0, fontSize: 21, fontWeight: 700, display: "flex", alignItems: "center", gap: 8 }}>
          <Sparkles size={18} color="#a5b4fc" />
          Cross-Source Insights Dashboard
        </h2>
        <p style={{ margin: "4px 0 0", fontSize: 13, color: "var(--text-muted)" }}>
          Synthesized automatically across your personal notes, documents, and email threads.
        </p>
      </div>

      <div className="kpi-grid">
        <div className="kpi-card">
          <span className="kpi-label">Indexed Sources</span>
          <span className="kpi-val">{data.total_sources}</span>
        </div>
        <div className="kpi-card">
          <span className="kpi-label">Vector Chunks</span>
          <span className="kpi-val">{data.total_chunks}</span>
        </div>
        <div className="kpi-card">
          <span className="kpi-label">Notes / Docs</span>
          <span className="kpi-val">
            {data.source_breakdown.note ?? 0} / {data.source_breakdown.document ?? 0}
          </span>
        </div>
        <div className="kpi-card">
          <span className="kpi-label">Email Threads</span>
          <span className="kpi-val">{data.source_breakdown.email ?? 0}</span>
        </div>
      </div>

      <div className="insights-grid">
        {data.insights.map((ins, i) => {
          const meta = INSIGHT_META[ins.kind];
          const Icon = meta.icon;
          return (
            <div key={i} className="insight-card">
              <div style={{ display: "flex", alignItems: "center", gap: 6, fontSize: 11, fontWeight: 600, color: meta.color, textTransform: "uppercase", letterSpacing: "0.04em" }}>
                <Icon size={13} />
                {meta.label}
              </div>
              <div style={{ fontSize: 14.5, fontWeight: 600 }}>{ins.title}</div>
              <div style={{ fontSize: 13, color: "var(--text-muted)", lineHeight: 1.5 }}>{ins.detail}</div>
              <button
                className="followup-btn"
                style={{ alignSelf: "flex-start", display: "inline-flex", alignItems: "center", gap: 5, marginTop: 4 }}
                onClick={() => onAskQuestion(data.suggested_questions[i] ?? ins.title)}
              >
                Explore with citations <ArrowRight size={12} />
              </button>
            </div>
          );
        })}
      </div>

      <div className="insight-card">
        <div style={{ fontSize: 13, fontWeight: 600 }}>Frequently Indexed Concepts</div>
        <div className="topic-cloud">
          {data.topics.map((t) => (
            <button
              key={t.term}
              className="topic-tag"
              style={{ cursor: "pointer" }}
              onClick={() => onAskQuestion(`What do my notes, documents, and emails say about ${t.term}?`)}
            >
              {t.term}
              <span>{t.count}</span>
            </button>
          ))}
        </div>
      </div>
    </div>
  );
}
