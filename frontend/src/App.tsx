import { useCallback, useEffect, useState } from "react";
import {
  deleteSource,
  fetchHealth,
  fetchInsights,
  fetchSources,
  queryAssistant,
  resetSampleData,
} from "./api";
import { ChatView } from "./components/ChatView";
import { CitationDrawer } from "./components/CitationDrawer";
import { Header } from "./components/Header";
import { InsightsView } from "./components/InsightsView";
import { SourceSidebar } from "./components/SourceSidebar";
import { UploadModal } from "./components/UploadModal";
import type {
  ChatTurn,
  Citation,
  HealthResponse,
  InsightsDashboardResponse,
  RagMode,
  SourceRecord,
  SourceType,
} from "./types";

const DEFAULT_QUESTIONS = [
  "When is the Atlas beta launch and what's blocking it?",
  "Are we within the Q4 budget for Project Atlas?",
  "Compare my solar quotes, warranties, and deadlines.",
  "What do my notes and emails say about improving RAG retrieval?",
];

export default function App() {
  const [activeTab, setActiveTab] = useState<"chat" | "insights">("chat");
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [sources, setSources] = useState<SourceRecord[]>([]);
  const [filter, setFilter] = useState<SourceType | "all">("all");
  const [mode, setMode] = useState<RagMode>("local");
  const [turns, setTurns] = useState<ChatTurn[]>([]);
  const [selectedCitation, setSelectedCitation] = useState<Citation | null>(null);
  const [insightsData, setInsightsData] = useState<InsightsDashboardResponse | null>(null);
  const [uploadOpen, setUploadOpen] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const refreshAll = useCallback(async () => {
    try {
      const [h, s, ins] = await Promise.all([fetchHealth(), fetchSources(), fetchInsights()]);
      setHealth(h);
      setSources(s);
      setInsightsData(ins);
      setError(null);
    } catch (err) {
      setError(
        err instanceof Error
          ? `${err.message} — Make sure the FastAPI backend is running on port 8000.`
          : "Unable to connect to the backend API."
      );
    }
  }, []);

  useEffect(() => {
    refreshAll();
  }, [refreshAll]);

  async function handleSend(question: string, scope: SourceType[]) {
    setActiveTab("chat");
    setError(null);
    const userTurn: ChatTurn = { id: `u_${Date.now()}`, role: "user", content: question };
    setTurns((prev) => [...prev, userTurn]);
    setLoading(true);
    try {
      const res = await queryAssistant({ question, source_types: scope, mode, top_k: 6 });
      const botTurn: ChatTurn = {
        id: `a_${Date.now()}`,
        role: "assistant",
        content: res.answer,
        response: res,
      };
      setTurns((prev) => [...prev, botTurn]);
      if (res.citations.length > 0) {
        setSelectedCitation(res.citations[0]);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Query failed.");
    } finally {
      setLoading(false);
    }
  }

  async function handleDelete(sourceId: string) {
    try {
      await deleteSource(sourceId);
      await refreshAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to delete source.");
    }
  }

  async function handleResetSample() {
    setLoading(true);
    try {
      await resetSampleData();
      setTurns([]);
      setSelectedCitation(null);
      await refreshAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to reset sample data.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="app-shell">
      <Header
        activeTab={activeTab}
        onTabChange={setActiveTab}
        health={health}
        mode={mode}
        onModeChange={setMode}
      />

      <main className={`workspace ${selectedCitation && activeTab === "chat" ? "" : "no-drawer"}`}>
        <SourceSidebar
          sources={sources}
          filter={filter}
          onFilterChange={setFilter}
          onAddClick={() => setUploadOpen(true)}
          onDelete={handleDelete}
          onResetSample={handleResetSample}
          loading={loading}
        />

        {activeTab === "chat" ? (
          <ChatView
            turns={turns}
            loading={loading}
            error={error}
            selectedCitation={selectedCitation}
            suggestedQuestions={insightsData?.suggested_questions ?? DEFAULT_QUESTIONS}
            onSend={handleSend}
            onSelectCitation={setSelectedCitation}
          />
        ) : (
          <InsightsView
            data={insightsData}
            onAskQuestion={(q) => handleSend(q, ["note", "document", "email"])}
          />
        )}

        {selectedCitation && activeTab === "chat" && (
          <CitationDrawer citation={selectedCitation} onClose={() => setSelectedCitation(null)} />
        )}
      </main>

      {uploadOpen && <UploadModal onClose={() => setUploadOpen(false)} onSuccess={refreshAll} />}
    </div>
  );
}
