"use client";

import { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { motion } from "framer-motion";
import { Loader2, Workflow } from "lucide-react";
import { toast } from "sonner";
import { api, ApiError } from "@/lib/api";
import { useAuthStore } from "@/stores/auth-store";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Card } from "@/components/ui/card";

export default function LoginPage() {
  const router = useRouter();
  const setSession = useAuthStore((s) => s.setSession);
  const setProfile = useAuthStore((s) => s.setProfile);
  const [email, setEmail] = useState("admin@flowmind.ai");
  const [password, setPassword] = useState("FlowMind123!");
  const [loading, setLoading] = useState(false);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setLoading(true);
    try {
      const tokens = await api.auth.login(email, password);
      setSession(tokens.access_token, tokens.refresh_token);
      const me = await api.auth.me();
      setProfile(me.user, me.workspaces);
      toast.success(`Welcome back, ${me.user.full_name.split(" ")[0]}`);
      router.push("/dashboard");
    } catch (err) {
      toast.error(err instanceof ApiError ? err.message : "Login failed");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="flex flex-1 items-center justify-center p-4">
      <motion.div initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.3 }}>
        <Card className="w-full max-w-sm p-8">
          <div className="mb-8 flex flex-col items-center gap-3 text-center">
            <div className="flex size-11 items-center justify-center rounded-xl bg-primary glow-primary">
              <Workflow className="size-5 text-white" />
            </div>
            <div>
              <h1 className="text-lg font-semibold text-gradient">FlowMind AI</h1>
              <p className="text-xs text-muted-foreground">Enterprise workflow &amp; agent orchestration</p>
            </div>
          </div>
          <form onSubmit={handleSubmit} className="space-y-4">
            <div className="space-y-1.5">
              <Label htmlFor="email">Email</Label>
              <Input id="email" type="email" value={email} onChange={(e) => setEmail(e.target.value)} required />
            </div>
            <div className="space-y-1.5">
              <div className="flex items-center justify-between">
                <Label htmlFor="password">Password</Label>
                <Link href="/forgot-password" className="text-[11px] text-primary hover:underline">
                  Forgot password?
                </Link>
              </div>
              <Input id="password" type="password" value={password} onChange={(e) => setPassword(e.target.value)} required />
            </div>
            <Button type="submit" className="w-full" disabled={loading}>
              {loading && <Loader2 className="animate-spin" />}
              Sign in
            </Button>
          </form>
          <p className="mt-6 text-center text-xs text-muted-foreground">
            No account? <Link href="/register" className="text-primary hover:underline">Create workspace</Link>
          </p>
          <p className="mt-3 rounded-md border border-border bg-white/[0.02] p-2.5 text-center text-[11px] text-muted-foreground">
            Demo credentials are pre-filled. Seeded via <code className="text-accent-foreground">python -m app.seed</code>.
          </p>
        </Card>
      </motion.div>
    </div>
  );
}
