"use client";

import { useMemo, useState } from "react";
import ReactFlow, {
  Background,
  Controls,
  MarkerType,
  type Edge,
  type Node,
  type NodeMouseHandler,
} from "reactflow";
import "reactflow/dist/style.css";
import type { AgentNode } from "../types/agent";

type NodeTypeKey = AgentNode["type"];

interface ThoughtGraphProps {
  nodes: AgentNode[];
  className?: string;
}

const NODE_STYLE_MAP: Record<
  NodeTypeKey,
  { bg: string; border: string; text: string; label: string }
> = {
  thought: {
    bg: "#DBEAFE",
    border: "#2563EB",
    text: "#1E3A8A",
    label: "Thought",
  },
  action: {
    bg: "#DCFCE7",
    border: "#16A34A",
    text: "#14532D",
    label: "Action",
  },
  observation: {
    bg: "#E2E8F0",
    border: "#475569",
    text: "#0F172A",
    label: "Observation",
  },
  critique: {
    bg: "#FFEDD5",
    border: "#EA580C",
    text: "#9A3412",
    label: "Critique",
  },
  final: {
    bg: "#EDE9FE",
    border: "#7C3AED",
    text: "#4C1D95",
    label: "Final",
  },
};

const getLevelMap = (items: AgentNode[]) => {
  const byId = new Map(items.map((n) => [n.id, n]));
  const memo = new Map<string, number>();

  const dfs = (id: string): number => {
    const hit = memo.get(id);
    if (hit !== undefined) return hit;
    const node = byId.get(id);
    if (!node || !node.parentId || !byId.has(node.parentId)) {
      memo.set(id, 0);
      return 0;
    }
    const level = dfs(node.parentId) + 1;
    memo.set(id, level);
    return level;
  };

  for (const item of items) dfs(item.id);
  return memo;
};

const getMetaRows = (node: AgentNode) => {
  if (node.type === "critique") {
    return [
      ["id", node.id],
      ["type", node.type],
      ["parentId", node.parentId ?? "null"],
      ["targetNodeId", node.targetNodeId],
    ] as const;
  }
  if (node.type === "final") {
    return [
      ["id", node.id],
      ["type", node.type],
      ["parentId", node.parentId ?? "null"],
      ["critiqueId", node.critiqueId],
    ] as const;
  }
  return [
    ["id", node.id],
    ["type", node.type],
    ["parentId", node.parentId ?? "null"],
  ] as const;
};

export default function ThoughtGraph({ nodes: items, className }: ThoughtGraphProps) {
  const [selectedNodeId, setSelectedNodeId] = useState<string | null>(null);

  const byId = useMemo(() => {
    return new Map(items.map((node) => [node.id, node]));
  }, [items]);

  const flow = useMemo(() => {
    const levelMap = getLevelMap(items);
    const levelBuckets = new Map<number, AgentNode[]>();

    for (const item of items) {
      const level = levelMap.get(item.id) ?? 0;
      const bucket = levelBuckets.get(level);
      if (bucket) bucket.push(item);
      else levelBuckets.set(level, [item]);
    }

    const levels = Array.from(levelBuckets.keys()).sort((a, b) => a - b);
    const flowNodes: Node[] = [];

    for (const level of levels) {
      const bucket = levelBuckets.get(level) ?? [];
      bucket.forEach((item, index) => {
        const styleInfo = NODE_STYLE_MAP[item.type];
        flowNodes.push({
          id: item.id,
          position: { x: level * 280, y: index * 140 },
          data: {
            label: `${styleInfo.label}\n${item.content.slice(0, 72)}${item.content.length > 72 ? "..." : ""}`,
          },
          sourcePosition: "right",
          targetPosition: "left",
          style: {
            whiteSpace: "pre-line",
            width: 240,
            borderRadius: 12,
            border: `2px solid ${styleInfo.border}`,
            background: styleInfo.bg,
            color: styleInfo.text,
            fontSize: 13,
            lineHeight: 1.4,
            padding: 10,
          },
        });
      });
    }

    const flowEdges: Edge[] = items
      .filter((item) => item.parentId && byId.has(item.parentId))
      .map((item) => ({
        id: `${item.parentId}-${item.id}`,
        source: item.parentId as string,
        target: item.id,
        markerEnd: { type: MarkerType.ArrowClosed },
        style: { strokeWidth: 1.6 },
      }));

    return { flowNodes, flowEdges };
  }, [items, byId]);

  const selectedNode = selectedNodeId ? byId.get(selectedNodeId) ?? null : null;

  const onNodeClick: NodeMouseHandler = (_, node) => {
    setSelectedNodeId(node.id);
  };

  return (
    <div className={className ?? "h-[640px] w-full"}>
      <div className="grid h-full w-full grid-cols-1 overflow-hidden rounded-xl border border-slate-200 bg-white lg:grid-cols-[1fr_320px]">
        <div className="h-full min-h-[420px]">
          <ReactFlow
            nodes={flow.flowNodes}
            edges={flow.flowEdges}
            fitView
            onNodeClick={onNodeClick}
            proOptions={{ hideAttribution: true }}
          >
            <Background gap={18} size={1} />
            <Controls />
          </ReactFlow>
        </div>
        <aside className="h-full border-l border-slate-200 bg-slate-50 p-4">
          {!selectedNode ? (
            <div className="text-sm text-slate-500">点击任意节点查看详情</div>
          ) : (
            <div className="space-y-4">
              <h3 className="text-sm font-semibold text-slate-800">Node Detail</h3>
              <p className="whitespace-pre-wrap rounded-md bg-white p-3 text-sm text-slate-700">
                {selectedNode.content}
              </p>
              <div className="space-y-2 rounded-md bg-white p-3 text-xs text-slate-600">
                {getMetaRows(selectedNode).map(([key, value]) => (
                  <div key={key} className="grid grid-cols-[92px_1fr] gap-2">
                    <span className="font-medium text-slate-800">{key}</span>
                    <span className="break-all">{value}</span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </aside>
      </div>
    </div>
  );
}
