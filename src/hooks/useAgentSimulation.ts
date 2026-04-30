import { useCallback, useEffect, useRef, useState } from "react";
import type { AgentNode, AgentState, CritiqueNode, FinalNode, NodeGraph, ThoughtNode, ThoughtNodeType } from "../types/agent";

const MAIN_BRANCH_ID = "main";
const BACKEND_CHAT_URL = "http://localhost:5000/api/agent/chat";

type BackendNode = {
  id?: string;
  type?: string;
  parentId?: string | null;
  content?: string;
  meta?: Record<string, unknown>;
};

const uid = (prefix: string) => `${prefix}-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;

const createGraph = (): NodeGraph => ({
  entryNodeId: null,
  activeNodeId: null,
  nodes: {},
  linearOrder: [],
  branches: {
    [MAIN_BRANCH_ID]: {
      id: MAIN_BRANCH_ID,
      name: "Main",
      rootNodeId: "",
      nodeIds: [],
    },
  },
  activeBranchId: MAIN_BRANCH_ID,
});

const createInitialState = (): AgentState => ({
  currentStage: "idle",
  history: [],
  finalAnswer: null,
  graph: createGraph(),
});

const appendNode = (state: AgentState, node: AgentNode): AgentState => {
  const activeBranchId = state.graph.activeBranchId;
  const activeBranch = activeBranchId ? state.graph.branches[activeBranchId] : undefined;
  const nextBranch =
    activeBranchId && activeBranch
      ? {
          ...activeBranch,
          rootNodeId: activeBranch.rootNodeId || node.id,
          nodeIds: [...activeBranch.nodeIds, node.id],
        }
      : undefined;

  return {
    ...state,
    history: [...state.history, node],
    graph: {
      ...state.graph,
      entryNodeId: state.graph.entryNodeId ?? node.id,
      activeNodeId: node.id,
      nodes: { ...state.graph.nodes, [node.id]: node },
      linearOrder: [...state.graph.linearOrder, node.id],
      branches:
        activeBranchId && nextBranch
          ? { ...state.graph.branches, [activeBranchId]: nextBranch }
          : state.graph.branches,
    },
  };
};

const sleep = (ms: number) => new Promise((resolve) => window.setTimeout(resolve, ms));

const toThoughtType = (value?: string): ThoughtNodeType => {
  if (value === "action" || value === "observation" || value === "thought") return value;
  return "thought";
};

const mapBackendNode = (node: BackendNode, fallbackParentId: string | null): AgentNode => {
  const id = node.id || uid("thought");
  const parentId = node.parentId ?? fallbackParentId;
  const content = node.content || "";

  if (node.type === "critique") {
    const targetNodeId = String(node.meta?.targetNodeId || parentId || "");
    const out: CritiqueNode = {
      id,
      content,
      type: "critique",
      parentId,
      targetNodeId,
    };
    return out;
  }

  if (node.type === "final") {
    const critiqueId = String(node.meta?.critiqueId || "");
    const out: FinalNode = {
      id,
      content,
      type: "final",
      parentId,
      critiqueId,
    };
    return out;
  }

  const out: ThoughtNode = {
    id,
    content,
    type: toThoughtType(node.type),
    parentId,
  };
  return out;
};

export const useAgentSimulation = () => {
  const [state, setState] = useState<AgentState>(() => createInitialState());
  const [isRunning, setIsRunning] = useState(false);
  const controllerRef = useRef<AbortController | null>(null);
  const runRef = useRef(0);

  const reset = useCallback(() => {
    runRef.current += 1;
    controllerRef.current?.abort();
    controllerRef.current = null;
    setIsRunning(false);
    setState(createInitialState());
  }, []);

  const start = useCallback(async (query: string) => {
    runRef.current += 1;
    const runId = runRef.current;
    controllerRef.current?.abort();

    const controller = new AbortController();
    controllerRef.current = controller;

    setIsRunning(true);

    let draft: AgentState = {
      ...createInitialState(),
      currentStage: "thinking",
    };
    setState(draft);

    try {
      const response = await fetch(BACKEND_CHAT_URL, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ query }),
        signal: controller.signal,
      });

      const payload = (await response.json()) as {
        success?: boolean;
        error?: string;
        data?: { nodes?: BackendNode[]; summary?: string };
      };

      if (!response.ok || !payload.success || !payload.data) {
        throw new Error(payload.error || `Request failed: ${response.status}`);
      }

      const nodes = payload.data.nodes || [];
      let lastNodeId: string | null = null;

      for (const rawNode of nodes) {
        if (controller.signal.aborted || runRef.current !== runId) return;
        const mapped = mapBackendNode(rawNode, lastNodeId);
        draft = appendNode(draft, mapped);
        if (mapped.type === "critique") draft = { ...draft, currentStage: "critiquing" };
        else if (mapped.type === "final") draft = { ...draft, currentStage: "finalized", finalAnswer: mapped.content };
        else draft = { ...draft, currentStage: "thinking" };
        setState(draft);
        lastNodeId = mapped.id;
        await sleep(120);
      }

      if (draft.currentStage !== "finalized") {
        draft = {
          ...draft,
          currentStage: "finalized",
          finalAnswer: payload.data.summary || draft.finalAnswer,
        };
        setState(draft);
      }
    } catch (error) {
      if (controller.signal.aborted || runRef.current !== runId) return;
      const targetNodeId = draft.graph.activeNodeId || "";
      const critiqueNode: CritiqueNode = {
        id: uid("critique"),
        content: error instanceof Error ? `Error: ${error.message}` : "Error: Request failed",
        type: "critique",
        parentId: draft.graph.activeNodeId,
        targetNodeId,
      };
      draft = appendNode(draft, critiqueNode);
      draft = { ...draft, currentStage: "critiquing" };
      setState(draft);
    } finally {
      if (runRef.current === runId) setIsRunning(false);
    }
  }, []);

  useEffect(() => {
    return () => {
      controllerRef.current?.abort();
    };
  }, []);

  return {
    state,
    isRunning,
    start,
    reset,
  };
};
