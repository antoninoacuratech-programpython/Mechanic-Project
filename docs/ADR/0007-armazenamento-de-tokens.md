# ADR-0007 — Armazenamento de tokens JWT

- **Estado**: Aceite (2026-11-18) · **Data**: 2026-11-18 · **Fase**: 0

## Contexto
O mesmo código Expo serve Web e mobile. No mobile existe armazenamento seguro; na Web, o `localStorage` é vulnerável a XSS.

## Alternativas (Web)
- **A. Access e refresh em `localStorage`**: trivial, mas o refresh pode ser roubado por XSS.
- **B. Access em memória + refresh em cookie `HttpOnly; Secure; SameSite=Strict`**: o refresh fica inacessível a JavaScript; exige verificação de origem/CSRF no endpoint de refresh e o mesmo domínio (ou subdomínio) para Web e API.
- **C. Sessão Django por cookie na Web**: dois mecanismos de autenticação para manter.

## Decisão
- Mobile: ambos os tokens em `expo-secure-store`.
- Web: **B**.
- A camada `tokenStorage` do frontend abstrai a diferença entre plataformas.

## Consequências
Em produção, Web e API são servidas pelo mesmo domínio via Nginx (`/` e `/api`). Ao recarregar a página Web obtém-se um novo access token via refresh.
