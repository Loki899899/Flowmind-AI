"use client";

import { Cell, Legend, Pie, PieChart, ResponsiveContainer, Tooltip } from "recharts";
import type { TimeseriesPoint } from "@/lib/types";

const COLORS = ["#e4007a", "#a855f7", "#22c55e", "#f59e0b", "#38bdf8", "#f472b6", "#818cf8", "#fb7185"];

export function PieMetricChart({ data }: { data: TimeseriesPoint[] }) {
  return (
    <ResponsiveContainer width="100%" height={240}>
      <PieChart>
        <Pie data={data} dataKey="value" nameKey="label" innerRadius={50} outerRadius={80} paddingAngle={2}>
          {data.map((_, i) => (
            <Cell key={i} fill={COLORS[i % COLORS.length]} stroke="transparent" />
          ))}
        </Pie>
        <Tooltip
          contentStyle={{ background: "#121218", border: "1px solid rgba(255,255,255,0.08)", borderRadius: 8, fontSize: 12 }}
        />
        <Legend
          layout="vertical"
          verticalAlign="middle"
          align="right"
          wrapperStyle={{ fontSize: 11, color: "#8b8b96" }}
        />
      </PieChart>
    </ResponsiveContainer>
  );
}
