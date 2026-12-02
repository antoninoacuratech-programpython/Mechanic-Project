# 06 — Segurança

## 1. Princípios
1. **Negar por omissão**: todo o endpoint exige autenticação e permissão explícita; endpoints públicos são listados nominalmente.
2. **Backend é a autoridade**: o frontend apenas esconde opções; nunca decide acesso.
3. **Isolamento por construção**: o tenant vem do servidor, nunca do pedido.
4. **Mínimo privilégio**: perfis com o menor conjunto de permissões necessário; âmbito por oficina.
5. **Rastreabilidade**: operações críticas auditadas e imutáveis.
6. **Segredos fora do código**: apenas variáveis de ambiente / gestor de segredos.

## 2. Modelo de ameaças (STRIDE resumido)

| Ameaça | Exemplo | Controlo |
|---|---|---|
| Spoofing | Roubo de token | Access curto (15 min), refresh rotativo com blacklist, cookie HttpOnly na Web, SecureStore no mobile, `token_version` invalidável |
| Tampering | Alterar `tenant_id`, preço ou total no pedido | Campos não graváveis, totais calculados no backend, snapshots de preço |
| Repudiation | "Não fui eu que anulei o pagamento" | AuditLog imutável com actor, IP, user-agent, request_id |
| Information disclosure | IDOR entre tenants; cliente vê custos | Querysets por tenant, 404 em vez de 403, serializers de portal sem campos internos |
| Denial of service | Força bruta no login, exportações pesadas | Rate limit (Redis), exportações assíncronas, limites de paginação e upload |
| Elevation of privilege | Administrador promove-se a Proprietário; mecânico muda preços | Matriz RBAC no backend, regras de hierarquia de perfis, testes de permissão negada |

## 3. Isolamento multi-tenant

Ver `03_TECHNICAL_ARCHITECTURE.md` §3.3 e ADR-0003. Controlos obrigatórios em código:

| # | Controlo | Onde |
|---|---|---|
| T1 | `request.tenant` e `request.membership` resolvidos a partir do token e validados contra a BD | ✅ `accounts.authentication.TenantJWTAuthentication` (Tarefa 2.2) |
| T2 | `TenantScopedViewSet.get_queryset()` recusa sem empresa activa (403 TENANT_REQUIRED) e filtra sempre por empresa, mesmo que o selector o esqueça. Nas rotas de detalhe o objecto é resolvido em `initial()`, antes do handler: um objecto de outra empresa responde 404 mesmo com corpo inválido (validar primeiro devolveria 400 e revelaria que existe) | ✅ `accounts.viewsets` (Tarefa 2.3; reforço na 3.3) |
| T3 | Selectors exigem argumento `tenant` (sem valor padrão) | Convenção + revisão + teste |
| T4 | `tenant` (e `created_by`/`workshop` quando aplicável) atribuídos pelo servidor nos services, a partir de `self.tenant`; serializers de escrita não têm o campo | ✅ `accounts.viewsets` + services (Tarefa 2.3) |
| T5 | `TenantScopedRelatedField` para todas as FKs recebidas | ✅ `core.fields` (Tarefa 2.3) |
| T6 | Âmbito de oficina aplicado a perfis não-globais | ✅ `workshops.selectors.workshops_for_membership` / `accessible_workshop_ids` (Tarefa 2.3); mecânicos e ausências limitados às oficinas acessíveis (3.3); agendamentos idem, e o Mecânico só vê os que lhe estão atribuídos (3.4); diagnósticos e fotografias idem, o Mecânico só os que realiza (3.5) |
| T7 | Ficheiros servidos apenas após verificação de tenant e permissão sobre o objecto-pai | ✅ `files.services` + `GET /diagnostic-photos/{id}/content/` (3.5): tipo verificado pelos primeiros bytes (JPEG/PNG/WEBP), máx. 10 MB, nome UUID, fora da raiz web, conta para o limite do plano |
| T8 | Cache Redis com chaves prefixadas por tenant | Utilitário de cache |
| T9 | Tarefas Celery com `tenant_id` explícito | `tasks.py` |
| T10 | Suite de isolamento: descobre automaticamente todos os `TenantScopedViewSet` e prova que A não lista, lê, edita nem executa acções sobre B, nem cria em B; endpoint sem caso registado faz falhar a suite | ✅ `backend/tests/test_tenant_isolation.py` (Tarefa 2.3) |

## 4. Autenticação

| Item | Política |
|---|---|
| Palavra-passe | Mínimo 10 caracteres, validadores Django (similaridade, comuns, numérica); hash Argon2 |
| Bloqueio | ✅ 5 falhas em 15 min por (e-mail + IP) → 429 LOGIN_LOCKED durante 15 min; contador na cache (e-mail em hash); login com sucesso limpa o contador (`accounts/lockout.py`) |
| Recuperação | Token aleatório de uso único, guardado em hash, validade 30 min |
| Convites | Token de uso único, validade 72 h |
| Sessões | Desactivar utilizador ou alterar palavra-passe incrementa `token_version` → todos os tokens invalidados |
| 2FA | TOTP para perfis administrativos — Fase 7 (Could) |
| Super Admin | Conta separada das contas de tenant; 2FA obrigatório antes de produção |

