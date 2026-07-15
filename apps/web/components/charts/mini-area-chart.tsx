"use client";

import { Area, AreaChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import type { TimeseriesPoint } from "@/lib/types";

export function MiniAreaChart({ data, color = "#e4007a" }: { data: TimeseriesPoint[]; color?: string }) {
  return (
    <ResponsiveContainer width="100%" height={80}>
      <AreaChart data={data} margin={{ top: 4, right: 0, left: 0, bottom: 0 }}>
        <defs>
          <linearGradient id="miniAreaFill" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor={color} stopOpacity={0.35} />
            <stop offset="100%" stopColor={color} stopOpacity={0} />
          </linearGradient>
        </defs>
        <XAxis dataKey="label" hide />
        <YAxis hide />
        <Tooltip
          contentStyle={{ background: "#121218", border: "1px solid rgba(255,255,255,0.08)", borderRadius: 8, fontSize: 12 }}
          labelStyle={{ color: "#8b8b96" }}
        />
        <Area type="monotone" dataKey="value" stroke={color} strokeWidth={2} fill="url(#miniAreaFill)" />
      </AreaChart>
    </ResponsiveContainer>
  );
}
