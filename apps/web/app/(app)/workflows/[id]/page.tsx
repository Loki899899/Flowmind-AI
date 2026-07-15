"use client";

import { useCallback, useMemo, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import ReactFlow, {
  Background,
  BackgroundVariant,
  Controls,
  MiniMap,
  addEdge,
  useEdgesState,
  useNodesState,
  type Connection,
  type Edge,
  type Node,
  type NodeTypes,
  MarkerType,
} from "reactflow";
import "reactflow/dist/style.css";
import { Save, Play, Download, Loader2, ArrowLeft, Sparkles } from "lucide-react";
import { toast } from "sonner";
import { api, ApiError } from "@/lib/api";
import type { NodeType, WorkflowDetail } from "@/lib/types";
import { NODE_META } from "@/components/workflow/node-meta";
import { FlowNode, type FlowNodeData } from "@/components/workflow/flow-node";
import { NodePalette } from "@/components/workflow/palette";
import { NodeConfigPanel } from "@/components/workflow/node-config-panel";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from "@/components/ui/dialog";

const nodeTypes: NodeTypes = { flowNode: FlowNode };

let nodeCounter = 0;

function toFlowNodes(workflow: WorkflowDetail): Node<FlowNodeData>[] {
  return workflow.nodes.map((n, i) => ({
    id: n.node_key,
    type: "flowNode",
    position: { x: n.position_x || i * 260, y: n.position_y || 120 },
    data: { type: n.type, label: n.label, config: n.config },
  }));
}

function toFlowEdges(workflow: WorkflowDetail): Edge[] {
  return workflow.edges.map((e) => ({
    id: `${e.source_node_key}-${e.target_node_key}-${e.label ?? ""}`,
    source: e.source_node_key,
    target: e.target_node_key,
    label: e.label ?? undefined,
    animated: true,
    markerEnd: { type: MarkerType.ArrowClosed },
    style: { stroke: "rgba(255,255,255,0.35)" },
    data: { condition: e.condition ?? null },
  }));
}

export default function WorkflowBuilderPage() {
  const params = useParams<{ id: string }>();
  const workflowId = params.id;

  const { data: workflow, isLoading } = useQuery({
    queryKey: ["workflow", workflowId],
    queryFn: () => api.workflows.get(workflowId),
  });

  if (isLoading || !workflow) {
    return (
      <div className="flex h-full items-center justify-center">
        <Loader2 className="size-6 animate-spin text-primary" />
      </div>
    );
  }

  // Keying by id+version forces a clean remount (fresh nodes/edges state)
  // whenever we load a different workflow or reload after a server-side save.
  return <WorkflowBuilder key={`${workflow.id}-${workflow.version}`} workflowId={workflowId} initial={workflow} />;
}

function WorkflowBuilder({ workflowId, initial }: { workflowId: string; initial: WorkflowDetail }) {
  const router = useRouter();
  const queryClient = useQueryClient();

  const [nodes, setNodes, onNodesChange] = useNodesState<FlowNodeData>(toFlowNodes(initial));
  const [edges, setEdges, onEdgesChange] = useEdgesState(toFlowEdges(initial));
  const [selectedNodeId, setSelectedNodeId] = useState<string | null>(null);
  const [runOpen, setRunOpen] = useState(false);
  const [inputText, setInputText] = useState("Customer complaint: my invoice was charged twice, please help.");
  const [inputPayload, setInputPayload] = useState('{\n  "email": "customer@example.com"\n}');

  const onConnect = useCallback(
    (connection: Connection) =>
      setEdges((eds) =>
        addEdge(
          { ...connection, animated: true, markerEnd: { type: MarkerType.ArrowClosed }, style: { stroke: "rgba(255,255,255,0.35)" } },
          eds
        )
      ),
    [setEdges]
  );

  const onEdgeDoubleClick = useCallback(
    (_: React.MouseEvent, edge: Edge) => {
      const cycle: Record<string, string | undefined> = { undefined: "true", true: "false", false: undefined };
      const current = String(edge.label ?? "undefined");
      const next = cycle[current];
      setEdges((eds) =>
        eds.map((e) =>
          e.id === edge.id
            ? { ...e, label: next, data: { condition: next ? { branch: next } : null } }
            : e
        )
      );
      toast.info(next ? `Edge branch set to "${next}"` : "Edge branch cleared");
    },
    [setEdges]
  );

  function addNode(type: NodeType) {
    nodeCounter += 1;
    const key = `${type}_${Date.now().toString(36)}${nodeCounter}`;
    const meta = NODE_META[type];
    const newNode: Node<FlowNodeData> = {
      id: key,
      type: "flowNode",
      position: { x: 120 + (nodeCounter % 5) * 40, y: 100 + (nodeCounter % 6) * 70 },
      data: { type, label: meta.label, config: meta.defaultConfig },
    };
    setNodes((nds) => [...nds, newNode]);
    setSelectedNodeId(key);
  }

  function updateNode(nodeId: string, patch: Partial<FlowNodeData>) {
    setNodes((nds) => nds.map((n) => (n.id === nodeId ? { ...n, data: { ...n.data, ...patch } } : n)));
  }

  function deleteNode(nodeId: string) {
    setNodes((nds) => nds.filter((n) => n.id !== nodeId));
    setEdges((eds) => eds.filter((e) => e.source !== nodeId && e.target !== nodeId));
    setSelectedNodeId(null);
  }

  const selectedNode = useMemo(() => nodes.find((n) => n.id === selectedNodeId) ?? null, [nodes, selectedNodeId]);

  const saveMutation = useMutation({
    mutationFn: () =>
      api.workflows.saveGraph(workflowId, {
        nodes: nodes.map((n) => ({
          node_key: n.id,
          type: n.data.type,
          label: n.data.label,
          position_x: n.position.x,
          position_y: n.position.y,
          config: n.data.config,
        })),
        edges: edges.map((e) => ({
          source_node_key: e.source,
          target_node_key: e.target,
          label: (e.label as string) ?? null,
          condition: (e.data as { condition?: Record<string, unknown> | null } | undefined)?.condition ?? null,
        })),
        viewport: {},
      }),
    onSuccess: () => {
      toast.success("Workflow saved");
      queryClient.invalidateQueries({ queryKey: ["workflow", workflowId] });
      queryClient.invalidateQueries({ queryKey: ["workflows"] });
    },
    onError: (err) => toast.error(err instanceof ApiError ? err.message : "Save failed"),
  });

  const activateMutation = useMutation({
    mutationFn: (status: string) => api.workflows.update(workflowId, { status }),
    onSuccess: () => {
      toast.success("Status updated");
      queryClient.invalidateQueries({ queryKey: ["workflow", workflowId] });
    },
  });

  const runMutation = useMutation({
    mutationFn: async () => {
      let payload: Record<string, unknown> = {};
      try {
        payload = inputPayload.trim() ? JSON.parse(inputPayload) : {};
      } catch {
        throw new Error("Input payload must be valid JSON");
      }
      return api.workflows.run(workflowId, { input_text: inputText, input_payload: payload });
    },
    onSuccess: (res) => {
      toast.success("Execution queued");
      setRunOpen(false);
      router.push(`/executions/${res.execution_id}`);
    },
    onError: (err) => toast.error(err instanceof Error ? err.message : "Run failed"),
  });

  async function handleExport() {
    const data = await api.workflows.export(workflowId);
    const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${initial.name}.json`;
    a.click();
    URL.revokeObjectURL(url);
  }

  return (
    <div className="-m-6 flex h-[calc(100vh-3.5rem)] flex-col">
      <div className="flex items-center justify-between border-b border-border bg-black/20 px-4 py-2.5">
        <div className="flex items-center gap-3">
          <Button variant="ghost" size="icon" onClick={() => router.push("/workflows")}>
            <ArrowLeft className="size-4" />
          </Button>
          <div>
            <p className="text-sm font-semibold">{initial.name}</p>
            <p className="text-[11px] text-muted-foreground">{nodes.length} nodes · {edges.length} edges</p>
          </div>
        </div>
        <div className="flex items-center gap-2">
          <Select defaultValue={initial.status} onValueChange={(v) => activateMutation.mutate(v)}>
            <SelectTrigger className="w-28">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              {["draft", "active", "paused", "archived"].map((s) => (
                <SelectItem key={s} value={s}>
                  {s}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
          <Button variant="outline" size="sm" onClick={handleExport}>
            <Download /> Export
          </Button>
          <Button variant="outline" size="sm" onClick={() => saveMutation.mutate()} disabled={saveMutation.isPending}>
            {saveMutation.isPending ? <Loader2 className="animate-spin" /> : <Save />}
            Save
          </Button>
          <Button size="sm" onClick={() => setRunOpen(true)}>
            <Play /> Run
          </Button>
        </div>
      </div>

      <div className="flex flex-1 overflow-hidden">
        <NodePalette onAdd={addNode} />
        <div className="relative flex-1">
          <ReactFlow
            nodes={nodes}
            edges={edges}
            onNodesChange={onNodesChange}
            onEdgesChange={onEdgesChange}
            onConnect={onConnect}
            onEdgeDoubleClick={onEdgeDoubleClick}
            onNodeClick={(_, node) => setSelectedNodeId(node.id)}
            onPaneClick={() => setSelectedNodeId(null)}
            nodeTypes={nodeTypes}
            fitView
            proOptions={{ hideAttribution: true }}
          >
            <Background variant={BackgroundVariant.Dots} gap={20} size={1} color="rgba(255,255,255,0.08)" />
            <Controls className="!bg-transparent [&>button]:!border-border [&>button]:!bg-[#121218] [&>button]:!fill-white [&>button]:!text-white" />
            <MiniMap
              className="!bg-[#121218] !border !border-border"
              maskColor="rgba(0,0,0,0.6)"
              nodeColor={(n) => NODE_META[(n.data as FlowNodeData).type]?.color ?? "#888"}
            />
          </ReactFlow>
          {nodes.length === 0 && (
            <div className="pointer-events-none absolute inset-0 flex items-center justify-center">
              <div className="flex flex-col items-center gap-2 text-center">
                <Sparkles className="size-8 text-muted-foreground/40" />
                <p className="text-sm text-muted-foreground">Add a node from the palette to get started</p>
              </div>
            </div>
          )}
        </div>
        {selectedNode && (
          <NodeConfigPanel key={selectedNode.id} node={selectedNode} onChange={updateNode} onDelete={deleteNode} onClose={() => setSelectedNodeId(null)} />
        )}
      </div>

      <Dialog open={runOpen} onOpenChange={setRunOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Run workflow</DialogTitle>
          </DialogHeader>
          <div className="space-y-4">
            <div className="space-y-1.5">
              <Label htmlFor="run-text">Input text</Label>
              <Textarea id="run-text" rows={3} value={inputText} onChange={(e) => setInputText(e.target.value)} />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="run-payload">Input payload (JSON)</Label>
              <Textarea id="run-payload" rows={4} className="text-[11px]" value={inputPayload} onChange={(e) => setInputPayload(e.target.value)} />
            </div>
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setRunOpen(false)}>
              Cancel
            </Button>
            <Button onClick={() => runMutation.mutate()} disabled={runMutation.isPending}>
              {runMutation.isPending && <Loader2 className="animate-spin" />}
              <Play /> Run now
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
