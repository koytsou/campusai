"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { login } from "@/src/lib/api/endpoints";
import { setToken } from "@/src/lib/auth/token";
import { Bot, GraduationCap, LogIn, ShieldCheck } from "lucide-react";

function normalizeLoginError(error: unknown): string {
  if (!(error instanceof Error)) {
    return "Αποτυχία σύνδεσης. Προσπάθησε ξανά.";
  }

  const raw = error.message?.trim() ?? "";

  if (!raw) {
    return "Αποτυχία σύνδεσης. Προσπάθησε ξανά.";
  }

  if (
    raw.includes("Invalid credentials") ||
    raw.includes('"detail":"Invalid credentials"') ||
    raw.includes("'detail':'Invalid credentials'") ||
    raw.includes("401")
  ) {
    return "Λάθος email ή κωδικός. Παρακαλώ έλεγξε τα στοιχεία σου.";
  }

  try {
    const parsed = JSON.parse(raw);

    if (parsed?.detail === "Invalid credentials") {
      return "Λάθος email ή κωδικός. Παρακαλώ έλεγξε τα στοιχεία σου.";
    }

    if (typeof parsed?.detail === "string" && parsed.detail.trim()) {
      return parsed.detail;
    }
  } catch {
    // ignore JSON parse failure
  }

  return raw;
}

export default function LoginPage() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleLogin() {
    setLoading(true);
    setError(null);

    try {
      const data = await login(email, password);

      if (!data.access_token) {
        throw new Error("Δεν επιστράφηκε access_token");
      }

      setToken(data.access_token);
      router.replace("/dashboard");
    } catch (e: unknown) {
      setError(normalizeLoginError(e));
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="login-shell">
      <div className="login-bg-orb orb-1" />
      <div className="login-bg-orb orb-2" />

      <div className="login-layout">
        <section className="login-brand-panel">
          <div className="login-brand-badge">
            <Bot size={22} />
          </div>

          <div>
            <h1 className="login-brand-title">CampusAI</h1>
            <p className="login-brand-subtitle">
              Πλατφόρμα τεχνητής νοημοσύνης για οργάνωση και υποστήριξη φοιτητών.
            </p>
          </div>

          <div className="login-feature-list">
            <div className="login-feature-card">
              <div className="login-feature-icon">
                <GraduationCap size={18} />
              </div>
              <div>
                <div className="login-feature-title">Academic Guidance</div>
                <div className="login-feature-text">
                  Πρόσβαση σε πρόγραμμα σπουδών, μαθήματα, ECTS και προαπαιτούμενα.
                </div>
              </div>
            </div>

            <div className="login-feature-card">
              <div className="login-feature-icon">
                <Bot size={18} />
              </div>
              <div>
                <div className="login-feature-title">AI Assistant</div>
                <div className="login-feature-text">
                  Έξυπνες απαντήσεις, υποστήριξη μαθημάτων και προσωποποιημένες προτάσεις.
                </div>
              </div>
            </div>

            <div className="login-feature-card">
              <div className="login-feature-icon">
                <ShieldCheck size={18} />
              </div>
              <div>
                <div className="login-feature-title">Secure Access</div>
                <div className="login-feature-text">
                  Ασφαλής πρόσβαση στο προσωπικό σου περιβάλλον σπουδών.
                </div>
              </div>
            </div>
          </div>
        </section>

        <section className="login-card">
          <div className="login-card-header">
            <div className="login-card-badge">Welcome back</div>
            <h2 className="login-card-title">Σύνδεση στο CampusAI</h2>
            <p className="login-card-text">
              Συνδέσου για να δεις την πρόοδο, τα μαθήματα και τις AI προτάσεις σου.
            </p>
          </div>

          {error && <div className="login-error">{error}</div>}

          <div className="login-form">
            <label className="login-field">
              <span>Email</span>
              <input
                type="email"
                placeholder="name@example.com"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                autoComplete="email"
              />
            </label>

            <label className="login-field">
              <span>Password</span>
              <input
                type="password"
                placeholder="••••••••"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                autoComplete="current-password"
                onKeyDown={(e) => {
                  if (e.key === "Enter" && !loading) {
                    handleLogin();
                  }
                }}
              />
            </label>

            <button
              onClick={handleLogin}
              disabled={loading || !email.trim() || !password.trim()}
              className="btn btn-primary login-submit"
            >
              <LogIn size={16} />
              <span>{loading ? "Γίνεται σύνδεση..." : "Login"}</span>
            </button>
          </div>
        </section>
      </div>
    </div>
  );
}