## 5. Autorização (RBAC)
- Perfis e matriz em `02_FUNCTIONAL_ARCHITECTURE.md` §3.
- Implementação: registo único `permission_code → {roles}`; classe DRF `HasPermissionCode` declarada por acção na view; verificação de objecto (`has_object_permission`) para âmbito de oficina e registos próprios.
- Hierarquia: um utilizador só pode atribuir perfis de nível inferior ao seu; só o Proprietário cria/remove Proprietários; deve existir sempre pelo menos um Proprietário activo.
- Portal: o cliente só acede a dados do `Customer` ligado à sua `CustomerPortalAccess` naquele tenant.

## 6. Auditoria

Eventos auditados (mínimo): login (sucesso/falha), logout, alteração de palavra-passe, convites, alterações de perfil/oficinas/activação de utilizadores, alterações à empresa e assinatura, transições de OS e orçamentos, aprovações de clientes, movimentos de stock manuais e ajustes, pagamentos e anulações, despesas, exportações de relatórios, downloads de ficheiros sensíveis, qualquer acesso de Super Admin a dados de tenant.

- Gravação via `core.audit.audit(action, request=, actor=, tenant=, entity=, changes=)` (Tarefa 2.5). Chaves sensíveis (`password`, `token`, ...) são mascaradas.
- Modelo `core.AuditLog`: `tenant_id`/`actor_id` como UUID sem chave estrangeira (core independente; registo sobrevive à remoção das entidades) + e-mail do autor, IP, user-agent, `request_id`. `save()` de registo existente e `delete()` lançam erro.
- Implementado (2.5): `auth.login`, `auth.login_failed`, `auth.password_reset_requested`, `auth.password_reset`, `auth.password_changed`, `invitation.created/revoked/accepted`, `member.changed/activated/deactivated/workshops_changed`, `workshop.created/changed/activated/deactivated`, `tenant.changed`, `platform.tenant.<acção>` (acesso do Super Administrador). Logout não é auditado (o token pode já estar expirado; sem impacto de segurança).
- Tabela sem `UPDATE`/`DELETE` pela aplicação (sem endpoints de escrita; admin Django em só-leitura).
- Retenção mínima: 5 anos para eventos financeiros (a validar com requisitos legais), 1 ano para os restantes.

## 7. Protecção da aplicação

| Área | Medida |
|---|---|
| Transporte | HTTPS obrigatório, HSTS (1 ano, includeSubDomains após estabilização), TLS 1.2+ |
| Cabeçalhos | `X-Content-Type-Options`, `Referrer-Policy`, `X-Frame-Options: DENY`, CSP para o bundle web |
| CORS | Lista explícita de origens por ambiente; nunca `*` com credenciais |
| CSRF | Endpoint de refresh por cookie protegido (SameSite=Strict + verificação de origem/cabeçalho personalizado) |
| Rate limiting | Login, recuperação de palavra-passe, convites, exportações, uploads |
| Uploads | Lista de MIME permitidos (JPEG, PNG, WEBP, PDF), verificação por conteúdo, máx. 10 MB, nomes gerados (UUID), sem execução; armazenamento fora da raiz web |
| SQL | Apenas ORM / parâmetros; `raw()` proibido salvo revisão |
| Dados de saída | Serializers explícitos (`fields = [...]`, nunca `__all__`) |
| Admin Django | Apenas Super Admin, URL não óbvia, só em rede/VPN em produção (a decidir) |
| Logs | Sem palavras-passe, tokens, nem dados de pagamento; mascarar telefone/e-mail quando possível |
| Dependências | `pip-audit` e `npm audit` em CI; actualizações mensais |
| Segredos | `.env` nunca no git; `.env.example` sem valores reais; `SECRET_KEY`, credenciais de BD/SMTP/S3 por ambiente |

## 8. Segurança mobile
- Tokens em `expo-secure-store` (Keychain / Keystore).
- Sem dados sensíveis em `AsyncStorage` nem em logs.
- Fotografias temporárias removidas após upload.
- Bloqueio de sessão após inactividade prolongada (configurável) — Fase 6.

## 9. Protecção de dados pessoais
> Requer validação jurídica (legislação angolana de protecção de dados — Lei n.º 22/11 — e orientações da Agência de Protecção de Dados).

- Dados pessoais tratados: nome, telefone, e-mail, NIF, nº de documento, morada, matrícula, fotografias de veículos.
- O tenant (oficina) é o **responsável pelo tratamento**; o SysMach é **subcontratante** — a reflectir nos termos de serviço.
- Minimização: campos de identificação opcionais quando não necessários.
- Consentimento de comunicações registado (`marketing_consent`).
- Direitos dos titulares: exportação dos dados de um cliente e anonimização (preservando registos financeiros) — Fase 7.
- Encerramento de tenant: exportação de dados e eliminação após período de retenção contratual.

## 10. Checklist de segurança por tarefa
- [ ] Endpoint exige autenticação e código de permissão.
- [ ] Queryset filtrado por tenant (e oficina).
- [ ] FKs validadas no tenant.
- [ ] Campos sensíveis não expostos no serializer.
- [ ] Teste de permissão negada e de isolamento.
- [ ] Operação crítica auditada.
- [ ] Sem segredos no código.
