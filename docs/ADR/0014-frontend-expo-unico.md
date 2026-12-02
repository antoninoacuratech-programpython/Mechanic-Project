# ADR-0014 — Base de código única Expo (Web + Android + iOS)

- **Estado**: Aceite (2026-11-18) · **Data**: 2026-11-18 · **Fase**: 0

## Contexto
A especificação impõe React Native + Expo + React Native Web.

## Decisão
Um único projecto Expo com Expo Router e quatro grupos de rotas (backoffice, oficina, portal, plataforma), escolhidos pelo perfil do utilizador. Componentes responsivos com variantes por breakpoint; código específico de plataforma apenas em ficheiros `.web.tsx` / `.native.tsx` quando for inevitável.

## Riscos
Tabelas densas e impressão na Web. Mitigação: componente `DataTable` próprio e PDFs gerados no backend. Validar com um protótipo do layout na Fase 1.
