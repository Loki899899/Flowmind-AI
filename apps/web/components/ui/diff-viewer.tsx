import { cn } from "@/lib/utils";

export function DiffViewer({ diff }: { diff: string }) {
  const lines = diff.split("\n");
  return (
    <div className="overflow-x-auto rounded-lg bg-black/30 font-mono text-[11px] leading-relaxed">
      {lines.map((line, i) => (
        <div
          key={i}
          className={cn(
            "whitespace-pre px-3",
            line.startsWith("+") && !line.startsWith("+++") && "bg-success/10 text-success",
            line.startsWith("-") && !line.startsWith("---") && "bg-destructive/10 text-destructive",
            (line.startsWith("@@") || line.startsWith("+++") || line.startsWith("---")) && "text-muted-foreground"
          )}
        >
          {line || " "}
        </div>
      ))}
    </div>
  );
}
