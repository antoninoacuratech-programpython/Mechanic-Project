# 09 — Implantação (Deployment)

> Estado: **planeamento** (Fase 0). Configuração real a partir da Fase 1 (dev) e Fase 7 (produção).

## 1. Ambientes

| Ambiente | Objectivo | Infra | Dados |
|---|---|---|---|
| `dev` | Desenvolvimento local | Docker Compose | Seeds de demonstração |
| `test` | CI | Contentores efémeros | Factories |
| `staging` | Validação pré-produção / piloto | Igual a produção, menor dimensão | Anonimizados |
| `prod` | Clientes | VPS/cloud com Docker Compose (v1); orquestrador numa fase posterior se necessário | Reais |

Hospedagem: decidir na Fase 7 considerando latência para Angola (datacenter local vs. Europa/África do Sul), custo, e eventuais requisitos de localização de dados (validar juridicamente).

## 2. Serviços

| Serviço | Imagem | Notas |
|---|---|---|
| `nginx` | nginx estável | TLS, estáticos, bundle web, `X-Accel-Redirect` para ficheiros, limites de upload |
| `backend` | `backend/Dockerfile` (multi-stage, utilizador não-root) | Gunicorn; `migrate` executado num passo de release, não no arranque de cada réplica |
| `worker` | mesma imagem | `celery worker` |
| `beat` | mesma imagem | `celery beat` (instância única) |
| `db` | postgres:16 | Volume persistente; em produção preferir serviço gerido se disponível |
| `redis` | redis:7 | Com palavra-passe; persistência AOF opcional |
| `frontend` (dev) | node LTS | `expo start --web`; em produção o bundle web é estático servido pelo Nginx |

## 3. Variáveis de ambiente (backend — `.env.example`)
`DJANGO_SETTINGS_MODULE`, `DJANGO_SECRET_KEY`, `DJANGO_ALLOWED_HOSTS`, `DJANGO_CSRF_TRUSTED_ORIGINS`, `CORS_ALLOWED_ORIGINS`, `DATABASE_URL`, `REDIS_URL`, `CELERY_BROKER_URL`, `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `DEFAULT_FROM_EMAIL`, `STORAGE_BACKEND`, `S3_*` (se aplicável), `JWT_ACCESS_MINUTES`, `JWT_REFRESH_DAYS`, `SENTRY_DSN` (se aprovado), `LOG_LEVEL`.

Frontend (`.env.example`): `EXPO_PUBLIC_API_URL`, `EXPO_PUBLIC_ENV`. Nada secreto no frontend (tudo o que é `EXPO_PUBLIC_*` é público).

## 4. Builds mobile
- Expo Application Services (EAS) para builds Android/iOS e submissão às lojas — **requer aprovação** (serviço externo) e contas de programador Google Play / Apple.
- Alternativa: builds locais (`expo prebuild` + Gradle/Xcode).

## 5. Backups e recuperação
- `pg_dump` diário comprimido e cifrado, retenção 30 dias diários + 12 mensais, cópia fora do servidor.
- Backup diário do armazenamento de ficheiros (ou versionamento S3).
- Teste de restauro mensal documentado. Objectivos: RPO ≤ 24 h, RTO ≤ 4 h (v1).

## 6. Monitorização
- Healthchecks: `/api/health/live` e `/api/health/ready` (BD + Redis).
- Logs JSON com `request_id`, `tenant_id`, `user_id`.
- Erros: Sentry ou alternativa self-hosted — **requer aprovação**.
- Métricas: uptime externo, utilização de disco/BD, fila Celery.

## 7. Procedimento de release (proposta)
1. Testes e build em CI.
2. Backup da BD.
3. Deploy em staging + smoke tests.
4. Deploy em produção: pull de imagens → `migrate` → reinício gradual → smoke tests.
5. Registo no `11_CHANGELOG.md`.
6. Rollback: imagem anterior + (se necessário) restauro; por isso migrations seguem *expand/contract*.
