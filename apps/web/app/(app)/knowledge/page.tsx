"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { motion } from "framer-motion";
import { BookOpen, Plus, Search, Trash2, Loader2, FileText } from "lucide-react";
import { toast } from "sonner";
import { api, ApiError } from "@/lib/api";
import type { RetrievedChunk } from "@/lib/types";
import { Card } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Badge } from "@/components/ui/badge";
import { Skeleton } from "@/components/ui/skeleton";
import { EmptyState } from "@/components/ui/empty-state";
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from "@/components/ui/dialog";
import { MarkdownViewer } from "@/components/ui/markdown-viewer";
import { formatRelativeTime } from "@/lib/utils";

export default function KnowledgePage() {
  const queryClient = useQueryClient();
  const [creating, setCreating] = useState(false);
  const [title, setTitle] = useState("");
  const [content, setContent] = useState("# New Document\n\nWrite your knowledge base content in Markdown...");
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<RetrievedChunk[] | null>(null);
  const [previewId, setPreviewId] = useState<string | null>(null);

  const documents = useQuery({ queryKey: ["knowledge-documents"], queryFn: api.knowledge.list });
  const previewDoc = useQuery({
    queryKey: ["knowledge-document", previewId],
    queryFn: () => api.knowledge.get(previewId!),
    enabled: !!previewId,
  });

  const createMutation = useMutation({
    mutationFn: () => api.knowledge.create({ title, content }),
    onSuccess: () => {
      toast.success("Document indexed into pgvector");
      queryClient.invalidateQueries({ queryKey: ["knowledge-documents"] });
      setCreating(false);
      setTitle("");
    },
    onError: (err) => toast.error(err instanceof ApiError ? err.message : "Failed to index document"),
  });

  const deleteMutation = useMutation({
    mutationFn: (id: string) => api.knowledge.remove(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["knowledge-documents"] });
    },
  });

  const searchMutation = useMutation({
    mutationFn: () => api.knowledge.search(query, 5),
    onSuccess: (res) => setResults(res.results),
    onError: (err) => toast.error(err instanceof ApiError ? err.message : "Search failed"),
  });

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-semibold tracking-tight">Knowledge Base</h1>
          <p className="text-sm text-muted-foreground">Markdown documents, chunked and embedded into pgvector for semantic retrieval.</p>
        </div>
        <Button onClick={() => setCreating(true)}>
          <Plus /> Add Document
        </Button>
      </div>

      <Card className="p-5">
        <p className="mb-3 text-sm font-semibold">Semantic Search Playground</p>
        <div className="flex gap-2">
          <div className="relative flex-1">
            <Search className="absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted-foreground" />
            <Input
              placeholder="Ask a question about your knowledge base..."
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && query && searchMutation.mutate()}
              className="pl-9"
            />
          </div>
          <Button onClick={() => searchMutation.mutate()} disabled={!query || searchMutation.isPending}>
            {searchMutation.isPending && <Loader2 className="animate-spin" />}
            Search
          </Button>
        </div>
        {results && (
          <div className="mt-4 space-y-2">
            {results.length === 0 && <p className="text-xs text-muted-foreground">No chunks found.</p>}
            {results.map((chunk, i) => (
              <motion.div
                key={i}
                initial={{ opacity: 0, x: -8 }}
                animate={{ opacity: 1, x: 0 }}
                transition={{ delay: i * 0.05 }}
                className="rounded-lg border border-border bg-white/[0.02] p-3"
              >
                <div className="mb-1.5 flex items-center justify-between">
                  <p className="text-xs font-semibold">{chunk.document_title}</p>
                  <div className="flex items-center gap-2">
                    <div className="h-1.5 w-20 overflow-hidden rounded-full bg-white/10">
                      <div className="h-full bg-primary" style={{ width: `${chunk.similarity * 100}%` }} />
                    </div>
                    <span className="text-[10px] text-muted-foreground">{(chunk.similarity * 100).toFixed(1)}%</span>
                  </div>
                </div>
                <p className="line-clamp-3 text-xs text-muted-foreground">{chunk.chunk_text}</p>
              </motion.div>
            ))}
          </div>
        )}
      </Card>

      {documents.isLoading ? (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {Array.from({ length: 3 }).map((_, i) => (
            <Skeleton key={i} className="h-32" />
          ))}
        </div>
      ) : documents.data?.length === 0 ? (
        <EmptyState icon={BookOpen} title="No documents indexed" description="Add markdown documents to power the Retriever Agent." />
      ) : (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {documents.data?.map((doc) => (
            <Card key={doc.id} className="flex flex-col p-5">
              <div className="flex items-start justify-between">
                <div className="flex size-9 items-center justify-center rounded-lg bg-primary/10 text-primary">
                  <FileText className="size-4.5" />
                </div>
                <Badge variant={doc.indexed ? "success" : "outline"}>{doc.indexed ? "Indexed" : "Pending"}</Badge>
              </div>
              <button className="mt-3 text-left text-sm font-semibold hover:text-primary" onClick={() => setPreviewId(doc.id)}>
                {doc.title}
              </button>
              <p className="mt-1 text-xs text-muted-foreground">{doc.chunk_count} chunks · {doc.source_path}</p>
              <div className="mt-auto flex items-center justify-between pt-4">
                <span className="text-[11px] text-muted-foreground">{formatRelativeTime(doc.created_at)}</span>
                <Button size="icon" variant="ghost" className="size-7 text-destructive hover:text-destructive" onClick={() => deleteMutation.mutate(doc.id)}>
                  <Trash2 className="size-3.5" />
                </Button>
              </div>
            </Card>
          ))}
        </div>
      )}

      <Dialog open={creating} onOpenChange={setCreating}>
        <DialogContent className="max-w-2xl">
          <DialogHeader>
            <DialogTitle>Add Knowledge Document</DialogTitle>
          </DialogHeader>
          <div className="space-y-4">
            <div className="space-y-1.5">
              <Label htmlFor="doc-title">Title</Label>
              <Input id="doc-title" value={title} onChange={(e) => setTitle(e.target.value)} placeholder="Refund Policy" />
            </div>
            <div className="space-y-1.5">
              <Label htmlFor="doc-content">Markdown content</Label>
              <Textarea id="doc-content" rows={12} value={content} onChange={(e) => setContent(e.target.value)} />
            </div>
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setCreating(false)}>
              Cancel
            </Button>
            <Button onClick={() => createMutation.mutate()} disabled={!title || createMutation.isPending}>
              {createMutation.isPending && <Loader2 className="animate-spin" />}
              Ingest &amp; Index
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      <Dialog open={!!previewId} onOpenChange={(v) => !v && setPreviewId(null)}>
        <DialogContent className="max-w-2xl max-h-[80vh] overflow-y-auto">
          <DialogHeader>
            <DialogTitle>{previewDoc.data?.title}</DialogTitle>
          </DialogHeader>
          {previewDoc.isLoading ? (
            <Skeleton className="h-40" />
          ) : (
            <MarkdownViewer content={previewDoc.data?.raw_content ?? ""} />
          )}
        </DialogContent>
      </Dialog>
    </div>
  );
}
