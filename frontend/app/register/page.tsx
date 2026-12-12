"use client";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { Button } from "../../components/ui/button";
import { api } from "../../lib/api";
import { useAuth } from "../../providers/auth-provider";
import { useApp } from "../../providers/app-context";

const registrationSchema = z.object({
  name: z.string().trim().min(2, "Enter your full name.").max(120),
  email: z.string().email("Enter a valid email address."),
  password: z.string().min(12, "Use at least 12 characters.").max(128).regex(/[a-z]/, "Add a lowercase letter.").regex(/[A-Z]/, "Add an uppercase letter.").regex(/[0-9]/, "Add a number.").regex(/[^a-zA-Z0-9]/, "Add a symbol."),
  confirm: z.string().min(1, "Confirm your password."),
}).refine((values) => values.password === values.confirm, { path: ["confirm"], message: "Passwords do not match." });
type RegistrationForm = z.infer<typeof registrationSchema>;

export default function RegisterPage() {
  const router = useRouter();
  const { t } = useApp();
  const { reload } = useAuth();
  const { register, handleSubmit, setError, formState: { errors, isSubmitting } } = useForm<RegistrationForm>({ resolver: zodResolver(registrationSchema) });
  async function submit(data: RegistrationForm) {
    try {
      await api("/auth/register", { method: "POST", body: JSON.stringify({ name: data.name, email: data.email, password: data.password }) });
      await reload();
      router.replace("/dashboard");
    } catch (error) {
      setError("root.server", { message: error instanceof Error ? error.message : "Registration failed." });
    }
  }
  return (
    <main className="auth-shell">
      <section className="auth-card">
        <Link href="/" className="brand auth-brand"><span className="brand-icon">S</span><span>SmartTrade <b>AI</b></span></Link>
        <div className="auth-intro"><span className="eyebrow">PERSONAL WORKSPACE</span><h1>{t("register")}</h1><p>Create an account to access your workspace.</p></div>
        <form onSubmit={handleSubmit(submit)} className="auth-form" noValidate>
          <label>Full name<input {...register("name")} autoComplete="name" aria-invalid={Boolean(errors.name)} />{errors.name && <small role="alert">{errors.name.message}</small>}</label>
          <label>Email<input {...register("email")} type="email" autoComplete="email" aria-invalid={Boolean(errors.email)} />{errors.email && <small role="alert">{errors.email.message}</small>}</label>
          <label>Password<input {...register("password")} type="password" autoComplete="new-password" aria-describedby="password-help" aria-invalid={Boolean(errors.password)} /><small id="password-help">12+ characters, with upper and lowercase, a number, and a symbol.</small>{errors.password && <small role="alert">{errors.password.message}</small>}</label>
          <label>Confirm password<input {...register("confirm")} type="password" autoComplete="new-password" aria-invalid={Boolean(errors.confirm)} />{errors.confirm && <small role="alert">{errors.confirm.message}</small>}</label>
          {errors.root?.server && <p className="form-error" role="alert">{errors.root.server.message}</p>}
          <Button className="primary-button" type="submit" disabled={isSubmitting}>{isSubmitting ? "Creating account…" : t("register")}</Button>
        </form>
        <p className="auth-switch">Already registered? <Link href="/login">{t("login")}</Link></p>
      </section>
    </main>
  );
}
