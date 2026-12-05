import React, { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Shield } from "lucide-react";
import { useAuth } from "@/context/AuthContext";
import { extractErrorMessage } from "@/services/api";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input, Label } from "@/components/ui/input";

export function LoginPage() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      await login(email, password);
      navigate("/");
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen bg-black text-white flex items-center justify-center p-4">
      <div className="w-full max-w-md space-y-6">
        <div className="flex items-center gap-3 justify-center">
          <div className="flex h-10 w-10 items-center justify-center rounded border border-white bg-white text-black">
            <Shield className="h-5 w-5" />
          </div>
          <div>
            <p className="text-base font-bold tracking-widest uppercase">PROJECT SENTINEL</p>
            <p className="text-[11px] font-mono text-zinc-400">AUTONOMOUS OPERATIONS PLATFORM</p>
          </div>
        </div>

        <Card>
          <CardHeader>
            <CardTitle className="text-base">Operator Sign In</CardTitle>
            <CardDescription>
              Access your isolated services, telemetry, incident workflows, and simulated recovery console.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={(e) => void handleSubmit(e)} className="space-y-4">
              {error && (
                <div className="rounded border border-white bg-zinc-950 p-3 text-xs text-white">
                  {error}
                </div>
              )}
              <div className="space-y-1.5">
                <Label htmlFor="login-email">Email</Label>
                <Input
                  id="login-email"
                  type="email"
                  required
                  placeholder="operator@enterprise.io"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="login-password">Password</Label>
                <Input
                  id="login-password"
                  type="password"
                  required
                  placeholder="••••••••"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                />
              </div>
              <Button type="submit" className="w-full" disabled={submitting}>
                {submitting ? "Authenticating..." : "Sign In"}
              </Button>
            </form>
            <p className="mt-4 text-center text-xs text-zinc-400">
              Need a workspace account?{" "}
              <Link to="/register" className="text-white underline underline-offset-4">
                Register operator account
              </Link>
            </p>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
