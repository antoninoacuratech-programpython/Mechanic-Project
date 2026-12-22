/**
 * Tokens de design — SysMach.
 * Nenhum componente usa cores escritas directamente: usa sempre estes tokens
 * ou o tema do Paper. Os nomes antigos (navy900, orange500…) mantêm-se e
 * apontam para os valores do guia, para que todos os ecrãs os adoptem.
 */

export const colors = {
  // --- Marca
  /** Acção primária (Guardar, Entrar, Concluir). */
  navy: '#00264D',
  navyPressed: '#001B38',
  /** Sidebar, títulos, toast. (--c-graphite) */
  navy900: '#1D2935',
  /** Item activo da sidebar. (--c-graphite-600) */
  navy700: '#33414E',
  /** Item da sidebar com o rato por cima. */
  navy800: '#283643',
  /** Texto e ícones sobre a sidebar. */
  onDark: '#D5DCE3',
  onDarkMuted: '#94A1AE',
  /** Acento: ícones, item activo, eyebrows, foco. */
  orange500: '#FD8316',
  orange600: '#E5700A',
  orange50: '#FFF3E8',
  /** Laranja para texto sobre fundo claro (contraste AA). */
  orange700: '#A64F04',
  magenta: '#D068BC',
  magenta50: '#FAEEF8',
  /** Números grandes (KPIs, totais). */
  ink: '#1D2935',

  // --- Superfícies e neutros
  /** Fundo da área de conteúdo. */
  background: '#F4F6F8',
  white: '#FFFFFF',
  /** Cabeçalho de tabela, etiquetas neutras. */
  gray100: '#F1F4F6',
  /** Calha dos selectores (segmentos). */
  gray200: '#E8ECF0',
  /** Linha de tabela com o rato por cima. */
  hover: '#F8FAFB',
  /** Contorno de cards, linhas de tabela, divisores. */
  border: '#E3E8ED',
  /** Borda de input. */
  borderStrong: '#C9D1D9',
  placeholder: '#9AA5B1',
  /** Texto secundário/legendas. */
  textMuted: '#5F6B77',
  /** Ícones neutros, labels de campos. */
  label: '#46525E',
  text: '#1F2933',

  // --- Semânticas
  success: '#2E9E6A',
  /** Erro em bordas, botão de eliminar (#E04848: 3,9:1 — não usar em texto). */
  danger: '#E04848',
  /** Texto de erro sobre fundo claro (cumpre AA). */
  error: '#B83232',
  info: '#2F6DB5',
} as const;

/**
 * Tons de estado. Os badges de OS têm 7 cores fixas; os outros
 * estados (orçamentos, stock, agendamentos) usam os mesmos tons.
 */
export type StatusTone =
  | 'info' // Aberta · Rascunho
  | 'diagnostic' // Diagnóstico
  | 'warning' // Aguarda peças · Enviado · Atenção
  | 'progress' // Em execução
  | 'success' // Concluída · Aprovado · OK
  | 'delivered' // Entregue
  | 'danger'; // Cancelada · Recusado · Repor

export const statusColors: Record<StatusTone, { background: string; text: string }> = {
  info: { background: '#E8F0FA', text: '#2F6DB5' },
  diagnostic: { background: '#FAEEF8', text: '#A8448F' },
  warning: { background: '#FFF3E8', text: '#A64F04' },
  progress: { background: '#E7EAF0', text: '#00264D' },
  success: { background: '#E6F5EE', text: '#1F7A50' },
  delivered: { background: '#E8ECF0', text: '#46525E' },
  danger: { background: '#FDECEC', text: '#B83232' },
};

/** Paleta dos indicadores e gráficos dos painéis. */
export const chartColors = {
  /** Principal. */
  blue: '#2F6DB5',
  /** Sucesso. */
  green: '#2E9E6A',
  /** Crítico. */
  red: '#D14343',
  /** Neutro. */
  gray: '#64748B',
  /** Números e texto. */
  dark: '#0F172A',
} as const;

/** Base 4 px. */
export const spacing = { xs: 4, sm: 8, md: 12, lg: 16, xl: 24, xxl: 32, xxxl: 48 } as const;

/** Medidas de layout do guia. */
export const layout = {
  sidebarWidth: 232,
  sidebarCollapsed: 80,
  contentPaddingY: 32,
  contentPaddingX: 40,
  cardGap: 20,
  cardHeaderHeight: 52,
  cardPaddingY: 20,
  cardPaddingX: 24,
} as const;

/** Raios. */
export const radius = { sm: 8, md: 12, lg: 16, xl: 32, pill: 999 } as const;

/** Sombras — `boxShadow` é suportado na Web e na nova arquitectura RN. */
export const shadows = {
  card: { boxShadow: '0 1px 2px rgba(29,41,53,0.05)' },
  hover: { boxShadow: '0 4px 14px rgba(29,41,53,0.10)' },
  pop: { boxShadow: '0 12px 32px rgba(29,41,53,0.18)' },
  login: { boxShadow: '-40px 40px 60px rgba(70,120,170,0.35)' },
} as const;

/** Gradiente do login: verde-menta no topo → azul-claro em baixo. */
export const loginGradient = { from: '#D6E5D0', to: '#BED0E8' } as const;
