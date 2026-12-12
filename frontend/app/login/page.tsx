"use client";
import Link from "next/link";
import { useState } from "react";
import { useRouter } from "next/navigation";
import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { Button } from "../../components/ui/button";
import { api } from "../../lib/api";
import { useAuth } from "../../providers/auth-provider";
import { useApp } from "../../providers/app-context";

const loginSchema = z.object({ email: z.string().email("Enter a valid email address."), password: z.string().min(1, "Enter your password.") });
type LoginForm = z.infer<typeof loginSchema>;

export default function LoginPage() {
  const router = useRouter();
  const { t } = useApp();
  const { reload } = useAuth();
  const [show, setShow] = useState(false);
  const { register, handleSubmit, setError, formState: { errors, isSubmitting } } = useForm<LoginForm>({ resolver: zodResolver(loginSchema) });
  async function submit(data: LoginForm) {
    try {
      await api("/auth/login", { method: "POST", body: JSON.stringify(data) });
      await reload();
      router.replace("/dashboard");
    } catch (error) {
      setError("root.server", { message: error instanceof Error ? error.message : "Sign in failed." });
    }
  }
  return (
    <main className="auth-shell">
      <section className="auth-card">
        <Link href="/" className="brand auth-brand"><span className="brand-icon">S</span><span>SmartTrade <b>AI</b></span></Link>
        <div className="auth-intro"><span className="eyebrow">SECURE WORKSPACE</span><h1>{t("login")}</h1><p>Access your market analysis workspace.</p></div>
        <form onSubmit={handleSubmit(submit)} className="auth-form" noValidate>
          <label>Email<input {...register("email")} type="email" autoComplete="email" aria-invalid={Boolean(errors.email)} />{errors.email && <small role="alert">{errors.email.message}</small>}</label>
          <label>Password<div className="password-field"><input {...register("password")} type={show ? "text" : "password"} autoComplete="current-password" aria-invalid={Boolean(errors.password)} /><button type="button" onClick={() => setShow(!show)}>{show ? "Hide" : "Show"}</button></div>{errors.password && <small role="alert">{errors.password.message}</small>}</label>
          {errors.root?.server && <p className="form-error" role="alert">{errors.root.server.message}</p>}
          <Button className="primary-button" type="submit" disabled={isSubmitting}>{isSubmitting ? "Signing in…" : t("login")}</Button>
        </form>
        <p className="auth-switch">New here? <Link href="/register">{t("register")}</Link></p>
        <p className="auth-note">Market data is simulated · Trading execution is manual only</p>
      </section>
    </main>
  );
}
