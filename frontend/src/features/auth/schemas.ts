/**
 * Validação de formato dos formulários de acesso (Zod). As regras reais —
 * força da palavra-passe, credenciais, convites — são do backend; os erros
 * dele são mostrados nos campos (utils/formErrors).
 */
import { z } from 'zod';

const email = z.string().trim().min(1, 'Indique o e-mail.').email('E-mail inválido.');
const password = z.string().min(1, 'Indique a palavra-passe.');
const newPassword = z.string().min(10, 'A palavra-passe deve ter pelo menos 10 caracteres.');

export const loginSchema = z.object({ email, password });
export type LoginForm = z.infer<typeof loginSchema>;

export const forgotSchema = z.object({ email });
export type ForgotForm = z.infer<typeof forgotSchema>;

const passwordPair = { new_password: newPassword, confirm_password: z.string() };

/** Confirmação igual à nova palavra-passe (erro mostrado no campo de confirmação). */
const passwordsMatch = {
  check: (data: { new_password: string; confirm_password: string }) =>
    data.new_password === data.confirm_password,
  params: { message: 'As palavras-passe não coincidem.', path: ['confirm_password'] },
};

export const resetSchema = z
  .object(passwordPair)
  .refine(passwordsMatch.check, passwordsMatch.params);
export type ResetForm = z.infer<typeof resetSchema>;

export const changePasswordSchema = z
  .object({ current_password: password, ...passwordPair })
  .refine(passwordsMatch.check, passwordsMatch.params);
export type ChangePasswordForm = z.infer<typeof changePasswordSchema>;

export const acceptNewAccountSchema = z
  .object({
    first_name: z.string().trim().min(1, 'Indique o nome.'),
    last_name: z.string().trim(),
    ...passwordPair,
  })
  .refine(passwordsMatch.check, passwordsMatch.params);
export type AcceptNewAccountForm = z.infer<typeof acceptNewAccountSchema>;

export const acceptExistingAccountSchema = z.object({ password });
export type AcceptExistingAccountForm = z.infer<typeof acceptExistingAccountSchema>;
