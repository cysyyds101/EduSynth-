"use client";

import { lazy, Suspense, useEffect, useMemo, useState } from "react";
import type { AgentNode } from "../types/agent";
import { useAgentSimulation } from "../hooks/useAgentSimulation";

const ThoughtGraph = lazy(() => import("../components/ThoughtGraph"));

export default function Page() {
  const { state, isRunning, start, reset } = useAgentSimulation();
  const [query, setQuery] = useState("");
  const [debouncedQuery, setDebouncedQuery] = useState("");
  const [visibleNodes, setVisibleNodes] = useState<AgentNode[]>([]);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      setDebouncedQuery(query.trim());
    }, 500);
    return () => window.clearTimeout(timer);
  }, [query]);

  useEffect(() => {
    if (!debouncedQuery) {
      reset();
      setVisibleNodes([]);
      return;
    }
    setVisibleNodes([]);
    start(debouncedQuery);
  }, [debouncedQuery, reset, start]);

  useEffect(() => {
    const history = state.history;
    setVisibleNodes((prev) => {
      const existing = new Map(prev.map((node) => [node.id, node]));
      const valid = new Set(history.map((node) => node.id));

      for (const id of Array.from(existing.keys())) {
        if (!valid.has(id)) existing.delete(id);
      }

      if (history.length === 0) return [];
      if (existing.size === 0) return [history[0]];

      const next = history.find((node) => !existing.has(node.id));
      if (!next) return history.filter((node) => existing.has(node.id));

      existing.set(next.id, next);
      return history.filter((node) => existing.has(node.id));
    });
  }, [state.history]);

  const finalAnswer = useMemo(() => state.finalAnswer ?? "等待结果...", [state.finalAnswer]);

  return (
    <main className="mx-auto flex min-h-screen w-full max-w-7xl flex-col gap-4 p-4 md:p-6">
      <section className="rounded-xl border border-slate-200 bg-white p-4">
        <label htmlFor="query" className="mb-2 block text-sm font-medium text-slate-800">
          Query
        </label>
        <input
          id="query"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="输入问题后停止 500ms 自动开始模拟..."
          className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm outline-none focus:border-slate-500"
        />
        <div className="mt-3 flex flex-wrap gap-3 text-xs text-slate-600">
          <span>阶段: {state.currentStage}</span>
          <span>节点: {visibleNodes.length}</span>
          <span>状态: {isRunning ? "运行中" : "空闲"}</span>
        </div>
      </section>

      <section className="rounded-xl border border-slate-200 bg-white p-4">
        <h2 className="mb-2 text-sm font-semibold text-slate-800">Final Answer</h2>
        <p className="text-sm text-slate-700">{finalAnswer}</p>
      </section>

      <section className="flex-1 rounded-xl border border-slate-200 bg-white p-2 md:p-4">
        <Suspense
          fallback={<div className="flex h-[640px] items-center justify-center text-sm text-slate-500">Loading graph...</div>}
        >
          <ThoughtGraph nodes={visibleNodes} />
        </Suspense>
      </section>
    </main>
  );
}

